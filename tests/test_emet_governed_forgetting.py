"""E7 disposable native consent and forgetting experiment; aggregate evidence only."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from phimemory9.living_contract import Context, LocalIdentity
from phimemory9.living_demo import _metadata, _token
from phimemory9.living_store import LivingStore
from phimemory9.living_transport import pack, admit, verify_receipt
from phimemory9.emet_witness import checkpoint, head, verify

SCHEMA = "phimemory9.emet.governed-forgetting.e7.v1"


def run_fixture():
    t = unittest.TestCase()
    rows = []
    owner = LocalIdentity("fixture:operator", bytes([1])*32)
    actor = LocalIdentity("fixture:sender", bytes([2])*32)
    receiver = LocalIdentity("fixture:receiver", bytes([3])*32)
    witness_key = bytes([4])*32
    context = Context("demo", "living-demo", "research", ("research",), receiver.principal_id)
    parent, child, unrelated = ("fixture:root", "fixture:derived", "fixture:unrelated")
    marker = "INVENTED E7 disposable content marker"
    fixture = "fixture:emet-e7"

    def add(store, gid, name, parents=()):
        return store.add_gene(gid, marker+" "+name, _metadata(gid), _token(name), parents=parents)

    def setup(main, guard):
        store = LivingStore.create(main, guard, owner)
        store.register_identity(actor)
        store.register_identity(receiver)
        policy = store.set_policy(1)
        return store, policy

    def issue(store, gid, policy, *, consent_expiry=200):
        grant = store.grant(gid, actor, context, "transfer", now=100, expires_at=consent_expiry)
        packet = pack(store, [gid], actor, receiver, context, now=110, expires_at=190, expected_policy=policy)
        receipt = admit(store, packet, actor, receiver, now=120)
        t.assertTrue(verify_receipt(receipt, receiver, packet=packet))
        t.assertEqual(admit(store, packet, actor, receiver, now=121), receipt)
        return grant, packet, receipt

    def rejected(store, packet, receipt, now=130):
        # Historical receipt verification is intentionally not current authorization.
        t.assertTrue(verify_receipt(receipt, receiver, packet=packet))
        with t.assertRaises(PermissionError):
            admit(store, packet, actor, receiver, now=now)

    def record(name, **checks):
        t.assertTrue(all(v is True for v in checks.values()))
        rows.append(dict(case=name, checks=checks))

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for mode in ("withdrawal", "packet-expiry", "consent-expiry", "policy-change", "sender-revocation", "receiver-revocation"):
            directory = root/mode
            directory.mkdir()
            main, guard = directory/"main.sqlite", directory/"guard.sqlite"
            store, policy = setup(main, guard)
            with store:
                add(store, parent, "root")
                grant, packet, receipt = issue(store, parent, policy, consent_expiry=140 if mode == "consent-expiry" else 200)
                if mode == "withdrawal":
                    store.withdraw_consent(grant.consent_id)
                elif mode == "policy-change":
                    store.set_policy(2)
                elif mode == "sender-revocation":
                    store.revoke_identity(actor.principal_id)
                elif mode == "receiver-revocation":
                    store.revoke_identity(receiver.principal_id)
                now = 190 if mode == "packet-expiry" else 150 if mode == "consent-expiry" else 130
                rejected(store, packet, receipt, now)
            with LivingStore.open(main, guard, owner) as store:
                rejected(store, packet, receipt, now)
            record(mode, historical_receipt_valid=True, current_replay_denied=True, restart_denied=True)

        directory = root/"forget"
        directory.mkdir()
        main, guard = directory/"main.sqlite", directory/"guard.sqlite"
        store, policy = setup(main, guard)
        with store:
            p = add(store, parent, "root")
            c = add(store, child, "child", (parent,))
            # Separate marker for the unrelated record.
            u = store.add_gene(unrelated, "Unrelated invented observation", _metadata(unrelated), _token("unrelated"))
            _, pp, pr = issue(store, parent, policy)
            _, cp, cr = issue(store, child, policy)
            _, up, ur = issue(store, unrelated, policy)
            for gid in (parent, child):
                for kind in ("index", "cache", "export"):
                    store.add_copy(gid, kind, marker)
            t.assertEqual(store.db.execute("SELECT count(*) FROM lm_receipts").fetchone()[0], 3)
        def capture(label):
            dest = directory/label
            dest.mkdir()
            return tuple(Path(shutil.copyfile(src,dest/src.name)) for src in (main,guard))
        old = capture("old")

        def check_scrub(store):
            for gene in (p,c):
                row = store._gene(gene.gene_id)
                t.assertEqual(row["state"], "deleted")
                t.assertIsNone(row["token_id"])
                t.assertEqual(json.loads(row["metadata_json"]), {"gene_id":gene.gene_id})
                memory = store.engine.memory(gene.memory_id)
                t.assertNotIn(marker, memory["content"])
                t.assertIsNone(memory["source_ref"])
                t.assertEqual(store.block_action(gene.gene_id), "forget")
                for table in ("lm_copies","lm_consents","lm_memberships","lm_observations"):
                    t.assertEqual(store.db.execute("SELECT count(*) FROM "+table+" WHERE gene_id=?", (gene.gene_id,)).fetchone()[0], 0)
                obligations = store.db.execute("SELECT kind,status FROM lm_obligations WHERE opaque_gene=?",
                                                (store.opaque(gene.gene_id),)).fetchall()
                t.assertEqual({tuple(x) for x in obligations},
                    {(k,"UNKNOWN_EXTERNAL_COVERAGE") for k in ("recipient_copies","source_store","backups","physical_media")})
            t.assertEqual(store.db.execute("SELECT count(*) FROM lm_lineage").fetchone()[0],0)
            t.assertEqual(store.db.execute("SELECT count(*) FROM lm_tokens").fetchone()[0],1)
            t.assertEqual(store.db.execute("SELECT count(*) FROM lm_receipts").fetchone()[0],1)
            t.assertEqual(store.db.execute("SELECT count(*) FROM lm_guard.replays").fetchone()[0],3)
            t.assertEqual(store._gene(unrelated)["state"],"active")
            t.assertEqual(store.engine.memory(u.memory_id)["content"],"Unrelated invented observation")
            t.assertNotIn(marker,"\n".join(store.db.iterdump()))
            rejected(store, pp, pr)
            rejected(store, cp, cr)
            t.assertEqual(admit(store, up, actor, receiver, now=130), ur)
            with t.assertRaises(PermissionError):
                store.add_gene("fixture:alias", "Invented reimport", _metadata("fixture:alias"),
                               _token("alias", native_id="root", revision="fixture:v2"))

        with LivingStore.open(main, guard, owner) as store:
            event = store.repair(parent,"forget")
            t.assertEqual(set(event.affected_ids),{parent,child})
            check_scrub(store)
        record("transitive-forget", local_logical_scrub=True, historical_receipts_valid=True,
               current_replays_denied=True, unrelated_receipt_preserved=True,
               native_source_alias_denied=True, external_coverage_unknown=True)
        with LivingStore.open(main, guard, owner) as store:
            check_scrub(store)
        record("forget-restart", local_logical_scrub=True, current_replays_denied=True, external_coverage_unknown=True)
        current = capture("current")
        cp_current = checkpoint(*current,key=witness_key,fixture=fixture,generation=2)
        kwargs = dict(key=witness_key,fixture=fixture,generation=2,expected_head=head(cp_current))
        t.assertTrue(verify(*current,cp_current,**kwargs)["matched"])
        t.assertEqual(verify(*old,cp_current,**kwargs)["reason"],"pair-mismatch")
        # Deliberate negative control, using copies: joint rollback alone is
        # outside the native store's threat model.
        joint = directory/"joint"
        joint.mkdir()
        joint_paths = [Path(shutil.copyfile(src,joint/src.name)) for src in old]
        with LivingStore.open(*joint_paths, owner) as store:
            t.assertEqual(admit(store, pp, actor, receiver, now=130),pr)
        record("joint-rollback-counterexample", native_old_receipt_reused=True, current_witness_refused=True)
        mixed = directory/"main-only"
        mixed.mkdir()
        mixed_paths = [Path(shutil.copyfile(src,mixed/name)) for src,name in zip((old[0],current[1]),("main.sqlite","guard.sqlite"))]
        with LivingStore.open(*mixed_paths, owner) as store:
            check_scrub(store)
        record("main-only-restore", guard_rescrubbed=True, current_replays_denied=True, unrelated_receipt_preserved=True)
    # No packet bodies, digests, record IDs, database bytes, keys or marker in output.
    return dict(schema=SCHEMA,synthetic=True,authority="NONE",status="HELD",cases=rows,
                physical_erasure_verified=False,external_copy_erasure_verified=False,
                independent_custody_established=False)


class EmetGovernedForgetting(unittest.TestCase):
    def test_native_lifecycle(self):
        report=run_fixture()
        self.assertEqual(len(report["cases"]),10)
        self.assertEqual(report["status"],"HELD")


if __name__=="__main__":
    if sys.argv[1:]==["--evidence"]:
        print(json.dumps(run_fixture(),sort_keys=True,indent=2))
    else:
        unittest.main()

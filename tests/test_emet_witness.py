"""Native LivingStore rollback counterexample plus EMET offline witness."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest

from phimemory9.living_contract import Context,LocalIdentity
from phimemory9.living_demo import _metadata,_token
from phimemory9.living_store import LivingStore
from phimemory9.emet_witness import checkpoint,head,verify


class EmetMemoryWitness(unittest.TestCase):
    def test_native_withdrawal_and_external_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            main,guard=root/"main.sqlite",root/"guard.sqlite"
            owner=LocalIdentity("fixture:operator",bytes([1])*32)
            actor=LocalIdentity("fixture:sender",bytes([2])*32)
            key=bytes([3])*32  # public synthetic witness key; never a credential
            fixture="fixture:emet-e2"
            ctx=Context("demo","living-demo","research",("research",))
            gid="fixture:source"
            with LivingStore.create(main,guard,owner) as store:
                store.register_identity(actor)
                policy=store.set_policy(1)
                store.add_gene(gid,"Invented disposable observation",_metadata(gid),_token("source"))
                grant=store.grant(gid,actor,ctx,"express",now=100,expires_at=200)
                self.assertEqual(store.evaluate([gid],actor,ctx,"express",now=150,expected_policy=policy).admitted_ids,(gid,))
            def capture(label):
                dest=root/label
                dest.mkdir()
                return tuple(Path(shutil.copyfile(src,dest/src.name)) for src in (main,guard))
            old=capture("old")
            old_receipt=checkpoint(*old,key=key,fixture=fixture,generation=1)
            with LivingStore.open(main,guard,owner) as store:
                store.withdraw_consent(grant.consent_id)
                self.assertFalse(store.evaluate([gid],actor,ctx,"express",now=150,expected_policy=policy).admitted_ids)
            current=capture("current")
            receipt=checkpoint(*current,key=key,fixture=fixture,generation=2)
            pin=head(receipt)
            def check(paths=current,r=receipt,**changes):
                args=dict(key=key,fixture=fixture,generation=2,expected_head=pin)
                args.update(changes)
                return verify(*paths,r,**args)
            def expect(reason,paths=current,r=receipt,**kwargs):
                before=[p.read_bytes() for p in paths]
                result=check(paths,r,**kwargs)
                self.assertEqual(result,dict(matched=reason=="ok",reason=reason,authority="NONE",status="HELD"))
                self.assertEqual(before,[p.read_bytes() for p in paths])
            expect("ok")
            expect("pair-mismatch",(old[0],current[1]))
            expect("pair-mismatch",(current[0],old[1]))
            expect("pair-mismatch",old)
            expect("context",old,old_receipt)
            expect("head",old,old_receipt,generation=1)
            expect("context",fixture="fixture:other")
            expect("authentication",key=bytes([4])*32)
            forged=copy.deepcopy(receipt)
            forged["body"][3][0]="0"*64
            expect("authentication",r=forged)
            fork=checkpoint(*old,key=key,fixture=fixture,generation=2)
            expect("head",old,fork)
            sidecar=Path(str(current[0])+"-wal")
            sidecar.touch()
            expect("snapshot")
            sidecar.unlink()
            expect("snapshot",(current[0],current[0]))
            expect("ok")
            # Native behavioral controls, on copies only. A rejected pair is
            # deliberately opened here to demonstrate the known counterexample.
            def native_admission(label,sources):
                dest=root/label
                dest.mkdir()
                paths=[Path(shutil.copyfile(src,dest/name)) for src,name in zip(sources,("main.sqlite","guard.sqlite"))]
                with LivingStore.open(*paths,owner) as store:
                    return store.evaluate([gid],actor,ctx,"express",now=150,expected_policy=policy).admitted_ids
            self.assertFalse(native_admission("main-only",(old[0],current[1])))
            self.assertEqual(native_admission("joint-rollback",old),(gid,))
            self.assertFalse(native_admission("current-restart",current))
            # Explicitly demonstrate trust rollback is NOT solved.
            expect("ok",old,old_receipt,generation=1,expected_head=head(old_receipt))


if __name__=="__main__":
    unittest.main()

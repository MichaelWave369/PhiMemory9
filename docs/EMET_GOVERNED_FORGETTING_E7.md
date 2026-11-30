# EMET Embodiment E7 — governed forgetting

Synthetic, authority NONE, status HELD. Builds on [E2](EMET_MEMORY_WITNESS_E2.md), the [Living Memory contract](LIVING_MEMORY_V1.md) and [E6](https://github.com/MichaelWave369/XiPhiOmega/pull/23). No existing runtime or store API changes.

## Contract exercised

Native `verify_receipt` establishes historical receipt shape, MAC and packet binding, not current authorization. Native `admit` rechecks registered identities, validity window, policy, scope, consent and lifecycle before reusing a receipt. The new disposable fixture exercises those actual paths.

Ten scenario records:

- Withdrawal, packet expiry, consent expiry within an otherwise valid packet window, policy revision, sender revocation, receiver revocation. An initially valid packet is admitted and idempotently reused before each change. The historical receipt remains verifiable, but current replay is refused both immediately and after restart.
- Transitive forget of a parent and derived child: native logical content/source/token/metadata/copy/consent/lineage/receipt cleanup, retained opaque suppression/replay anchors and unknown external retention obligations. Unrelated memory and receipt remain available under unchanged current policy. Native source reimport under another token and revision is denied.
- Restart preserves the forgetting restrictions.
- Joint rollback counterexample: an old pair can still reuse an old receipt if the operator bypasses the current witness. E2's separately pinned post-forget snapshot commitment rejects that old pair.
- Main-only restore with current guard: native reconciliation re-scrubs restored content; old packet replay remains denied, unrelated receipt remains available.

Every output is HELD/NONE. The test checks the current logical SQL dump for an invented content marker without printing the dump. It does not inspect SQLite freelists or disk blocks, erase backups or contact external recipients. The old backup copies deliberately exist in temporary storage for the counterexample. Temporary directory cleanup is not secure erasure. The exported report contains case names, Boolean checks and explicit unqualified gates only, with no memory payloads, record or packet IDs, receipt bodies/digests, source commitments, database files or keys. Opaque native suppression identifiers remain inside the disposable store, not in exported evidence.

## Reproduction

Python 3.10+; no external packages after editable installation.

```sh
python -m pip install -e .
python -m unittest discover -s tests -p test_emet_governed_forgetting.py -v
python tests/test_emet_governed_forgetting.py --evidence > forgetting.json
```

CI executes on hosted Linux and Windows; separate existing regression workflow remains unchanged. The report is an executed fixture summary, not an authenticated deletion attestation. Test keys are deterministic public fixtures. Current trust custody, hostile administrator resistance, coordinated rollback of trust and evidence, recipient/source/backup deletion and physical erasure remain unqualified. No personal memory, production keys, real recipient communication or production authority. Next E8: evidence-only ecosystem verification across pinned native contracts, without exporting deleted data or granting execution.

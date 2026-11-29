# EMET Embodiment E2 — native memory continuity witness

Synthetic / authority NONE / status HELD. Related: [XiPhiOmega adoption tracker](https://github.com/MichaelWave369/XiPhiOmega/issues/19), XPO-015/016 and [Living Memory v1](LIVING_MEMORY_V1.md). This is a new isolated reference fixture, not an automatic LivingStore admission path, native XPO wire integration or production trust protocol.

## Native gap and controls

LivingStore's actual attached SQLite guard prevents resurrection after main-only rollback. Its documented threat model excludes coordinated rollback of both files. The test uses native create, register_identity, set_policy, add_gene, grant, evaluate, withdraw_consent and open against newly created disposable files. It captures a closed pre-withdrawal pair and a closed post-withdrawal pair. Native behavior controls: main-only rollback retains withdrawal; rolling back both can re-admit the old grant; current restart retains withdrawal. Rejected pairs are opened only in explicitly named synthetic negative controls.

The separate witness commits to exact bytes of both closed files using role-separated HMAC-SHA256, fixture context and integer generation. The verifier requires an externally retained expected receipt digest and generation in addition to the independently configured fixture key. Matching the pinned checkpoint does not authorize access, expression, transfer, learning or execution; every result remains HELD and authority NONE. Old signed checkpoint, same-generation competing checkpoint, wrong key/context, changed/mixed pair, active sidecar and aliased files are controlled. Rolling back the external trust pin as well is an explicit positive match negative control: no claim of defeating that adversary.

## Reproduction

Python 3.10+, standard library. From an isolated checkout:

```sh
python -m pip install -e .
python -m unittest discover -s tests -p test_emet_witness.py -v
```

CI runs this fixture on Linux and Windows and the existing suite remains separate. The witness reads bounded files without opening SQLite, does not publish content or raw content hashes and does not write either file. Fixture keys are public deterministic values. The test intentionally does not export database copies, receipts, secrets or memory data. HMAC binds key possession, not independent identity. External head is supplied by a trusted caller, not stored beside the databases. The code does not provision a separate administrator or trusted counter.

## Limitations

Exact-byte matching is deliberately strict and may refuse legitimate maintenance, schema changes or post-checkpoint writes. The checkpoint is not a semantic catalog proof or journal suffix proof. It requires caller-controlled closed, quiescent files; sidecar checks are not a concurrency lock or TOCTOU protection. A SQLite header is not validation of database integrity. Joint rollback of files, key/pin/trust configuration remains outside the guarantee. No physical deletion or protection of external backups; no production credentials; no personal store migration; no native admission hook. Next: current-consent semantic projection and independent witness custody, then a separately reviewed integration with existing PhiGenesis witness contracts. Preserve existing LivingStore behavior unchanged.

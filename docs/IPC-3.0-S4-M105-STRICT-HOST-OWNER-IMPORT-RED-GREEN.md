# S4 M105 · independent actual M owner strict-retirement RED/GREEN import gate

2026-12-13. Latest M original Host owner is independently source-pinned at `7e04090c48ee824cf9b67fe397a797c8445ee129`, S3 strict implementation at `c53846596e270b3def55e3a41a29fe987a74fac9`. Tool checks source; **not** actual compiled or loaded game binaries.

## Concrete production integration blocker

M's `experiments/ipc-3.0/direct-span/m105_original_s3_device_binding.h` currently calls:
```cpp
if(verified_.reset(identity_,next)!=ldb_m102::Status::Ok)
```
in `OriginalD3D9S3Device::proveOldEpochDrained`.

S3 verified that generic renderer `reset` can legitimately clear live unpinned COM registrations: this makes the original Host owner's old-session *proof method* unsafe in isolation. M's outer detach uses an additional Host Ledger quiescence gate; the finding is NOT evidence of a reachable in-game crash. New S3 API `resetAfterRetirement` prohibits new reset while live registrations remain and checks in-flight QI/COM Release pendingDrops atomically. S3 has already produced Windows actual original owner staging RED/GREEN and native Windows/Linux tests. The S4 gate independently checks the import is present in the *M-owned actual method* and not merely available somewhere else. It reports `BLOCKED_M_IMPORT_REQUIRED` until M imports **the updated S3 source AND changes the one method**.

Exact M patch:
```diff
-    if(verified_.reset(identity_,next)!=ldb_m102::Status::Ok)
+    if(verified_.resetAfterRetirement(identity_,next)!=ldb_m102::Status::Ok)
```
The original M Host build must also include the actual new S3 API implementation and resolve D3D9 IID linkage using one `initguid.h` owner TU or `dxguid.lib`; the S4 tool does not compile this integration. After actual M merge, rerun full native x86/x64 and official261 pixels/Reset, plus first actual game session, before requesting M106.

## Reproducible independent source audit

```powershell
py -3 scripts/s4_m105_strict_owner_import_gate.py --m-checkout pinned-m --s3-checkout pinned-s3 --m-commit 7e04090c48ee824cf9b67fe397a797c8445ee129 --s3-commit c53846596e270b3def55e3a41a29fe987a74fac9 --out S4-M105-OWNER-IMPORT-RESULT.json
```

`tests/test_s4_m105_strict_owner_import_gate.py` includes 7 RED/GREEN source mutations; CI `.github/workflows/ipc-3-s4-m105-strict-owner-import.yml` checks actual pinned Git commits and saves report on Windows/Ubuntu. **A green CI means the reviewer succeeded**, not that the old M owner imported strict reset; `result=BLOCKED_M_IMPORT_REQUIRED` must be honored. This is intentionally source-only, M106 remains unapproved, stable/M100/M90/M99 untouched, no player install.

## 2026-12-13 05:47Z exact actual M RED→GREEN upgrade

Earlier section describes the **historical M pinned RED** at `7e04090c48ee824cf9b67fe397a797c8445ee129`; it must not be used as the status of the latest M. M original #76 head `fd02618b397b1776916bf0751eed873d0ac71415` now actually imports `verified_.resetAfterRetirement(identity_,next)` in `m105_original_s3_device_binding.h` (Git blob `e1256e5b989823d93ca780b53686f8fc03d8c22f`), with `m102_verified_device.h` blob `0a3cd5bba9345eaf7d17ccc186f784ff6ac468de` supplying the API.

S4 updated independent CI `.github/workflows/ipc-3-s4-m105-strict-owner-import.yml` to source-check **both** exact M commits with a pinned S3 implementation: old method must report `BLOCKED_M_IMPORT_REQUIRED`; new method must report `SOURCE_READY_FOR_M_REBUILD` and require nonidentical owner SHA. Ubuntu CI #49073323621 has printed `S4_M105_OLD_OWNER_RED_FIXED_OWNER_GREEN_PASS source_only=1` (Windows status must be verified separately before claiming complete dual-OS pass). Thus the one-line *source* blocker is resolved by M, while M-owned full build/official DXVK261 pixels and the actual game session/frames/P99 remain separate and must not inherit this source success.


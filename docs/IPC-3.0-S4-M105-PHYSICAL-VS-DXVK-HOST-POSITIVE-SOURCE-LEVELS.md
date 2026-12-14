# S4 M105 P0 · real DXVK261 Host positive versus physical original Client and displayed pixels

Date 2026-12-13 UTC. S4 remains a source-read-only reviewer for M #76, never modifies production Host, Client or stable bridge.

## Actual pinned M source

Exact current experimental M commit `cee6e70f6977c89639273028213ce75b389adb00`:
- Original game Host reset staging `scripts/prepare_m105_original_create_device_runtime.py` Git blob `207911aaa3b10fc3d2241b992b3e725f7b553839`. Its real Host `0xfffc` branch still has `const bool m105ResetPositiveGateEnabled=false`. It checks actual Stop and original Pool readiness but does **not** permit a positive game reset.
- True official DXVK261 positive Host test `tests/ipc-3.0/direct-span/m105_original_real_dxvk_host_one_shot_reset.inl` Git blob `dc978a61c96648583c49c6bd578258a17983380c`. It genuinely attaches an original Host S3 owner to Device9, registers actual COM VB, checks S3 one-shot retire, preserves the game-owned COM reference, and verifies a 72B ACK. **Critically** its source code explicitly reports `source_stop_physically_proven=0 pool_physically_proven=0 backend_reset_executed=0 real_game_pixels=0`: STOP and original Pool bits are supplied by its own test, and the test does not execute a backend Reset or game rendering.
- M prior physical FIFO negative original x86→Host64 proof is valid for that separate original same-process-pair test, but it ends in a deliberate same-UID **S_FALSE** without actual S3 Device9 ownership. Two disjoint tests cannot be joined into one genuinely positive physical original Reset.

### Evidence tier matrix

| Tier | Verified separately | Not verified by that tier |
| --- | --- | --- |
| Source S2 Frozen + physical original FIFO STOP/Pool + Host S_FALSE | True Client32→Host64 process pair, same original UID and 72B control, frozen tokens retained after refusal | Real attached DXVK S3 positive ACK or backend Reset |
| Host official261/S3 positive standalone | Real Host Device9, S3 extra COM VB AddRef retirement, owner detach, same-UID ACK | Original physical Client32 STOP, matching source/Pool in same process pair, backend Reset, active game pixels |
| M source same-build compilation | Actual original client/host code builds, default-off | A playable game or successful original 0xfffc positive reset |
| True original positive reset | **Still blocked**; must combine above in one physical source/host session with verified COM callbacks and backend Reset HRESULT | No assertion of game success until captured |
| Dynamic actual display | **Still blocked**; present owner attestation alone is not physical moving frames | Host Present success does not prove Windows DWM output |

### New executable source-lock and provenance review

`scripts/s4_m105_p0_evidence_layer_source_audit.py` reads those **actual M files** from the pinned checkout, records SHA256, verifies the real game gate remains off and the positive Host standalone test retains its explicit four exclusions. A changed source is `SOURCE_DRIFT_REVIEW_REQUIRED`; known correct source is `SOURCE_LOCKED_DEFAULT_DENY_POSITIVE_SUBSYSTEM_ONLY`. Either verdict does not certify game Reset/pixels/M106. Eight mutation regression cases are in `tests/test_s4_m105_p0_evidence_layer_source_audit.py`. Windows+Linux source-pinned CI workflow `.github/workflows/ipc-3-s4-m105-p0-evidence-layer.yml`.

One reuse command:

```powershell
py -3 scripts/s4_m105_p0_evidence_layer_source_audit.py --m-checkout pinned-m --m-commit cee6e70f6977c89639273028213ce75b389adb00 --out S4-M105-LEVELS.json
```

The existing S4 one-run join `scripts/s4_m105_reset_display_evidence_join.py` remains the required *separate* same-build, same-original-session and same-Device visual/Reset evidence gate. It is not satisfied by this source-only audit, by a synthetic STOP flag, or by S1 Host Present provenance. The observed old Mode0 main menu frozen screen and 9.74s pre-Reset Client Swap Present gap remain P0. Do not request separate game tests, reuse future M unified capture after M actual Host permission and real physical chain are proven. Mode1/2, P99/FPS, M106 remain barred; stable v1.3.8/M100 unchanged.

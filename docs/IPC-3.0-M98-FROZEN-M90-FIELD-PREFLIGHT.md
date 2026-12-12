# M98 · Frozen M90 pre-capture package gate (no new runtime)

Central dispatch: [#29](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29), engineering [#20](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/20).
Base: M96 independent read-only research branch. DXVK: official v2.6.1, actual pinned backend SHA256 `21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86`.

## Scope
`scripts/m98_field_preflight.py` reads an **already extracted, original source-pinned M90 payload** and refuses any changed manifest file or matched native component, changed upstream M88 source identity, changed A/C/C+Shader-v5 profile settings, extra diagnostic logging, or incorrectly declared game-performance validation. It creates no binaries, modifies no files and never launches the game. This supplements the M90 original full payload verifier; it does not replace M90's genuine paired-process CI or S4's original PresentMon displayed-frame adjudicator.

```powershell
py -3 scripts/m98_field_preflight.py --package-root D:\\M90-original-extracted
```

A valid original payload prints `PACKAGE_READY_CAPTURE_NOT_ATTESTED`; **this is not permission to claim game performance or a gameplay smoke pass**. The package must be sourced from original [M90 #53](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/53) / actual [#48964711709](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48964711709); no recompilation or mixing DLLs. The test suite deliberately uses a fake backend: it can prove rejections but cannot establish full authentic-M90 acceptance without actual artifact bytes. Tests: `python -m unittest -v tests/test_m98_field_preflight.py` or `python -m unittest discover -s tests -p test_m98_field_preflight.py -v`.

## Stage after package gate

1. M separately tracks A map-entry failure, teardown execute AV `0xc0000005` at `0x000104b0`, and the 1x1 DXT1 `D3DERR_INVALIDCALL`; no causal bridge/DXVK attribution without an actual stack.
2. One original PresentMon **displayed interval** capture source is validated with S4 (real L4D2 client PID, unambiguous SwapChainAddress, original clock boundaries, absent/unproven loss recorded as unknown). Distinguish displayed-screen residency from present API cadence. Preserve original file/SHA and Host PID/session identity.
3. S4 first performs 3 A/A noise pairs on the same frozen M90 build, then 5 balanced A vs C+Shader-v5 pairs. Include C only for attribution. Prior M86 A and M90 C/v5 screenshots are not matched controls and are not rerun.
4. Primary adjudication is high-pressure flashlight-on displayed P99 and >50ms displayed frames/min. Ordinary/flashlight-off and 1% Low remain secondary. If actual original CSV, same-source A, ETW-loss proof or matched graphics/scene controls are missing, conclude **INSUFFICIENT_EVIDENCE**.
5. No merging M89/M93/M94, no new native opcodes, no release or default changes. Stop on graphics errors, hangs or mixed-build evidence; restore entire backup rather than one DLL.

The single unified game package belongs to M; S1/S2/S3/S4 do not request individual installations. M98 is only a read-only gate, and **no real M90 game P99 or new performance result was measured here**.

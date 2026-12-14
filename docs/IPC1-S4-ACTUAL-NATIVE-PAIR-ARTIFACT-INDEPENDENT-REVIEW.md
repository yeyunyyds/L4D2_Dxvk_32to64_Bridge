# S4 IPC1 actual binary pair — artifact-level third-party validation

Issue #108; S4 independent reviewer, distinct from S2 #109 owner and M105 P0.

## Observed upstream S2 milestone

S2 source-lock `NVIDIAGameWorks/dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e` with all seven original IPC Git blobs unchanged. [Actual S2 paired compile CI #49220747226 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49220747226), true Windows original Client32 `d3d9.dll` and Host64 `L4D2Bridge64.exe`, from one S2 build source commit `4fbfdbd3523ac06784e64516de62e08c91fa4055`.

S2 artifact ID **16719739557**, name **`ipc1-s2-NOT-PLAYER-READY-native-pair-49220747226`**. Another artifact 16719804436 is compiler logs. The first is not a legitimate user installation package. S2 x86/x64 compilation is fact; its original full command two-process transport, UID/Reply, blob, syncDataQueue backpressure, D3D9 Lock/Unlock, Reset, real pixels and high-pressure FPS remain unproven.

S3 #112 genuine original `IpcChannel` sidecar physical x86→Host64 successfully transports original 12B headers and blobs independently, but is not the compiled pair's full original `BridgeCommand` path. S3 also preserved a real negative: after `syncDataQueue` original finite retry exhaustion with no credit from the reader, original method returns `void` and DataQueue may overwrite occupied bytes. This is an **original IPC1 fail-open risk** to track during exact backpressure/slow consumer tests, not license to patch NVIDIA upstream or count a stalled run as a performance gain.

## New S4 artifact-level independent check

`scripts/s4_ipc1_actual_native_pair_artifact_gate.py` verifies the **actual uploaded pair bytes**, not a self-reported `*_PASS` log:
- Only five expected member files: 2 PE binaries, `source-receipt`, `outer-abi`, `paired-binary-receipt`; safe zip/path validation.
- PE32 Client DOS/NT Machine `0x014c`, optional header `0x10b`; PE32+ Host `0x8664`, optional `0x20b`. Computes actual SHA256 and compares every field against S2's uploaded manifest; refuses stale/wrong binaries or manifest paths.
- True pinned NVIDIA `9aa74f8` + fixed LDB control commit `939bf4f`, original seven Git SHA objects in source and pair receipt, matching LDB patch SHA256, outer ABI `transport_seven_unchanged` and zero later Client C19 constructors.
- Requires all runtime, live two-PID bridge, D3D9 upload, game pixel, FPS and player-ready booleans **FALSE**. Emits the honest milestone `ACTUAL_S2_COMPILE_ONLY_PAIR_INDEPENDENTLY_VERIFIED` and separate false gates for two-process bridge/credit/game/performance.

CI `.github/workflows/ipc1-s4-s2-real-pe-artifact.yml` uses GitHub's download-artifact from exact source run **49220747226**, independently on Ubuntu and Windows, with 14 adversarial tests for tampered PE architecture, SHA, source receipts and false player-ready claims. Saves only a SHA256/PE metadata review JSON; does not reupload compiled DLLs or run the binaries.

## Still required before any game or performance trial

M/S2 must demonstrate the **same actual compiled pair** in independent Client32 and Host64 processes: first original Command publish and matching Host reply by UID; original syncDataQueue wrap/reader-stall/timeout fail-safe; true D3D9 VB/IB/texture Lock and Unlock with source/Host checksums; Reset/exit; then pixels visibly changing and correct present ownership. Current S3 zero-reader fail-open reproduction is an especially important negative. S4 #110 A/B gate remains staged and inactive until gameplay correctness and central permission. Native shortcut state and modified ATI/state-dedup outer paths are explicit A/B confounds.

M105 frozen main menu remains separate P0; do not install the compile-only IPC1 pair in a player game, claim FPS improvement, release binaries or mutate stable v1.3.8/M100.

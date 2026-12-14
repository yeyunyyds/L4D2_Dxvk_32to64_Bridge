# S1 M105 P0 — One matched real Client32/Host64 Present UID archive

2026-12-14. Source-side research against M research `25917f85bb4c6c3f90f3db7d749b3d2a3245e2a7` (M #124 already merged). **Default-OFF only.** This is not a stable release or a newly authorized game replay.

## Why this is needed

M #124 already delivered a real matching Client32/Host64/official DXVK261 ZIP with S1 #118 owner-window probe, M #121 actual production gpD3DSwapChains Link/Present provenance, M #123 real Client constructor Link UID. But it does NOT compile S1 #125's original Client SwapChain Present UID vs actual Host FIFO Present UID probe.

S1 #125 independently passed the genuine x86 Client32 and x64 Host64 source builds, but only as source tests without packaging. This independent branch ports only the existing four S1 source/tests/docs blobs onto M #124 and adds a single-package extension. It does not edit M's packager, stable, M100 ABI, original game queue, DXVK261 source, Reset-positive gate, normal config or Present function bodies.

## Exact source staging (after #121/#123)

1. `python scripts/s1_m105_stage_original_present_uid.py` requires M #121 and #123 exact original stage receipts and unchanged SHA-locked generated source; appends sampled Client32 original SwapChain9 Present UID at source command-scope closure and actual Host64 original FIFO Present UID to SWAPCHAIN ENTER/RETURN. It never equates per-process Present counters or logs raw pointers. Both x86 and x64 original sources must compile with the explicit M105+S1 diagnostic flags.
2. An independent S1 CI workflow forks only M #124's existing already-proven full source→matched DXVK261 CI chain. It additionally asserts compiler markers for original Client32 **and** Host64 UID probes, exports the S1 source receipt and stages real game binaries. Original legacy Host32 remains experimental-hook OFF.
3. The original M #124 packager is invoked **unchanged**, producing an unshipped intermediate ZIP with the exact original binaries, default-off bridge.conf, safe rollback, original Host/Client source receipts and analysis scripts. `scripts/s1_m105_package_present_uid_overlay.py` then verifies the original ZIP manifest, source receipt chain, PE32/PE32+ identity, original binary SHA256, compiled S1 Client32/Host64 Present UID literals, the four existing auditor digests and untouched default-OFF config. It adds **one** new source-neutral same-run UID join analyzer and its exact source proof, updates the bundled audit manifest and writes **one final matching ZIP**. The intermediate is deleted and never uploaded.
4. The resulting one ZIP is for M's controlled adoption review; not user deployment. Original binary payloads are copied byte-for-byte. Existing M security tests and new S1 ZIP negatives run in CI.

## Future log analysis

From one clean original game launch only, after explicit authorization, use:

```powershell
py -3 M105-DIAGNOSTICS/s1_m105_p0_original_present_uid_join.py bridge-client.log bridge-host-x64.log
```

The parser proves only bounded original Client SwapChain9 Present source UID matching actual Host FIFO UID plus M #121/#123 verified production map/S3 Owner and backend return, if the caller supplied a genuine same-game log pair. It fails closed for missing/duplicate samples, wrong/missing original Link, different Host path, wrong FIFO UID, wrong Owner/map, failed HRESULT. Client log clocks are never compared to Host log clocks. Sample mismatch is **unknown**, not proof no Present.

**Even a full positive is NOT proof of physical displayed DWM frames, animation or a fixed frozen menu.** S4 independently checks actual changing game-window pixels. The historical audio/input-live frozen main-menu Reset regression is acknowledged; original `m105ResetPositiveGateEnabled=false` is NOT changed. No FPS benchmark, Mode1/2, user retest, M106, release or automatic installation.

## Avoid redundant builds/imports

M should not install S1 #122's alternate production Link observer; M #121/#123 already replace it. Prefer one source-locked import, one original Client32/Host64 pair, one matching official261 and one optional game trace once all offline CI gates pass. The purpose of this branch is a selective, reviewable integration candidate for the **M-owned** single game artifact, not a competing deployed distribution.

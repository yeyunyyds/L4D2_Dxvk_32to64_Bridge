# M77 — verified Remote-DXVK 2.0 integrated experimental checkpoint

**Scope:** experimental `experimental/ipc-3.0-pscs` only. Stable production `main` and release packages unchanged.

## Verified independent evidence

- [Main M74 same-source one-pass seven-mode x86 Client→x64 Host→custom DXVK #48908350752](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908350752): PASS, exact seven real process modes, eight per-cycle distinct full-frame hashes, Reset before/after, true exclusive v3 and v4 Draw receipts, real per-cycle v5 VB/IB uploads.
- [Isolated M77 actual seven-mode M74+M75 #48908657340](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908657340): PASS, real x64 Host bounded session route receipts match M73 independent Draw checks in **all seven modes**. Four ordinary/v5 upload variants and textured scalar: each 0 Direct, 8 NativeScalar Draw, 0 Generic; direct-v3 and texture-v4: each 8 Direct and 0 scalar; each Reset=1 and zero UID anomalies.
- [Isolated M77 real route-attested binary package #48909229849](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48909229849): PASS; inner `m77-verified-game-candidate.zip` SHA-256 `3f3adc105781165768b3e11b155abd7e27b06a22180f35380390b6e6b920cf10`. Original source SHA `5350dbb9b7fff8bc40c12d20d2910e88c64a3323`; 9 binary/config/offline reviewer file SHA entries checked. No in-game runs.
- [M77 source-locked combined Host overlay #48908943788](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908943788) PASS; [M77 strict source-only candidate rejection tests #48909178954](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48909178954) PASS.

These are **independent branch proofs**, not certification of their integrated combination. Main experimental CI must independently prove this exact source SHA before an M77 candidate from the integration branch is labeled green.

## Runtime contract

Bridge/modified DXVK matched full x86/x64 identities are required. Direct v3 and texture v4 require explicit selection. `LDB_M74_TEXTURE_V4` defaults 0. `LDB_M75_SUMMARY=1` adds **one** Host shutdown log entry with Direct/NativeScalar/GenericScalar Draws, Reset epoch, UID count and session identity; it never creates per-Draw strings. The bounded atomic counters remain active even at `LDB_M75_SUMMARY=0` and therefore an ON/OFF comparison cannot claim zero instrumentation overhead.

The four `compat / scalar-v5 / direct-v3-v5 / texture-v4-v5` profiles share the same DLLs and configuration. The actual Host log must be independently checked against selected profiles and linked to the actual process, not inferred from a profile label. The packaged `measurement/m75_host_attest.py`, `m75_review.py` and `m75_timeline.py` run *offline*, not in the rendering hot path.

## Game gate not yet reached

No L4D2 game FPS, presented-frame P99, >50ms/min event rate, 1% Low, x86 VA peak, flashlight-on performance, observer perturbation or anti-cheat compatibility has been measured by these synthetic tests. No stable release approval is implied. S4 owns the independent game A/A, AB/BA and observer cost decision. Avoid mixing this experiment's files with a previous production Bridge, DXVK or plugin; back up exact matched binaries first. 

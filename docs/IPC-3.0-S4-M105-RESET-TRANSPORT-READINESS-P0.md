# S4 M105 · P0 original Reset transport source readiness, real negative control

2026-12-13. Source pin: M #76 `3235aaa4a4d140207c0c703ddf6bf9a414bbbf6d`. Central #24 08:27Z mandates freeze P0 review, no Mode0 repeat player test or M106. This document provides an independent source-only admission gate for any later claim that original game Reset is integrated and safe.

## Four independent phases

1. **Protocol defined** — original FIFO opcode `0xfffc`, 72-byte source Offer/Host Accept structure, canonical M100 identity.
2. **Original Host dispatch staged** — `prepare_m105_original_create_device_runtime.py` installs existing `DeviceBridge` switch, uses the **same** original Host CreateDevice owner and original Response UID lane. Never claim a newly invented queue.
3. **Current Host default DENY** — real code calls `receiveOriginalResetDrain(m105ResetOffer, uint32_t(currentUID), m105ResetSource, true, false, false, m105ResetAck)`: the two `false` arguments represent deliberately **unproven** original Client writer stop and Host UploadPool credit drain. An S_FALSE reply with `M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN` is expected. Client's existing `originalResetMustStop` still returns DEVICELOST. No original game Reset success.
4. **Future real Reset enabled** — only after actual original x86 Writer mutex+source fence, authenticated original UID/epoch/Host challenge, last Client resource and Reply loan, Host pool loans, S3 COM Pin/pendingDrops/active callbacks, original Host Ledger and same-FIFO credit drain; then truly authenticated ACK, real backend Reset, new epoch and separately accepted rearm. No boolean fabricated from a wire Offer may count as proof.

Current M source is **stage 3**, not stage 4. It has the important safe default-deny protection. That does not explain the 9.7-second client Swapchain Present gap before Reset or prove a later displayed image update. Do not use later Host Present S_OK, first block accepted, continuing audio, or original S3 fixture CI as a game-playable verdict.

## Source-audit CLI and deterministic CI

From S4 PR #25 checkout, with the corresponding real M commit checked out in `pinned-m`:

```powershell
py -3 scripts/s4_m105_reset_transport_readiness.py --m-checkout pinned-m --m-commit 3235aaa4a4d140207c0c703ddf6bf9a414bbbf6d --out S4-RESET-READINESS.json
```

The script SHA256 fingerprints each actual file and emits `STAGED_DEFAULT_DENY_NO_GAME_RESET` versus earlier protocol/Host gaps. Even if source readiness eventually improves, result is only `SOURCE_REVIEW_NEEDED_NOT_RUNTIME_PROOF`: game Reset, animation, FPS and M106 are never auto-certified. Windows/Linux CI `ipc-3-s4-m105-reset-source-readiness.yml` requires an exact pinned original commit and the expected negative result. A future changed M revision must be assessed separately rather than silently reusing this fixture's green.

The S4 `scripts/s4_m105_mode0_freeze_counterexample.py` remains the independent frozen-display negative-control classification. The central triage tool is M-owned `scripts/analyze_m105_display_freeze.py`; avoid duplicated player logs, separate test installation or autonomous Mode1/2.

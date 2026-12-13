# S4 M105 P0 — exact build, session and display evidence admission

Latest central issue #24 2026-12-13 10:49 UTC: preserve latest real M BackendResetOnly one-shot source-native gate, add same-build evidence of Reset admission, backend once, legacy recovery and dynamic actual displayed pixels. Source host Present counts with uncertain Device ownership / stagnant pixels are an explicit negative control.

## Verified current M source baseline

M PR #76 commit `7cb6e1737d86b7d27a36f5eefdafb829960060c3` has source-pinned real producer STOP cacheline at original 0xfffc FIFO, imported S2 receipt freeze/HostRevoked and S3 live COM lease retirement helpers. Full same-source original Client32/Host64/official DXVK261 CI [#49098991556 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49098991556), source-only [#49098991560 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49098991560), Host source-gate [#49098991613 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49098991613). These validate real code compile/fixtures, not the user's real game Reset or continuing on-screen frames.

The new APIs are **not all wired** into actual Reset/ResetEx, and Host `m105ResetPositiveGateEnabled=false` remains intentional. An authentic STOP cacheline and actual pool snapshot alone do not imply a complete Host S3/COM retirement, a positive 72B same-UID ACK or a successful backend Reset. The independent M source-level ACK→backend gate RED→GREEN [S4 #49097637495](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49097637495) continues to stand; it must not be inflated to runtime evidence.

## One-run evidence matrix

| Required item | Same source/provenance rule | Current actual M player proof |
| --- | --- | --- |
| Exact Client x86/Host x64/Host D3D9 DLL SHA256 | the *installed* DLLs, matched to one package | unknown |
| Original Client↔Host authenticated session | matching actual per-session IDs and root Device owner | historical CreateDevice; current Reset case unknown |
| Original FIFO 0xfffc STOP, pool and Host S3/COM detach | positive independent original Host physical receipts, original same-UID ACK | source fixture only; real game unproven |
| Backend Reset/ResetEx once | matching Client+Host actual command UID + returned backend HRESULT | game unproven |
| Old legacy safely reopened | after authentic backend S_OK and original fresh epoch/ownership | game unproven |
| Present enter/return | Client Device/Swap and Host owned Device/Swap path, source timestamp sample | old Mode0 Present returned, not moving image |
| Actual visible-frame changes | independently attributed process, display swapchain, active moving scene | **not proven; old observed main menu frozen** |
| Frame pacing and performance/P99 | only after dynamic visible gameplay with no sampled gaps | blocked |

**Negative control:** earlier real Mode0 main menu had ~9.74s from Client SwapChain Present1 to Present2 before denied Reset, while Host Present returned success through count600 but user saw frozen screen. Never infer real pixels, device ownership or FPS from Host Present counters. The Client probe stopped logging on Runtime fault; absence of post-fault samples is not proof there were no calls.

## Executable no-invention join

`scripts/s4_m105_reset_display_evidence_join.py` consumes a small curated JSON with `schema=ldb.s4.m105.reset-display-join-input.v1` and `runs` containing `source` (three binary hashes, source/host session and device IDs), `reset` (offer, independent stop, whole pool drain, Host S3 retirement, 72B ack, backend once and matching S_OK, legacy reopen), `display` (Present samples, actual display sample count, changed physical digest count and independent screen/device attribution).

```powershell
py -3 scripts/s4_m105_reset_display_evidence_join.py --input S4-M105-SINGLE-BUILD-EVIDENCE.json --out S4-M105-RESET-DISPLAY-REVIEW.json
```

A self-reported chain can reach `SUBMITTED_RESET_AND_DISPLAY_EVIDENCE_REQUIRES_INDEPENDENT_REVIEW`; even that **never** becomes `reset_in_game_independently_proven`, `visible_motion_independently_proven`, or `fps_eligible` without separate authenticated logs / independent physical video provenance. If even one source SHA/session/Device identity or display capture is UNKNOWN, this classification remains blocked. Contradictions (return larger than enter, changing more digests than frames, both frozen and moving) fail closed.

Windows + Linux workflow `ipc-3-s4-m105-reset-display-join.yml` executes 16 source-neutral positive/negative contract tests, including two sessions not merged, Host Present600 with static picture, differing owner IDs, unknown physical samples and ACK without actual backend work. No raw user logs, frame screenshots, app-specific private paths or binaries are stored. M remains sole owner of any later combined experiment; S4 does not request an extra player test or touch M100/stable/Mode1/2.

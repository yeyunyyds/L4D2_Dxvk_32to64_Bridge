# S2 original default IPC1 credit exhaustion — native decision record

## Verdict (2026-12-14)

**Original default profile fails liveness admission.** This is now a real DLL/EXE observation after restoring the exact original NVIDIA Host post-command reader credit block, not an external watchdog inference. No new credit algorithm or timeout policy is introduced.

- [Windows run #49399438839](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49399438839), tested SHA `9f95a883da1a0990d5e8468903bc0cdf7c14b90b`, terminal FAILURE (admission intentionally red). Native evidence artifact [16815210652](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49399438839/artifacts/16815210652), archive SHA256 `71582ca35af8ce745ca65e4838bc211f48b531889f705e449eefb3cb4ee83bd0` matches upload log. Pristine research pair artifact 16814495868 (NOT PLAYER READY).
- Seven pinned NVIDIA IPC files unchanged, original Host post-command credit block restored verbatim, block SHA256 `aa28b2128e224257bc87c62f8437a276954486a38b16d08d2331aea352ad2f94`. Original NVIDIA source commit `9aa74f8dfad2188efbd0f717c64d9f8fa909787e`. This is source closure of credit integration, not certification of all LDB outer adaptation.
- Historical A-control [#49399582737](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49399582737) reproduced 105s external watchdog with deliberately omitted Host credit block; success of the classification workflow is not transport success. In A the Host published server position remains -1. A is not a faithful complete-original verdict.

## Native B outcomes with restored reader credit

| Scenario | Outcome |
|---|---|
| Default 96 MiB paced | Full CPU source parity, two wraps |
| Default unpaced, healthy Host | Full CPU source parity, two wraps, no exhaustion |
| Default paced, 1500ms Host pause | Recovery, full CPU source parity, two wraps |
| Default unpaced, 1500ms Host pause, original Client DLL | Original retry exhaustion, then completion |
| Same default unpaced delayed case with separate x86 credit observer | Same original retry exhaustion, then completion |

The unpaced delayed B and diagnostic B each report 302719 ms whole-run native progress, 301937 ms in the 12th VB Unlock (zero-based index 11). Both Client and Host exit code 0 after exhaustion; external watchdog did not terminate them. Host resumed after the 1500ms test pause, so this is not evidence of a permanently stopped Host.

## Actual blocked-command causal evidence

In the separate diagnostic x86 session, Client UID 30 is opcode 319 (VB Unlock). At BEFORE_BLOB tick 2944234 its writer position was 23068858 words. It did not return from the original send_data call until AFTER_BLOB tick 3246171, followed by AFTER_DTOR; writer position then 2097152. Original Client logs overwrite warning, wait, exact native max-retry exhaustion, and the misleading resolved message in that order.

During this same interval the Host receives and consumes UIDs 19 through 29. Last POST UID29 reports reader/published server position 23068854, expected position 23068853, reset_required=1. The original credit release requires both server_pos > expected_pos and reset_required=false; first condition true, second false. Sixty five-second samples in each delayed session show both actual processes alive, Client blocked in index 11, Host stopped after UID29, same credit state. Host does not consume UID30 until AFTER_BLOB/AFTER_DTOR. No Host credit-release log in either case. Original retry budget expires, writer clears credit flags and continues. This is consistent with S3 minimal source-exact circular wait; not merely the historical missing-credit bug. No infinite deadlock claim.

## Offline source-byte audit of recovered session

Downloaded actual artifact 16815210652 and independently rehashed Client/Host logs, GUIDs, raw fixture stdout/stderr and progress timelines against each matching receipt. Independently regenerated FNV64 from the fixture seeds with native C (not copied from Host) and verified all 30 records in each of healthy, delayed, diagnostic: 48B VB + 6B IB + 64B surface + 27×8MiB VB = 226492534 logical CPU-source bytes each, resource UIDs 8,10,13,19..45 monotonically increasing, two Host cursor wraps. **No CPU-source FNV mismatch in either post-timeout session**; no proof of all schedules or GPU readback. The original runner intentionally exits red on exhaustion before invoking parity verification; this independent offline audit fills that evidence gap without relabeling the red trial as green.

Reusable offline audit script `scripts/ipc1_s2_audit_default_credit_exhaustion.py` and Linux workflow `.github/workflows/ipc1-s2-offline-credit-audit.yml` consume the exact existing archive, not a fresh Windows run. The periodic FNV implementation is checked against independently generated C digests. It requires the pinned archive SHA, unique raw logs and receipts, correct default profile, real UID/cursor evidence and process outcomes, and reports negative admission separately from byte parity.

## Central decision required

S2 stops original IPC1 player candidate preparation. Preserve unmodified original seven files and current negative evidence, do not silently patch the NVIDIA algorithm. The observed roughly 302-second freeze under a bounded Host pause is a liveness blocker even if data hashes match afterward. S3/S4 may independently review the same raw data without repeating full native stress. Any future algorithm change needs a separate explicitly approved experimental branch and safety gate. No M105/stable v1.3.8 changes; no GPU pixels or FPS claim.

# S4 M105 P0 · original Mode0 main-menu frozen negative control

2026-12-13 UTC, central [#24](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/24) 08:27Z dispatch, original M #76 real log analysis at 07:53Z. **Mode0 main-menu still frozen while audio/input responds**; no Mode1/2 player retest, FPS, P99 or M106.

## Source observation versus inference

The user-provided one-session original Client32/Host64 ZIP was analyzed by M. S4 does **not** copy or publish the private archive or original game paths/source. The following bounded, anonymized event timeline originates from M's report:

| Relative original event | Result | Does NOT prove |
| --- | --- | --- |
| Effective `m105OriginalGameSession=True`, DrawMode0 | Actual opt-in handshake accepted | Display moving |
| 23:48:59.241 original DrawRoute=0 | Original Native Draw selected | Fresh visible pixels |
| 23:48:59.253 Client Swap Present count1 ENTER/ENQUEUED/RETURN (hr0) | Source FIFO admission and return sampled | Visible frame displayed |
| 23:48:59.257→59.303 Host SwapChain count1 ENTER/RETURN hr0 | Backend API returned | Successful compositing |
| 23:49:08.993 Client Swap count2 ENTER/ENQUEUED/RETURN (hr0) | ~9.74s gap to earlier Client Swap Present | What stalled between |
| 23:49:09.213 original Client `RESET_BLOCKED method=Reset draw_mode=0` | **Confirmed** M105 current Reset feature gap, source returns DEVICELOST | This later Reset explains already frozen pre-Reset picture |
| Host SwapChain sampled 3/16/60/120/600 RETURN hr0 after Reset | Backend Present continues returning | Actual moving image |
| User visual observation | **Screen frozen** while game audio/interaction alive | Render thread or GPU proven healthy |

Actual first source MUP1 UID-V2 block **absent in Mode0**, as required by its design. A prior report of M105 first V2 acceptance belonged to earlier Mode2 sessions, not this Mode0 session. Original Client Present probes stop after Runtime fault because `armedForDevice()` stops reporting; absence of later Client sampled markers **does not prove Client stopped calling Present**. Host continues responding; source frame progression and visible pixels are still unknown.

Two independent failures may coexist: (a) early stale image before 23:49:09 Reset; (b) afterwards Reset blocked with DEVICELOST and runtime fault. Correlation is NOT causation. Do not bypass Reset check merely for Mode0, because Host registered S3/ledger/epoch need authenticated retirement.

## Executable negative-control evidence gate

`scripts/s4_m105_mode0_freeze_counterexample.py` takes only an anonymized, source-neutral event JSON with effective config, user-observed freeze, same session ID, ordered relative timestamps and source-specific Present paths. This avoids scraping new logs or duplicating M's `analyze_m105_display_freeze.py`.

```powershell
py -3 scripts/s4_m105_mode0_freeze_counterexample.py --input MODE0-KNOWN-SESSION-EVENTS.json --out S4-MODE0-P0-NEGATIVE-CONTROL.json
```

Report explicitly distinguishes original 1→2 Client Swap interval, actual blocked Reset, Host Present returns after Reset and absent (not proven zero) Client sampled events. It **always** withholds moving-image proof, performance, Mode1/2 permission and M106. It verifies only supplied event consistency, not independent binary identity or physical display.

Synthetic regression `tests/test_s4_m105_mode0_freeze_counterexample.py` preserves the observed temporal ordering, checks that independent Host Device/Swapchain counters cannot cross-match, Mode0 typed path is rejected, sample gaps not treated as no rendering, and audio/input not confused with displayed frame continuity. Test times are sanitized rounded offsets, not a replacement for original trace.

## M-owned actual fix and subsequent evidence

M #76 has source-only 72B original FIFO Reset-destroy Offer/Accept `0xfffc`, but its staged Host switch presently fails closed, deliberately refusing when original Client Writer-stop / UploadPool credit drain is unauthenticated. **This is the correct interim safety property**, not a fixed Reset or playable game. It needs a real source mutex gate, old reply/credit and Host S3 COM retirement, then authenticated Reset ACK/actual backend Reset and new epoch. Separately inspect first 9.7s gap and actual Presenter pixels; do not proclaim a reset protocol fix solves the earlier freeze.

S4 only supplies the negative control and a minimal triage matrix. Stable v1.3.8 and frozen M100 unchanged, no extra user game test requested.

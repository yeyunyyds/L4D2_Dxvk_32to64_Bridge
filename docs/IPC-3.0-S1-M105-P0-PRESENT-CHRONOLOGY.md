# S1 M105 P0 — Client Present chronology (source-only)

**Scope:** S1 research child of [authenticated real DXVK261 device-present attribution PR #92](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/92); central [#29](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29) / S1 [#21](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/21).

Existing real frozen Mode0 game evidence: Client first two SwapChain Present callbacks separated by approximately 9.7 seconds BEFORE Reset was blocked. Host Present S_OK counts neither authenticate a particular game Device9 nor prove updated displayed pixels. Do NOT re-run old frozen Mode0 package.

## Independent new deliverable

- scripts/s1_m105_p0_present_chronology.py: read-only same-Client-log chronology: first return to second return, first return to second enter, each Enter→Return duration, Reset order; independent sampled Host DEVICE/SWAPCHAIN durations.
- tests/test_s1_m105_p0_present_chronology.py: nine synthetic tests: 9.7 seconds BETWEEN sampled calls vs WITHIN a call, Reset ordering, missing/negative/duplicate timestamps, midnight and cross-path count collision. No real user log.
- No game source/binary changes or new instrumentation: no queue, wire, Present hook, readback, Flush, M100 ABI, M90/M99 or stable release changes. Research DEFAULT UNATTACHED.

## Local command (existing paired private session logs only)

~~~powershell
# Preferred: directly inspect original multi-session LDB ZIP, no extraction or cross-session mixing
py -3 scripts/s1_m105_p0_present_chronology.py "path\to\L4D2BridgeLogs.zip"

# Or exactly one paired original session:
py -3 scripts/s1_m105_p0_present_chronology.py "path\to\bridge-client.log" "path\to\bridge-host-x64.log"
py -3 -m unittest discover -s tests -p "test_s1_m105_p0_present_chronology.py" -v
~~~

Do not upload player logs into GitHub; do not concatenate sessions. ZIP mode selects only original `bridge-client.log` / `bridge-host-x64.log` in the SAME directory, rejects ambiguous duplicate logs, `..` traversal, Windows-style paths, and files over 16 MiB, and emits only numbered anonymous session evidence. Missing Client or Host in a session remains `MISSING_PAIRED_CLIENT_OR_HOST_LOG`, never borrowed from another directory. Two direct-path inputs also remain supported. The output contains event-derived durations and fixed fail-closed evidence classification, not private log contents.

**Source-only native build is not required for this offline analysis.** [CI #49095907955](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49095907955) and [#49095915464](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49095915464) both reached TERMINAL SUCCESS at ZIP revision `c574bfe4`, including nine synthetic negative/positive unit tests. These tests do not use actual user game ZIPs or establish displayed pixels.

## Evidence boundaries

If Return1→Enter2 is approximately 9.7 seconds while both Enter→Return intervals are short, the gap is BETWEEN sampled callbacks, not proof of DXVK Present blocking. It still cannot distinguish game workload, Client sender starvation, queue backpressure, scheduler or other work. If Enter1→Return1 itself spans 9.7 seconds, that local call is slow; its cause remains unproven. Missing timestamps and duplicate count keys fail closed; undated midnight rollover is unknown.

Host DEVICE/SWAPCHAIN counts must never be joined just because numbers match. Client and Host absolute log timestamps are not calibrated for cross-process subtraction; cross-process_time_join_allowed always false. Sparse 1/2/3/16/60/120/600 sample logs cannot prove no intervening events. A Host Present return and a good RT/window metadata inspection cannot prove DWM/user pixels changed. Device association requires independent lifetime-safe authenticated Host Device9 proof (S1 #92) and actual on-screen movement remains an independent S4/M requirement.

## Ownership and outstanding P0

M/S2/S3 own actual source writer stop, original shared UploadPool/S3 loan+COM retirement, authentic UID Reset ACK, true old backend Reset and legacy recovery. S1 independently supports present/window proof; S4 independently validates real displayed frames. No Mode0 old package retest, no Mode1/2, no FPS/P99/M106 before a single M-owned fixed candidate. Stable v1.3.8 and original M100/M90/M99 remain untouched.

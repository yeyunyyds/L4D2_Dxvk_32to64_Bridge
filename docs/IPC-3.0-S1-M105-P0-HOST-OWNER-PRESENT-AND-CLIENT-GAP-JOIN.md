# S1 P0 — original Host Device/SwapChain provenance and Client 9.7 s gap join

**Scope:** read-only evidence analysis of *existing* original `bridge-client.log`
and `bridge-host-x64.log` from one installed run (or bounded paired ZIP).
No instrumentation change, original Host/Client/Reset/ABI/official261 code edit,
new game build, player retest, GPU readback or performance measurement.

**Pinned M source baseline at creation:** `9f4efa62a8046f5e3fb4092296dbc5a159010eba`
(#106 genuine physical x86→x64 FIFO + official261 Device9 Reset + real S3
native COM, both modes Win CI green). M's isolated #107 full
`OriginalHostCreateDeviceOwner` activation experiment is separate and its
runtime acceptance cannot be inferred from this parser.

## Run locally (do not upload user logs to source control)

```powershell
py -3 scripts/s1_m105_p0_present_identity_join.py "D:\path\to\L4D2BridgeLogs.zip" > s1-p0-audit.json
# or two logs already known to be from ONE run:
py -3 scripts/s1_m105_p0_present_identity_join.py bridge-client.log bridge-host-x64.log > s1-p0-audit.json
```

The bounded ZIP reader accepts at most eight session folders, uniquely pairs
the original Client/Host names **within each folder**, rejects traversals,
duplicate names and oversized member bodies, and never outputs paths or raw
Session/SwapChain/HWND correlation tokens.

## Source evidence and interpretation

1. **Client independent clock:** actual original SwapChain Present
   `ENTER,ENQUEUED,RETURN,SYNC_TIMEOUT` for counters 1 and 2. Report
   Return1→Return2, Return1→Enter2, and each Enter→Return from **Client
   timestamps only**. Missing clock, reused count, reverse wall clock or
   undated midnight return UNKNOWN. A ~9700 ms Return1→Enter2 gap does not
   prove the first Present blocked; nor identify any Render, Queue or DWM cause.
2. **Host independent paths:** match `M105_GAME_HOST_PRESENT_ENTER`, S1
   `S1_M105_GAME_HOST_PRESENT_OWNER` and
   `M105_GAME_HOST_PRESENT_RETURN` by **both** `path=DEVICE|SWAPCHAIN`
   and `count`. Enforce ENTER line comes first, OWNER metadata comes next,
   RETURN last; reject counter reuse, missing events or ambiguous phase. The
   S1 Owner log is emitted **after** backend execution but describes metadata
   inspected *before the real Present* within that backend call.
3. **Strict attribution:** `authenticated=1`, nonzero `session_tag`,
   `stream`, `epoch`, `swapchain_tag` and exact
   `phase=BEFORE_PRESENT_ON_BACKEND` are needed for a positive **Host
   D3D9 target metadata** result. `window_tag=0` is allowed when HWND
   cannot be proven alive; a nonzero tag is required if `hwnd_alive=1`.
   `authenticated=0` must have all identifying tags zero.
4. **Reset candidate segmentation:** on ONE Host path, a change of reported
   session, stream or epoch is a **candidate**, never a genuine Reset proof.
   Equal anonymous window tokens (same Host process) support only a same
   handle comparison; handle reuse and actual onscreen visibility remain
   unproven. Device and SwapChain counters must never cross-join.
5. **Stage separation:** the actual Host `RETURN hr=0` means a backend
   API returned `D3D_OK`, **not** that Windows displayed different pixels.
   There is NO cross-Client/Host timestamp subtraction or UID join. Actual
   S3 full HostOwner/loan/reset, backend Device9 Reset, and moving physical
   swapchain captures are evaluated by M and S4 separately.

This tool intentionally emits
`original_com_d3d9_owner_proven_in_game=false`,
`physical_display_changed_proven=false`,
`reset_completed_in_game_proven=false`,
`gameplay_freeze_fixed_proven=false` even when metadata evidence is
positive. S4 physical display evidence is an independent trust boundary.

**No new gameplay test authorized.** Original Mode0 frozen main menu, reported
~9.7 s early Present interval, and positive game Reset remain P0; do not rank
FPS/P99, test Mode1/2, release M106 or touch stable v1.3.8/M100 ABI based on
this offline evidence.

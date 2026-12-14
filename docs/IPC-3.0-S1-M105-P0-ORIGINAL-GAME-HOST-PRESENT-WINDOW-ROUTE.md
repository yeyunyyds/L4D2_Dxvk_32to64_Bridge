# S1 P0 — original game Host Presenter window routing / Backbuffer target (read-only)

## Context

M #117 merged true original C53 x86 Client32 generic Present UID/order into
Host64 real official261 Device9 twice, with different GPU implicit Backbuffer
contents and genuine Present S_OK. However that native fixture uses a
**test-only Host command processor**. It does not exercise the actual game's
production Host Present switch or demonstrate that DWM displayed different
physical frames. S1 #115/#116 validated the authentic HostOwner target and
direct Device9 Present separately. The live game historically continued
audio/input with a frozen menu picture; early Client SwapChain Present
Return1→Return2 was ~9.7 seconds in the earlier report.

One unresolved, cheap-to-audit hypothesis is **the wrong, invisible,
minimized, foreign-process, monitor-less or dimensionally unexpected
Present destination HWND**, even where DXVK returns S_OK.

## Change

The original S1 **default OFF** Host64 instrumentation
`scripts/s1_m105_stage_original_host_present_owner.py` is run only *after*
M's original full CreateDevice/Host/S3/Reset staging with source SHA locks.
It already captures an authenticated S3 OriginalHostOwner Device9 + epoch on
the real original FIFO reader and executes optional D3D9 metadata getters
inside the existing synchronous backend Present callback. This change
**reuses fields ALREADY COMPUTED** in the S1 Snapshot and prints exactly
14 extra numeric/boolean fields at sparse original DEVICE/SWAPCHAIN samples:

`window_visible, window_host_process, window_monitor, window_focus_match,
window_override, present_params, backbuffer_valid, backbuffer_width,
backbuffer_height, client_width, client_height, surface_equal_size,
swap_effect, backbuffer_format`.

Existing `session_tag,stream,epoch,swapchain_tag,window_tag` remain
comparison-only. No HWND, COM pointer, process ID, salts or private paths
are logged. The probe introduces **zero new D3D9 COM getter calls** because
all fields already existed on `m105_p0_surface::Snapshot`. No extra
Present, GPU readback, Vk/DWM sync, IPC, thread or command queue.

**Host window process ownership false is not automatically bad.** The
Windows HWND may legitimately be in another process; backbuffer/client
dimensions may legitimately differ with scaling; RT0 may legitimately be
an offscreen target awaiting a blit. Likewise invisible/off-monitor is a
**candidate for investigation**, not proven root cause.

## Analyzer

`scripts/s1_m105_p0_present_identity_join.py` keeps the strict S1 #111
path+counter+line-order Owner join. The new `window_target_route_stage`
has separate categories for old, uninstrumented logs; absent Owner;
malformed booleans; missing/dead HWND; nonpositive client area; invalid
Backbuffer or PresentParameters; invisible window; missing monitor;
and valid-looking window/Backbuffer **metadata only**. The classifier
does NOT infer visible game frames from S_OK or changed game pixels.
Source S1 Owner provenance stage and genuine reset protocol are not
modified, nor are the original game M Client/Host/Reset sources.

The analyzer deliberately does **not** subtract Client/Host timestamps,
join DEVICE/SWAPCHAIN count=1 across independent counters, or export raw
session/window tokens. It preserves ZIP same-folder pairing and the
existing 8-session/16MiB-per-log caps. One old flag-OFF log cannot
magically prove an incorrect window; it returns UNINSTRUMENTED.

### Standalone offline invocation (no new player run)

```powershell
py -3 scripts/s1_m105_p0_present_identity_join.py L4D2BridgeLogs.zip > s1-route-audit.json
```

Requires Host diagnostic compiled opt-in
`/DLDB_M105_P0_OWNER_PRESENT_AUDIT=1` and M experimental original
queue Hook with matched original Host64 binary. Without such binary,
the new fields are absent and the auditor reports UNKNOWN rather than
falsely concluding wrong HWND. The analysis does **not** require M to
enable game positive Reset; `m105ResetPositiveGateEnabled=false`
remains intact.

### Native CI and scope

A dedicated Windows CI stages original C53 real Client32/Host64 source
after current M owner/reset, then compiles the actual Host64 source with
S1 explicit flag ON, verifying both original Present switch paths
include all 14 new metadata fields. Linux CI covers reader/source
safety and synthetic route/legacy/invalid/mismatch cases.

This is a **source + native compilation gate**, not a native game run.
No Windows compositor frames, in-game original Client→Host Present
delivery, or gameplay recovery are claimed. After independent source
verification, M and S4 can use the fields on ONE authorized integrated
game capture to separate an invalid Present target from valid-looking
target-but-frozen pixels. The latter still needs independent displayed
frame checks, not more Host metadata. No FPS/P99, Mode1/2, M106, stable
v1.3.8 or M100 ABI modifications.

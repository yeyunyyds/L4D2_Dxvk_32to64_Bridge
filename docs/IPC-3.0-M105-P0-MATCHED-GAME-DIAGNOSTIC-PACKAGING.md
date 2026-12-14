# M105 P0: one matched game diagnostic archive (CI only)

## Source and runtime boundary

This research workflow takes one immutable original C53 source commit,
stages the actual M105 HostOwner/V2/Reset source, then merges the prior
original S1 #118 Owner/Window diagnostics, M #121 real production Host
gpD3DSwapChains Link-to-SwapChain Present pointer owner attribution, and
M #123 actual Client32 implicit SwapChain constructor original Link UID
witness. It compiles both actual x86 Client32 and x64 Host64 with the
single explicit diagnostic flag enabled. The legacy x86 Host32 is built
with the experimental queue hook disabled.

The separately built official DXVK261 x64 public receiver must pass the
original binary/exports check. Packaging refuses a missing or wrong PE,
missing embedded Client32 or Host64 audit literals, unmatched Host source
receipt, replaced backend, default-on game config, enabled DrawMode1/2,
or absent known prior frozen-menu warning.

The resulting unified ZIP keeps exactly the ordinary matched game bin
layout plus one uninstalled explicit opt-in config and four bundled
source-neutral log interpreters. The default installed bridge.conf
keeps client.m105OriginalGameSession = False and original DrawMode = 0.

## No gameplay or display claim

CI compiler attestation and a successful ZIP do NOT prove a game run,
two different Windows/compositor displayed frames, or recovered main-menu
animation. Historical Mode0 menu Reset was denied and an audio/input-live
but visually frozen menu was reproduced. The original source
m105ResetPositiveGateEnabled=false is mandatory in this workflow.

The archive is for a single independently authorized test only, not an
install recommendation or a release. The matched previous Client DLL,
Host and DXVK DLL plus original bridge.conf must be backed up together,
and rollback must restore those exact files as one set.

## Future one-session observation

Only when a dedicated game test is authorized, collect a same-launch
Client32 log, original Host64 log and independent visual frame evidence.
The included two-log analyzer requires genuine Client Link UID to match
the actual Host Link UID and a same-path/count Host ENTER, real mapped
Link/Owner, and backend Present return. It refuses duplicate or missing
records and unrelated Device9 Present counts. Positive internal
Backbuffer pixels or Present S_OK alone are not DWM pixel proof.

No FPS measurement, Mode1/2 or continuous gameplay trial should follow
until physically changing game-window pixels and safe Reset are proven.
Stable v1.3.8, M100 ABI and production game installation are untouched.

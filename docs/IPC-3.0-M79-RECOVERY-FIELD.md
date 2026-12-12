# M79: OOM guard + unified first-game field capture (research)

**Not a v1.3.7 release.** The same x86 Bridge Client, x64 Bridge Host and
M79 patched x64 DXVK from one CI artifact MUST be installed together.
It carries the original M78 bridge.conf profile A/B/C, S2 FR4 Client
counters, S3 original DXVK Fence+DISCARD histograms, S4 route evidence,
and independent S1 v5 receiver export (S1 v5 actual Host routing remains
unimplemented, so do not claim shader direct bypass in game).

The M79 patch protects actual DXVK 3.2.1 Buffer/Image allocation-null
returns. It rolls back a partially constructed resource's allocator map
registration and reports a D3D9 out-of-video-memory error rather than an
access violation. **It does not increase available VRAM or prove that
resource allocation will succeed.** Existing DXT1 invalid textures are
still intentionally rejected. One-shot fault injection is never armed by
the game and exists only for a real Windows DXVK fixture.

## Single session; zero new launcher and no per-draw logging

1. Exit L4D2 and both Bridge Hosts completely. Back up the existing bin/
   DXVK and Bridge files. Extract the single CI M79 field artifact over
   your isolated experimental L4D2 installation; no separate S1–S4 packages.
2. In bin/.l4d2bridge/bridge.conf, set exactly one key:
   experimental.m78Profile = A
   (If boot still fails, capture the failure once; do not try B/C yet.)
3. In Steam launch with -vulkan -insecure -windowed. If playable, use the
   same map and settings with three consecutive 60–90 second sections:
   empty view, hordes flashlight OFF, hordes flashlight ON, and record the
   section boundaries. Include actual PresentMon original CSV for displayed
   frame-time analysis; plain in-game FPS cannot substitute for that.
4. After fully quitting the game and Host, run from the extracted
   measurement directory:
   python m79_collect_field.py --game-root "D:/Steam/steamapps/common/Left 4 Dead 2" --mode A --out M79-A-session.zip --presentmon path/to/presentmon-original.csv
   Omit --presentmon only if the original CSV is unavailable; this loses
   displayed-P99 validation. Upload the one ZIP together with boundaries
   if they were not embedded in raw session files.

The collector never starts or changes the game, never overwrites ZIP,
records file SHA256 and actual raw Host profile/route/S3 receipts where
present. After the first working game session, compare A with the previously
stable 1.3.7 on the same map and the same DXVK control as separately
attributed configurations; do not claim any speedup from synthetic CI.

Do not time with LDB_M73_ROUTE_PROOF=1 or other per-draw verbose debug flags.
S3 debug option LDB_S3_DXVK_DISCARD_THROTTLE=1 requires process inheritance;
absence of real receipt means unavailable, not zero.

## Hard acceptance gates

The CI package is eligible for a first limited field run only after the real
Windows x64 DXVK Vulkan-device fault test demonstrates **both** one-shot
failure paths, typed D3D9 HRESULT, normal resource recovery, and the unchanged
invalid DXT1 rejection, followed by the actual x86 Client/x64 Host v3/v4/v5
paired seven-mode and three bridge.conf profiles. A source compile alone is
insufficient. This gate does NOT claim the original real-game allocations
can succeed or that the separate Client-side KERNELBASE crash is fixed.

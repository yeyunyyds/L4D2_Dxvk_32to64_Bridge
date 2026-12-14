# S1 P0 — original Host LinkSwapchain map to actual SwapChain::Present provenance

## Why this is different from M #117/#119 and S1 #115/#116

[M #119](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/119)
proved that a real x86 Client32 original generic LinkSwapchain command and two
genuine generic SwapChain Present opcodes/UIDs reach a **test-only** Host64
handler; official DXVK261 SwapChain9::Present returned S_OK twice with different
backbuffer readbacks. However M's test uses its own temporary local
x86-handle-to-COM mapping, **not production**
`gpD3DSwapChains[pClientSwapchain]` and the actual game Host64 Present switch.

S1 #118, which this branch builds on, separately compiles opt-in **actual
production Host Presenter** S3-Owner/window diagnostic fields. Neither
positive validates the live game's frozen menu pixels or Windows compositor.

The original NVIDIA bridge source, independently inspected at immutable
`NVIDIAGameWorks/dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e`,
contains:

```cpp
// Actual original Host LinkSwapchain case (unchanged here):
const auto hresult = pD3DDevice->GetSwapChain(0, &pSwapChain);
if (SUCCEEDED(hresult)) {
  gpD3DSwapChains[pClientSwapchain] = pSwapChain;
}

// Later original Host SwapChain Present resolves its own pSwapChainHandle
// through GET_RES(pSwapChain, gpD3DSwapChains), and calls:
pSwapChain->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion, dwFlags);
```

## New default-OFF S1 source audit

The new `scripts/s1_m105_stage_original_host_swapchain_link_join.py`
runs **only after** the exact original M source staging **and** S1 #118's
previous real Host Owner source stage (source SHA256 and manifest-locked).
It rejects a missing, duplicated, or changed original production Host
Link/Present code region. It modifies **only the generated disposable
Host `server/main.cpp`**, never the M tracked original source files.

Behind the existing opt-in `LDB_M105_P0_OWNER_PRESENT_AUDIT=1` Host64 flag:

1. Just **after** the *existing* original LinkSwapchain
   `gpD3DSwapChains[pClientSwapchain] = pSwapChain`, use a **read-only**
   map lookup and log one bounded diagnostic for the first 128 Link
   events (or UNKNOWN if absent). Record `mapped`, optional authenticated
   owner at link, and opaque process-local salted tags for the actual
   x86 Client handle and real x64 COM chain pointer. No raw addresses.
   It is entirely possible for Link to happen *before* M105 HostOwner
   installation; `owner_at_link=0` by itself is **not a failure**.
2. At the **actual original Host SwapChain Present switch**, reuse the
   already staged S1 Owner log. It appends only three read-only fields:
   `link_handle_tag`, `mapped_chain_tag` and
   `map_entry_matches`. The existing D3D9 COM getters remain within
   the same backend Present lambda, which still invokes the original
   SwapChain9::Present exactly once.
3. `scripts/s1_m105_p0_link_swapchain_present_join.py` compares these
   Link and Present records only **within the same original Host64 log**,
   requiring correct line order, exact original path=SWAPCHAIN,
   S1 #111's own strict path/count ENTER/OWNER/RETURN and authenticated
   Owner, matching *both* anonymous handle and COM-chain tags, and
   present-side map coherence. Reused handle Link rows, a missing Link,
   wrong COM chain or uninstrumented Owner remain **UNKNOWN or mismatch**;
   no cross-Device count pairing or fabricated positive.

The tags are diagnostic-only and are deliberately never emitted by the
analyzer. They cannot be used as host session authentication primitives,
and hash collisions or truncated Link logs cannot be excluded. No new
D3D9 COM getters, extra GPU readback, Present, semaphore, queue, IPC
traffic, COM AddRef, window modification or worker is introduced.
All such checks run only under the opt-in Host64 diagnostic flag.

## Test boundaries and handoff

The Windows native workflow (based on prior successful S1 #118
full actual original M C53 source staging) ensures this *actual* Host64
source builds with **both** real Host original SwapChain and Device
Present switches and the original production LinkSwapchain map. Ubuntu
runs the source-only pin and nine fail-closed synthetic parser scenarios:
correct link, link-before-Owner, absent/duplicate Link,
wrong COM pointer, missing map, handle reuse, Device-vs-SwapChain
mismatch, and no leaked raw tokens.

A successful build proves **the production Host source can carry this
diagnostic**, **not** that the actual L4D2 game executed the probes,
or that a production game Present succeeded/updated pixels.

When M permits one **new matched unified** original game run, use the
existing paired Client+Host original logs; evaluate S1 #111's strict
Host owner/path/Client ~9.7-second gap join AND this separate Host-only
Link lineage without assuming correlated Client/Host clocks:

```powershell
py -3 scripts/s1_m105_p0_present_identity_join.py L4D2BridgeLogs.zip > s1-p0-owner.json
py -3 scripts/s1_m105_p0_link_swapchain_present_join.py bridge-host-x64.log > s1-p0-link.json
```

S4 still must prove **two changed actually displayed** menu frames,
not merely COM device/swapchain mapping, changed GPU Backbuffer or API
Present S_OK. Game positive Reset gate `m105ResetPositiveGateEnabled=false`
and stable v1.3.8/M100 ABI remain untouched; no user replay, Mode1/2,
FPS/P99, M106 or performance claim.

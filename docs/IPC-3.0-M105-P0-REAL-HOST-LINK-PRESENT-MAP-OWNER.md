# M105 P0 — actual original Host LinkSwapchain -> map -> Present provenance

## Source and proof boundary

This opt-in diagnostic is applied to the prepared original LDB Host64
server/main.cpp AFTER source-locked C53 M105 CreateDevice/S3/Reset and
merged S1 #118 Host Presenter audit. It is NOT an isolated surrogate switch.

The previous real x86 Client32 -> x64 Host64 test #119 proved original
LinkSwapchain and two generic SwapChain9 Present messages, official261
real implicit SwapChain COM, two different presentable Backbuffer GPU
readbacks, and both real SwapChain9::Present S_OK. But #119's Host map
was TEST-LOCAL; it did not exercise the real game Host gpD3DSwapChains.

## Production source hook sites

1. The actual LinkSwapchain case keeps its original
   gpD3DSwapChains[pClientSwapchain] = pSwapChain assignment and
   records the true original x86 handle, Host FIFO UID, Host Device9 and
   SwapChain9 COM pointer identities only AFTER successful real assignment.
   No additional COM GetDevice or AddRef; no added IPC or GPU operations.
2. The actual Host SwapChain9 Present case, on the original FIFO reader
   and BEFORE the same backend call, checks recorded Link, current
   gpD3DSwapChains map, actual mapped SwapChain receiver and the verified
   S3 HostOwner Device9 (borrowed from S1's already-authenticated reader
   claim). Only exact simultaneous matches are positive. No raw COM/HWND/PID
   is emitted. The single real DXVK261 Present call remains unchanged.
3. The actual LDB Host SwapChain Destroy case invalidates the record
   BEFORE the real gSwapchainReferences.releaseChildren/release COM
   ownership path, which differs from original NVIDIA's safeDestroy.
   Both original Device9 Reset/ResetEx cases invalidate that device's
   old links before Reset. No extra COM references are retained.
4. A fixed 128-slot stack/static registry never allocates or evicts a
   live record to claim false ownership. Overflow fails closed.

## Legitimate pre-owner Link

Client's original implicit SwapChain constructor sends Link BEFORE the
later M105 original 0xfffd HostOwner handshake may activate. Therefore
a pre-owner Link must be recorded as an UNAUTHENTICATED CANDIDATE. It is
compared against the authenticated S3 Device9 only at a later original
SwapChain Present. Pre-owner status is a diagnostic, not an error.

## One-game-run log use

Under explicit opt-in Host compiler flag LDB_M105_P0_OWNER_PRESENT_AUDIT=1
and the already required experimental queue-hook flag, sparse actual Host
SWAPCHAIN samples append one comparison-only record:

    M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=1 link_seen=1 preowner_link=1 link_uid=13 map_match=1 chain_match=1 owner_match=1 authenticated=1 phase=BEFORE_PRESENT_ON_ORIGINAL_READER

Original Host log analysis requires strict same-path/count line order:

    M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=N
    M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=N ...
    S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN count=N ...
    M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=N hr=0

Run a bounded read-only Host source-neutral log classifier:

    python scripts/m105_p0_actual_host_swap_link_join.py bridge-host-x64.log

The classifier refuses duplicate/reused counts, absent original Link
metadata, wrong map/receiver, different verified Host Device9 and
invalid same-Reader line order. It does not disclose raw Windows handles,
COM pointers or log paths, does not mix DEVICE/SWAPCHAIN counters, and
does not join across unsynchronized Client/Host wall clocks.

## Remaining mandatory game and display proof

A future single real game session must additionally prove Client32's
original Link/SwapChain Present UIDs match Host's true original queue
heads, that the presentable game window is the intended displayed HWND,
and that S4 independently observed two changing physically displayed
window frames. All positive internal COM mapping and backend S_OK claims
still leave game pixels UNKNOWN.

Default M105 Reset positive gate stays FALSE; M100 ABI, bridge.conf,
production native shortcut whitelist, DXVK261 binary and stable v1.3.8
remain untouched. No game session was executed by this CI.

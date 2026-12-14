# M105 P0 — genuine original SwapChain Present path (offline, test only)

## Critical original routing distinction

Pinned NVIDIA upstream dxvk-remix at
9aa74f8dfad2188efbd0f717c64d9f8fa909787e defines TWO different
presentation command paths:

- Client Direct3DDevice9Ex_LSS::Present delegates to
  m_pSwapchain->Present, then emits ORIGINAL generic
  IDirect3DSwapChain9_Present using the Client swapchain handle.
- Implicit Client SwapChain init uses IDirect3DDevice9Ex_LinkSwapchain.
  Original Host resolves the x86 handle through gpD3DSwapChains,
  populated by Device9::GetSwapChain(0) at the Link opcode.
- Original Host SwapChain9::Present consumes optional RECT x2, HWND,
  RGNDATA and DWORD flags and performs real swapchain->Present.
- M merged #117 only used generic IDirect3DDevice9Ex_Present to a
  test-only Host handler, NOT this normal Client SwapChain path.

## M isolated PR #119 native experiment

Using same actual source-pinned original C53 physical FIFO, actual x86
Client32 + x64 Host64, official DXVK261, true HostOwner 0xfffd, S3 VB
lifecycle, postarm public M100 V2 through LoanFence, and physical
0xfffc Stop/S3 retire/real backend Reset:

1. Client32 publishes genuine original generic LinkSwapchain with an exact
   original UID and a unique test x86 swapchain handle.
2. Client32 publishes two genuine generic SwapChain9 Present commands,
   each with exact original UID, 2 nullable RECT blobs, null HWND, nullable
   RGNDATA and flags, waiting for x64 completion after each.
3. Host64 test-only reader validates matching original FIFO and complete
   x86 link UID/handle before the two SwapChain Present heads.
4. Real official261 Device9 supplies the actual implicit SwapChain COM;
   Host checks actual GetDevice identity and real HWND, reads two different
   native implicit SwapChain Backbuffer frames using GPU readback, and calls
   REAL IDirect3DSwapChain9::Present twice requiring D3D_OK.
5. Extra SwapChain and backbuffer COM refs must be released BEFORE the
   already-positive original physical Stop/Pool/HostOwner Reset.

This probe uses a **test-only local x86 handle→COM mapping** matching the
wire shape of Host gpD3DSwapChains. It is NOT the production Host switch,
so it cannot prove the game Host map is populated correctly. Nor do
successful DXVK backbuffer readbacks/Present imply Windows compositor
displayed new pixels.

## Remaining mandatory real game evidence

Actual Client SwapChain Present -> actual Host original generic queue ->
actual production gpD3DSwapChains correct x86 handle and same owner ->
actual backend SwapChain Present return -> independent S4 TWO changing
physically displayed frames. Client/Host timing and device/path/count
identity need to be correlated without mixing Device9 and SwapChain9
counters (S1 #111 auditor).

Before real displayed-frame success keep m105ResetPositiveGateEnabled=false
and do not infer recovered game visuals, Mode1/2, fps or benchmark gains.
M100 ABI and stable v1.3.8 are unchanged.

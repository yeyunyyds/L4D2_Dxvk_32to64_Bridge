# M105 P0: genuine Client32 original generic Present → real Host64 DXVK261 Backbuffer

**Offline test-only native C53 proof. Not a production game frame or compositor capture.**

## What was already proven

M merged #107 authentic original 0xfffd HostOwner creation, 64-byte S3
resource receipt and physical 0xfffc STOP/Pool/Reset in the same actual
x86 Client32 and x64 Host64 processes. M merged #114 added one
post-handshake V2 public SetVSFloat delivered through the production
HostOwner LoanFence. S1 merged #115 proved native official261 HostOwner
D3D9 Device9/implicit SwapChain/Backbuffer/HWND target.

The C53 PSCS Native scalar whitelist intentionally covers only a limited
set of state/draw commands. **Present is not supported by Native**, and
must NOT be added to that fastpath solely to make the fixture pass.
A previous test-only Native submit correctly failed closed. This proof
uses the **original generic DeviceBridge::Command Present**, retaining
the actual original writer UID, command argument framing, Host ordered
queue head and the original generic Reader completion path.

Those do **not** prove Client32 Present commands are delivered or that
the Backbuffer handed to Present has new frame content.

## PR #117 exact physical test

1. The original x86 C53 Writer obtains an authenticated UID80 HostOwner
   Accept, sends real original post-arm CreateVB with a checked 64B S3
   receipt, and sends one true M100 V2 SetVSFloat with the fresh Owner key.
2. Host64 consumes that V2 through actual owner.consumeOriginalHeadWithLoanFence
   and refunds real original UploadPool credits.
3. Client32 sends two actual C53 Native
   Commands::IDirect3DDevice9Ex_Present heads with original contiguous UIDs,
   each containing exactly four null presentation arguments. Client waits
   for Host completion event after each, not just native publish success.
4. Host64 owns each actual original FIFO generic command head, verifies exact UID,
   opcode and 16-byte payload and still checks the live HostOwner Endpoint.
   **A test-only Host handler** (NOT the game's real Host Present switch)
   then executes real official261 Clear with two different RGB colors.
5. Before each real official261 IDirect3DDevice9::Present, Host64 reads
   the **actual implicit swapchain Backbuffer** using GetRenderTargetData
   into D3DPOOL_SYSTEMMEM and validates exact different RGB pixels.
   Reading an arbitrary RenderTarget0 is explicitly insufficient:
   offscreen RT0 can change while the Present Backbuffer remains stale.
6. The Host then calls actual DXVK261 Device9::Present and requires S_OK,
   and only then signals the original x86 completion. After both frames,
   the same process completes physical x86 STOP and original Pool double
   barrier, true S3/HostOwner epoch retire, UID72 ACK, native backend
   Reset(S_OK), x86 Writer reopen and all COM releases before DLL unload.
7. Run two physical original FIFO modes (mixed Native→M100 and
   M100-first UID0) on actual x86 and x64 PE binaries. Require four clean
   process exits, two backend Present S_OK and changed true Backbuffer
   bytes in each mode. No source-only positive claim substitutes runtime.

## Strict interpretation

| Evidence | Permitted conclusion |
| --- | --- |
| Original C53 x86 generic Present heads with exact Host64 UIDs | Real physical original command delivery into a TEST handler |
| Both actual official261 Present calls return S_OK | Real D3D9 backend API returned success |
| Two distinct actual implicit Backbuffer readbacks | Presentable GPU Backbuffer content changed before both calls |
| HostOwner Device9 and alive HWND verified | A valid target exists for this 64x64 native test |
| Test-only Host decoder | **NOT** production game Host Present routing |
| Backend readbacks and S_OK | **NOT** actual Windows desktop/compositor frame change |
| CI two-frame test | **NOT** moving L4D2 main-menu picture or FPS proof |

S1 independent PR #116 tests actual Host-local two Present + Backbuffer
readback but does not carry those two original Client32 generic Present UIDs.
M PR #117 covers that cross-process gap, without counting either result as
two independently observed displayed frames.

## Remaining actual-game frozen-screen gate

One genuine user game session must correlate original Client Present
ENTER/RETURN, same device/epoch Host FIFO receive, actual original Host
Presenter ownership, original Host Present ENTER/RETURN, and target window
using S1 #111 exact same-path and same-count audit. A separate S4 witness
must then observe two changing **physically displayed frames**, not merely
GPU Backbuffer changes. Only after that is a unified horde+flashlight FPS
test warranted.

Keep default game Reset positive gate disabled, no Mode1/2 or source
replay, no M100 ABI or stable v1.3.8 modifications, and no claims that
the game freeze has been repaired.

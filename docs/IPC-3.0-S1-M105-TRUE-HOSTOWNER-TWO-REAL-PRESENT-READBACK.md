# S1 P0 — actual two DXVK261 Device9 Presents and distinct GPU Backbuffer in M original HostOwner

## Purpose and limits

[M PR #107](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/107)
proved authenticated original Client32→Host64 0xfffd HostOwner, real S3
VB native COM, same original FIFO physical STOP+loan, exact UID72 ACK,
official DXVK261 Reset, post-ACK source writer restart. M #114 extended the
same real source to a post-auth M100 public V2 state command. S1 #115 proved
that its target-inspector is positive on the *real* original HostOwner
Device9/SwapChain/Backbuffer/alive HWND under both native process modes,
but explicitly issued **no Present**.

This new S1 test-only child addresses just the next P0 gap: can this same
actual verified DXVK261 Device9 draw two **different GPU backbuffer values**
and can **each actual IDirect3DDevice9::Present return D3D_OK**, before
old-epoch S3 revocation and backend Reset? This is not the full original
game Client→Host `SwapChain::Present` transport path and does not prove
the desktop compositor displayed either frame, let alone changing game pixels.

## Exact staging and scope

After M's source-locked generated true C53 full HostOwner native fixture
and S1's merged genuine Owner target probe:

```powershell
py -3 scripts/prepare_m105_original_physical_full_hostowner_fixture.py
py -3 scripts/s1_m105_stage_actual_hostowner_native_present_target.py
py -3 scripts/s1_m105_stage_real_double_present_readback.py
```

The new stage refuses an absent/stale S1 predecessor manifest, stale
SHA256 of the genuine generated C53 test source, a non-authentic installed
HostOwner fixture, any gameplay-enabled flag and duplicate inclusion.
It changes **only** `work/ipc-full-native/m105_original_reply_reset_fenced_x86_x64_queue.h`
and that generated test SHA manifest; it creates a new, bounded JSON source
receipt. It changes **no** tracked original Client32, Host64, Present
callback, Owner, C53 Reset, S3 Ledger, M100 ABI, game module, user
`bridge.conf`, stable v1.3.8 or DXVK261 source.

On x64 **native fixture only**, while original `owner.installed()` and
the accepted key/device snapshot is valid, on the same thread that created
the native DXVK device: GetBackBuffer of the real implicit SwapChain,
verify 64×64 A8R8G8B8-compatible non-MSAA surface, create temporary
**system-memory test-only** readback surface, then twice:

1. Clear actual DXVK backbuffer to different known colors.
2. Use actual official261 `GetRenderTargetData` into system memory and
   read the 32-bit pixel (intentionally GPU synchronization, **never
   included in the game present diagnostics**).
3. Invoke actual `IDirect3DDevice9::Present`, require `D3D_OK`.

Require the two independently read 32-bit pixels differ; Release all
temporary COM surfaces BEFORE M's unchanged physical 0xfffc Reset. Both
real x86/x64 physical FIFO order modes and original UID, S3 ledger,
backend Reset and both process exit0 remain mandatory.

A positive per-Host64 native process:

```
S1_M105_REAL_HOSTOWNER_DXVK261_TWO_REAL_PRESENT_READBACK_PASS original_fffd=1 actual_device9=1 same_host_epoch=1 real_clear=2 cpu_backbuffer_readbacks=2 unique_pixels=2 real_device9_present_sok=2 second_present_returned=1 compositor_frames_proven=0 game_pixels=0 game_reset=0
```

**Not established by this test**: Client32 production swapchain Present
marshalling, correct live game swapchain/window selection, actual DWM
composition, two distinct *displayed* game frames, input/audio freeze root
cause, in-game Reset or high-pressure FPS. The readback observes only
**pre-Present backend backbuffer** differences in isolated native test;
`D3D_OK` is only a D3D9 return code. For real game validation the
separate S1 #111 exact-path/count Host Enter/Owner/Return join and S4
independent on-screen contents must be used, with the same session's
identity. No new user test needed now.

The workflow reruns 6 source-only fail-closed controls and Windows actual
original Native C53 Client32/Host64 both FIFO modes against the same pinned
official DXVK261 DLL and known Lavapipe runtime. It never claims a
performance result or releases a game binary.

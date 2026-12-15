# M105 P0 — old implicit Host COM ownership must veto lab-only Reset

This is an optional research-only extension layered *after* the merged
M #131 original Host/S1 implicit COM trace joint build. It does **not**
change stable LDB, M100 wire, the actual game project files, Client Writer,
Host S3 HostOwner, ResetEx method or the default-off original Reset gate.

## Discovered gap

The M #127 opt-in original Host `0xfffc` finalizer canary verifies genuine
original Producer STOP, UploadPool double-frontier, HostLoanFence and S3
registered resource retirement. But the LDB backend also owns COM references
returned by original implicit SwapChain, Backbuffer and AutoDepthStencil
links. Their ownership is in the genuine `SwapchainReferences` container,
separate from S3 VB/IB/Texture registry. S1 #128 proved that owner-0
Backbuffer/Depth refs **survive destroying their parent SwapChain**;
each needs actual later individual Unlink/Destroy and Release. S1 #130
observes that real source Release and map erasure, but M's #127 lab
positive branch did not require the observations.

Permitting the one-way HostOwner detach while any of these adopted COM
refs remain can make DXVK261 Reset fail later, when x86 Writer cannot safely
reopen; a successful S3 preflight alone is insufficient.

## Scoped veto

`scripts/m105_p0_stage_actual_old_implicit_com_reset_veto.py` takes a
SHA-proven, prepared **original C53 Host64** after S1 #130 trace and
M #127 canary. From the exact pinned original LDB patch it verifies
`server/swapchain_references.h` and adds only a read-only
`m105P0OwnedReferences()` getter to this **disposable** Host header.
The original AddRef/Release/Map behavior is unchanged.

The actual Host `0xfffc` LAB branch may now enter the old one-way
finalizer only when BOTH independent checks pass:

- S1 actual Host trace has seen a real original Link and has zero
  live old Chain/Backbuffer/AutoDepth entries, with an unpoisoned
  retired ledger and matching original Link/owned-Release counts.
- The actual, globally adopted original Host `gSwapchainReferences`
  container has **zero live entries**. A single unrelated retained
  adopted COM ref must block, even when S1's tracked old set is zero.

If S1 instrumentation is not compiled, lab positive Reset stays false.
The original non-lab branch remains `S_FALSE`, untouched. No new
COM getter, AddRef/Release, IPC call, Pool scan or game package.

## Evidence and limits

Linux source tests target the exact joint staging and fail-closed cases.
A Windows x64 native test compiles **the actual LDB
SwapchainReferences class** extracted from the pinned patch alongside
S1's actual Host reader trace and the identical new C++ admission gate.
It verifies owner-0 Backbuffer/Depth survive chain Release, and an
untracked adopted COM ref still vetoes Reset. The independent Windows
source-build job prepares and compiles the **actual entire original
Host64 program source** under lab-only M canary and S1 tracing flags,
with the new implicit COM gate present. This build does not launch the
program or make a game ZIP.

Even `map_empty && S1_tracked_retired` is only a necessary condition:
external D3D9 COM owners not in LDB's adopted map may still exist.
The Host finalizer/Backend Reset/Client 72B ACK must still independently
succeed before ever claiming a safe game Reset. A regular player's
screen actually changing and the frozen-menu bug remain unproven.

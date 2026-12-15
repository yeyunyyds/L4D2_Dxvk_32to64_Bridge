# S1 M105 — post-Reset child COM provenance (candidate only)

## Field blocker

The real original Mode0 test showed the post-backend 3 Link candidates
and a second original `0xfffd` at UID 30290 rejected with Result=5.
The existing #184 rejection-only root scope classifier may identify
additional live entries, but that field evidence has NOT yet been obtained.
Neither this contract nor a static patch audit proves the earlier frozen
display was caused by extra COM references.

## Why matching `owner == chainHandle` is not an epoch proof

The actual pinned LDB Host source has five adopted-reference sites.
`IDirect3DSwapChain9_GetBackBuffer` adopts under the parent swapchain
handle; implicit chain / implicit backbuffer / auto depth and additional
swapchains instead use `owner=0`. The global map is not per-device.
The reference count can therefore exceed 3 with valid current-child
references, but it can also include an old child, foreign chain or
completely unrelated extra root. Simply replacing `count==3` with
`count>=3` would incorrectly authorize some stale states.

## Candidate-only conservative lineage

`s1_m105_postreset_child_provenance.h` is a bounded, allocation-free
metadata **prototype**. It can be armed only by M's verified old
`0xfffc` host drain after global adopted-map count reached ZERO and the
old Host detach + 72B response were established. A new original backend
S_OK authorizes capturing future GetBackBuffer events *on the original
Host FIFO owner*, after actual adoption and surface-map assignment,
using `currentUID`, never frame-local `get_counter`.

At the actual next Offer it requires the three distinct original root
witnesses to still match their maps and exact owner==0 IUnknown refs.
Every additional adopted entry must have a distinct witnessed post-drain
GetBackBuffer handle, same currently attested chain-parent handle, strictly
bounded original UID in (drain UID, offer UID), and identical current
surface mapping with correctly converted IUnknown owner pointer. Missing
or extra entries, out-of-epoch source, release/re-adoption ambiguity,
foreign/unscoped entries, and capacity overflow do not become a
candidate. The prototype requires all tracked additional references
still live and rejects the entire candidate after a tracked release.

**Important:** `CandidateOnly` is *not* a successful Host preflight,
S1 ledger promotion, a new S3 permission, or a valid 80B ACK. M's
`s1_m105_current_implicit::verify` still strictly requires exactly
three references. This module does not modify that verifier.

## Integration prerequisites, not yet implemented

M would need to stage new source-locked observations on the true
completed original old drain, true backend S_OK, true original
`IDirect3DSwapChain9_GetBackBuffer` adopt+map assignment and every
child Release/chain `releaseChildren` callback. Capture the exact
interface address represented in the *actual* typed source map; do not
assume that a D3D interface base address and IUnknown base address
are identical. The source hooks must be real and one-owner, with
bounded diagnostics only on the rejected next Offer. No ABI, COM
AddRef/Release, new IPC, or per-Draw hooks are allowed.

Before any positive acceptance policy, M/S3 must also independently
prove that all extra-child observations share the current host device
and cannot cross a chain-handle generation/ABA boundary (not established
by a parent number). This project deliberately does NOT install or
license a positive gate.

The Linux/Windows native tests use stand-in map objects, not actual
C53 client/host or in-game DXVK261; the source audit locks the original
GetBackBuffer adoption and child-release locations. No additional
user trial should be requested until M has a unified CI-approved
instrumentation package, and Mode1/Mode2 remains blocked while visual
continuity is frozen.

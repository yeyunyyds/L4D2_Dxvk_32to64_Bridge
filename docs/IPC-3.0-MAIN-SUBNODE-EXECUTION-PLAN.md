# IPC 3.0 — parallel main/subnode execution plan (2026-12-11)

**This document coordinates independent experimental work; it does not
authorize changing production `main`, republishing binaries or making an FPS
claim.** Working integration branch: `experimental/ipc-3.0-pscs`.

## Strategic correction

The 32-bit Client → 64-bit Host → customized DXVK architecture is the real
target. C63-C68 have now proven genuine VB/IB updates across two processes
and exact post-Reset pixel parity; C66/C68 merge 152 original logical
VB/IB Unlocks into 16 physical DXVK updates, 736 to 528 bytes in the synthetic
fixture. C68's real full-frame, Reset and CPU-ownership proofs succeeded in
Actions #48889245842. There is **no evidence that this removes the
high-pressure game frame deficit**. C69 reported anomalous complete Host-flush
durations many orders above narrow submit durations; C70's synthetic
measurement investigation cannot hold the critical path hostage.

**Main-node mission:** complete the **joined** real x86 Client → x64 Host →
DXVK direct resource-bound Draw **plus** dynamic VB/IB v5 upload path in
one session, preserving UID/Reset/order and proving actual bypass on both
sides of Reset. C54 already proved the standalone interprocess v3
resource-Draw route; C64/C66/C68 proved the separate v5 upload route.
Do not redo those standalone gates or confuse them with joined coverage.
The current M71 test is documented in
[IPC-3.0-M71-COMBINED-DRAW-UPLOAD.md](IPC-3.0-M71-COMBINED-DRAW-UPLOAD.md).

## Ready-to-run tracker and branches

| Chat node | GitHub task | Working branch |
|---|---|---|
| Main M71 | [Issue #20](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/20) | `experimental/ipc-3.0-pscs` |
| S1 renderer | [Issue #21](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/21) | `research/ipc3-s1-render-coverage` |
| S2 transport | [Issue #22](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/22) | `research/ipc3-s2-transport-fastpath` |
| S3 DXVK staging | [Issue #23](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/23) | `research/ipc3-s3-dxvk-staging` |
| S4 performance fixture | [Issue #24](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/24) | `research/ipc3-s4-evidence-harness` |

**To start a side node:** open an independent chat and ask it to work on the
specified issue, on that exact branch, with real commits and scoped CI. These
branches/issues are coordination scaffolding; **no work is running in
parallel automatically**. Main merges validated deliveries and keeps the
critical-path integration branch stable.

## Ownership and gates

| Node | Owns / may change (on own branch) | Independent first gate | Integration gate |
|---|---|---|---|
| M (this main conversation) | Actual paired Client/Host/DXVK vertical slice, versioned direct receiver, final CI, branch integration and gameplay test | same-process Draw and one genuine cross-process Draw in identical scene; all required UID/HRESULT/Reset receipts | full Client/Host/DXVK state+resource+Draw pixel parity vs ordinary path, default off, no replay on partial failure |
| S1 Render coverage | **new** test cases and experimental DXVK-only source for non-null VS/PS, shader constants, texture bind, StateBlock (independently, no need to await M's Host plumbing) | pinned real modified DXVK, resource lifetime, expected pixels and malformed-input zero-execution | M individually selects approved cases; don't redefine C51 ABI or modify its shared header without an explicit reviewed integration request |
| S2 Transport ingress | **new** PSCS producer / packet / owned-memory model and independent x86/Host test fixtures; study batching without using raw pointers across processes | randomized record ordering and UID/reply/credits, Reset/Draw barriers, bounded leases, malformed input | single explicit opt-in fast path; demonstrably fewer Client→Host copies/parses than baseline, identical original wire/legacy fallback until integration |
| S3 DXVK execution | **new** isolated x64 DXVK staging/lock/submit cost probes and optional narrow allocation-reduction prototype; no Client/Host changes | real Vulkan driver fixture (software GPU first), distinguish lock, CPU copy, staging, queue, synchronization, GPU latency; pixels and resource lifetimes | lower end-to-end full Host+DXVK time, not only fewer Unlock operations; no private game source |
| S4 Performance/evidence | Independent test harness and regression stress fixture, C70 bias quantification, optional high-pressure proxy; **no runtime hooks** | repeated forward/reverse/forward mode ordering, per-mode comparable batch count, upload+Draw+Reset lifetime, explicit inconclusive outcomes | one unified evidence schema consumed by M, no claimed game FPS from synthetic traces |

## Main path — do not serially block on a subnode

**M71: joined direct Draw and dynamic VB/IB upload.** Extend the existing
C66/C68 real Bridge eight-cycle Reset/pixel harness by enabling C51 v3 resource
Draw and C63 v5 upload **simultaneously** in its fifth Host mode. Require
real x64 Host per-batch direct Draw consumption receipts before/after Reset,
plus actual v5 multi-Unlock receipts in that same process. Compare full
indexed/nonindexed frame hashes to the four ordinary/upload comparison modes.
The opt-in runner and CI changes are committed; until that fifth-mode
Windows CI actually passes, the **combined** milestone is unproven.
Standalone C54 v3 interprocess Draw proof was already green.

**M72: compatibility and branch assembly.** Close only the *minimum*
per-record UID/reply/ordering/resource-ownership and error semantics needed
for the M71 fixture. Reserve additional non-null shader/texture/StateBlock
coverage for S1; reserve IPC transport and DXVK staging design for S2/S3.
Do not wait for C70's anomalous QPC duration to be explained before
proving M71.

**M73: performance decision, not a graphics-quality claim.** In one synthetic
cross-process run, record Client serialization+publication, Host decode+lookup,
Host D3D9 replay or direct submission, internal DXVK preparation and actual
Vulkan submission in separate nonoverlapping or clearly nested scopes.
Keep direct and ordinary paths with matching exact input. Only then decide
whether IPC ingress or Host-to-DXVK replay is the main next architectural
change; avoid claiming GPU double-rendering without evidence.

**M74: first combined actual game test** only after functional CI gates.
One user run with consecutive empty / infected-light-off / infected-light-on
sections and existing unified logs; no extra switches or repeated separate
manual test packages. Real relative FPS/frametime/1% lows are *not*
derived from standalone synthetic CI.

## Rules of parallel work

1. Every subnode uses a **separate research branch and conversation**;
   the existing experimental integration branch belongs to M. Creating
   branches does not start background agents automatically.
2. Each subnode may read the integration branch, but commits only to its own
   branch, preferring additive `experiments/`, `tests/`, or isolated
   `scripts/` files. No edits to shared `server/main.cpp` overlays,
   common ABI header, `patches/l4d2-bridge.patch`, or release configuration
   without sending a proposed patch first. M alone merges shared seams.
3. First produce a passing independent CI proof and a short machine-readable
   receipt: base SHA, patch SHA, touched files, exact feature toggle,
   correctness gates, measured original/new counts and bytes, failure cases,
   and reproducible runner instructions.
4. Subnode deliverables have **three acceptable outcomes**:
   proof succeeds, approach is disproven, or concrete remaining blocker.
   No repeated cosmetic checks, unquantified optimization claims or attempts
   to hide failure by relaxing acceptance thresholds.
5. M integrates in ascending risk: new tests and observations → restricted
   optional DXVK prototype → Host handshake → Client runtime hook.
   No simultaneous branch edits to the same shared production seam.
   Every runtime experiment remains default-off and fatal on partial submit:
   never scalar-replay already executed operations.
6. Avoid any leaked/proprietary game source in repository code, comments,
   tests or CI artifacts; independently derived contracts and publicly
   available upstream DXVK/Bridge interfaces only.

## Lightweight CI policy

A push to M should execute exactly **one** full four-mode real matched
client/host DXVK pixel/Reset suite, plus targeted fast source/CPU checks.
The long C70 three-round forward/reverse/forward bias study is optional,
dispatched separately; it must not add 3× DXVK CI time to every mainline
commit. S1-S4 run their own source-scope CI workflows, not the entire
integrated game/Host toolchain on each local change.

## Subnode handoff prompt template

> Continue the LDB aggressive branch only on YOUR assigned `research/ipc3-s*`
> branch. Work past the current M71 direct Draw integration blocker:
> independently break through the assigned S1/S2/S3/S4 downstream bottleneck.
> Do not wait for the main conversation or modify `main` or
> `experimental/ipc-3.0-pscs`. Deliver concrete commits, scoped CI,
> an exact proof or falsification, and a short handoff with SHA, test
> results and merge conflicts. Runtime changes default off. Do not
> incorporate proprietary game source. Do not call synthetic FPS game FPS.

## Progress accounting

M status: `C54 STANDALONE DIRECT DRAW PROVEN; M71 JOINED V3+V5 CI RUNNING`
(as of the first M71 integration commits). **Do not declare M71 green until
the joint Host receipts and full pixels pass.** S1 and S3 have independent
research commits; S3's isolated C71 staging CPU CI passed, but neither
subnode has been merged or accepted as a full real Host performance result.
S2 and S4 remain at their created branch baseline at this review.
This accounting distinguishes source changes, scoped CI and actual
integration, without assuming any automatic background work.

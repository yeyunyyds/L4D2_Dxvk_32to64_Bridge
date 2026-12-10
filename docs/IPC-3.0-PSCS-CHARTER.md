# LDB IPC 3.0 — Parallel Shared Command Stream (PSCS)

Status: **Experimental architecture charter; implementation not yet started.**
Baseline: LDB v1.3.7, main at `70bb218ddc62d4ec70d26ee6470884627195e7a5`.
Branch: `experimental/ipc-3.0-pscs`. Decision date: 2026-12-09.

## Mission

Remove IPC as a material high-load rendering bottleneck, especially with multiple high-detail models in view and flashlight/extra rendering passes. Pursue structural, order-of-magnitude improvements in transport, not merely incremental state deduplication. This is an intentionally aggressive research branch: unsuccessful hypotheses may be discarded and architecture replaced. A failed experiment is acceptable; declaring the IPC problem solved without evidence is not. If the limiting cost is outside IPC, report that boundary rather than attributing it to IPC or promising FPS gains.

## Non-negotiable architecture constraints

- Keep the D3D9 API process boundary. The x86 game retains a lightweight proxy; x64 Host retains the complete D3D9 backend, DXVK frontend, CS, shader compilation, GPU resource management and Vulkan driver. No Remote DXVK frontend migration into the game.
- Preserve existing AV (available user-mode virtual address space) benefits and computation isolation. Measure minimum available VA, largest free region, peak reserved/committed/mapped VA and fragmentation, not RAM alone. No material regression versus matched v1.3.7 scenarios; aim to reduce bridge VA footprint. The existing 96 MiB Client channel is a starting reference, not permission to add another permanent mapping of that size.
- No required DXVK source fork, version-specific private ABI, new game hooks, reduced visual quality, or frame generation used to conceal transport cost. Keep supported stock DXVK replacement behavior; verify rather than assume compatibility across versions.
- Preserve resource identity, COM lifetime, D3D9 API results, data visibility, device/reset/transition behavior and existing recovery contracts. Keep v1.3.7 main/release intact; experimental protocol revisions must be explicitly negotiated or rejected, never silently mixed.
- Bound queues, memory, worker counts and in-flight work. No unbounded prefetch, queue growth or indefinite waits as a performance strategy.

## Selected architecture

1. **Command plane:** contiguous, compact, fixed-width logical command records in reusable shared blocks; publish and acknowledge blocks rather than treating each call as an independent transport transaction. Direct construction in shared storage where safe; flush at capacity, latency and semantic boundaries. Start with a proven single-producer fast path; keep a correctly ordered generic path for multiple callers and uncommon operations. Do not assume all game API calls are single-threaded. Use one authoritative ordering model per device/session.
2. **Data plane:** bounded reusable upload storage, separately scheduled from small commands; use descriptors and stable resource identity/version references, not process-local pointers. Prefer existing backing or fewer copies where lifetime permits. x64 owns long-lived backend resources. x86 mapping windows and active locks must have an explicit total VA budget; do not discard existing shadow data without proving lock/readback semantics. Reuse only after the relevant consumer has finished using the bytes; distinguish CPU consumption from backend/GPU completion.
3. **Control plane:** independent transport capacity for replies, lifecycle and fault/control messages. Query, readback, reset and other semantic fences preserve required ordering with the command/data planes; transport separation does not grant execution priority or permission to bypass dependencies.
4. **Host execution:** one authoritative ordered D3D9 submission path initially. Parallelize independent preparation (e.g. bulk data handling) only after profiling, using bounded workers. Avoid additional queues, copies and thread handoffs if they cost more than they save. No concurrent stateful D3D9 draws as the initial design; reuse DXVK's internal parallelism.
5. **Fast/slow paths:** migrate common state/draw/constant operations to stream records; preserve a general path for complex APIs. Both share ordering and resource lifetime rules. Existing optimization and retention behavior remains the baseline, not counted as a new gain.

## Experimental sequence and gates

| Phase | Deliverable | Gate |
| --- | --- | --- |
| P0 | Freeze baseline, review current C8 transport and diagnostics, reproducible benchmarks | Measure transport vs backend vs GPU; identify VA and CPU baselines |
| P1 | Standalone native x86 to x64 shared-command-stream prototype | Verify exact payload/ordering/ownership and bounded capacity |
| P2 | Matched throughput and latency comparisons, fast-path alternatives | Demonstrate structural improvement; redesign or reject if gains are marginal |
| P3 | Bounded independent upload/data plane | Validate byte fidelity, lifetime, backpressure and VA budget before integration |
| P4 | Host preparation pipeline, compare 0/1/N extra workers | Retain only measured wins; keep ordered D3D9 execution |
| P5 | Migrate representative real D3D9 high-frequency paths | Real backend and compatibility tests; no production default changes |
| P6 | High-load gameplay with models/flashlight, native DXVK reference where feasible | Demonstrate material reduction in IPC-attributable stalls and no AV regression |
| P7 | Lifecycle, map changes, reset, failure handling, longer sessions, supported backend compatibility | Review before any merge/release; not automatic |

## Benchmark and acceptance policy

- Aspirational target: at least 10x logical-command transport throughput, and at least 90% reduction of the comparable transport CPU cost where attainable. Report producer CPU, consumer CPU, sustained end-to-end consumption, bytes/s, completion latency, queue-full time, p50/p95/p99 separately. A 10x microbenchmark result is not a 10x FPS claim.
- Compare identical logical commands and bytes, equivalent semantic checks, successful consumer completion and matched bounded capacity. Include tiny state packets, mixed draws/constants, large VB/IB payloads, ring wrap, sustained load, slow consumer, bursts, synchronization-heavy cases and idle. Warmup, repeated alternating trials and raw logs; do not count fewer publication events as fewer logical commands. Do not compare a no-op consumer to a real backend as an end-to-end speedup.
- Gameplay matrix: same map, models, camera, graphics, backend version, driver and FPS settings; 1/4/8/16/32 visible models where feasible, flashlight off/on, stable warmup, repeated runs. Collect frametime distribution, draw and command counts, upload volume, Client/Host waits and CPU time, GPU time, AV low-water mark and largest free region. Diagnostic overhead must be separately measured.
- Primary final outcome: IPC no longer materially limits high-load gameplay within the supported workload envelope, substantiated by matched measurements and attribution. Establish a numerical stall budget after P0; do not silently lower the target. If real-world IPC is already a minor cost, report the actual bottleneck; do not expand into engine rendering changes under this charter.
- Correctness first: ordering, resource lifetime, reset, synchronization, cross-process failure/cancellation and exact data equivalence. No removal of required validation solely to win benchmark results.
- If the 10x target cannot be achieved, record why; try alternative transport designs only if evidence justifies them. A smaller measured gain can be valuable but does not by itself establish the mission is complete. No merge merely because CI passes.

## Initial scope

Only this architecture decision is committed at branch creation. No runtime code, packaging, release version, default configuration or DXVK binaries have been changed. Begin with P0/P1. Maintain separate evidence and decision records in the experimental branch.

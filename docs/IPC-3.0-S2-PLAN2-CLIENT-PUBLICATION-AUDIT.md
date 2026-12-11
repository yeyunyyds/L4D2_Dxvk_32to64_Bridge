# IPC 3.0 · S2 plan 2.0 — read-only x86 Client publication audit

**Plan source:** [execution plan 2.0](IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md)
on `experimental/ipc-3.0-pscs`, source-document blob SHA
`fa736a3f0573ddff3859efc27d78abd5c29d1c2e`.
**S2 branch:** `research/ipc3-s2-transport-fastpath`.
**Integrated baseline at branch synchronization:** `b48a788bd9c7b1b8b91320d1fbc7a3753de1b1c1`.
**Scope:** independent C++17 observation core and CPU-only CI; M owns the
shared x86 Client production entry, ABI, shipping package and route selection.
No Client integration, gameplay results or release flag are implied by this
standalone deliverable.

## Mandatory separation: measurements, estimates, and proof

The existing [C49](IPC-3.0-CANDIDATE49-CLIENT-SHADER-AUDIT.md)
observes residual *published* shader setter overlaps after existing Client
dedup; its strict and optimistic counters are **structural upper bounds**,
not suppressible command counts. This new observer composes the original C49
model with separate original API/Client-skip/publication counters,
read-only texture binding identity windows, UID and barrier tracking, and
actual timing and payload instrumentation.

| Report field | Only valid hook and meaning |
| --- | --- |
| `originalApiCalls` | One per entered supported D3D9 setter **before** any existing Client dedup. Thread-safe atomic increment; tag raw call-type separately in the runtime event envelope. Invalid API calls must be accounted for as entered calls, not silently dropped. |
| `existingClientSkipped` | Increment only on an actual early return through the existing dedup branch. Never infer from register value comparisons. |
| `actualPublished` | Once for each successfully committed original generic/native message, with **actual UID** in the original writer mutex. All commands must be seen; unknown opcodes conservatively fence both candidate windows. |
| `failedAttempts` | Publication failure; observer may not count this as published and must drop pending overlap windows. Preserve existing native/generic protocol failure semantics. |
| `publishedPayloadBytes` | Observed logical bytes. This does not include IPC framing, data-ring lease overhead or packet copies; never label it actual IPC traffic. |
| `publishedWireBytes` | Only measured if a real per-record wire length is available. `wireRecordsUnknown` counts missing measurements; zero samples is **not** a zero-byte transfer. |
| `physicalPublishedBlocks/Bytes` | Call `physicalPublish(actualBytes)` at the existing PSCS shared-block publish/commit boundary with the actual serialized byte extent, including real framing. Do not multiply by a hypothesized 16-byte header or count leases as transferred bytes. |
| `costs` | Record independent monotonic nanosecond samples for Client submit CPU, writer mutex wait, credit wait, reply wait and queue age. Unsampled fields retain `samples=0` and are reported externally as `null`. **Nested CPU and wall-clock intervals are not additive.** |
| `forced[reason]` | Attribute forced publication to the actual Draw, synchronous query, Reset, Present, buffer capacity, unknown or explicit reason. Never infer a flush from the appearance of Draw alone. |

Use the same session/process/device/frame/Reset epoch identifiers as M/S4
when exporting diagnostics. Emit per-frame deltas from two sequential
`snapshot()` calls under the original publication lock, not by assuming
`Present` is actual screen presentation or by logging every Draw.

## Candidate classifier — intentionally NOT a deletion engine

- Shader: F/I/B float/int/bool register intervals for both VS and PS.
  Reuses C49's exact device, opcode/type, register, UID and Draw barriers.
  Partial overlap does not become a whole-call candidate.
- Texture: holds at most 32 distinct **valid** (device, slot) entries
  per strictly observed window. Two binds to a stage before an intervening
  fence count the older bind as a **structural** candidate. The newer
  resource identity includes Client resource ID and lifetime epoch.
  Same ID+same epoch is reported separately from a replacement; null
  bindings (ID=0) are legitimate and must not be rejected. Vertex samplers
  may use D3D9 stages 256..259; never truncate stages to 0..15.
- Draw, shader operations, StateBlock, local getters/readback,
  unknown generic/native commands, Reset, failed transport and UID gaps
  fence texture estimates. Shader uses C49 strict/optimistic windows.
  A full 32-bit UID wrap is legal. A gap is not.
- StateBlock recording/capture, immediate getters, HRESULT, thread
  interleaving and Direct3D9 resource lifetime may make even a completely
  overwritten setter observable. `verifiedSafeToSuppress` is fixed at
  **zero** in the whole diagnostic. **No command is removed.**
- The helper does not allocate IPC buffers, change command ABI, create
  shared-memory pointers, touch the Host or alter fallback behavior.
  Actual ownership is still that of the production Client.

## Minimal integration contract for M (future, separate feature)

Use compile flag `LDB_PSCS_S2_READ_ONLY_AUDIT=1` in the **x86 Client
only** and default it OFF. A minimal M-owned hook plan is:

1. At entry to the six ShaderConstant F/I/B setters and SetTexture,
   call `originalApi()` even when the existing Client dedup subsequently
   returns. Do not bypass existing validation, state copying, resource refs
   or HRESULT.
2. At a confirmed pre-existing dedup return, call `existingSkip()`.
   Do not approximate skipped commands from C49's overwritten-register
   candidates.
3. Under the **existing writer mutex**, tag the original complete
   publication by UID, original D3D9 API kind, device ID, shader interval
   or texture stage and valid resource **generation**, and original
   payload size. After a complete successful submit, call `published()`;
   on failure call `attemptFailed()`. For every other command, supply a
   neutral or barrier record. If uncertain, use `Op::Unknown`.
4. Publish physical block bytes and force causes only from the original
   PSCS publication boundary. Queue age requires paired send/consume
   timestamps or an observed reply; absent values remain unmeasured.
   Collect timing only with lightweight counters, no per-Draw strings.
5. For multi-threaded devices, source-call counters are atomic, and all
   UID/overlap/bookkeeping events MUST execute under the existing
   Bridge writer lock. Do not add a second lock or assume raw API
   arrival order equals serialization order.
6. Keep an independently distinguishable build identity and opt-in
   default-off switch, then compare original and audit-enabled runs
   for unchanged UID/HRESULT, actual full-frame pixels, reset and
   source queue behavior. S4 determines observer overhead before
   using this mode to extrapolate high-pressure timings.

**Integration acceptance:** same UID and payload/order, same return
behavior including failing and unknown commands, no new Client lock
or memory-lease lifetime, no VA peak regression, no Release default
change. A local proof does not authorize modifying shared M entry.

## Independent verification and stop rule

`.github/workflows/ipc3-s2-client-audit.yml` compiles the same
`test_s2_client_publication_audit.cpp` C++17 implementation under
Linux GCC and native Windows MSVC. The fixture covers partial/full
shader interval supersession, texture resource/epoch, null binds,
vertex sampler 256, StateBlock and getter barriers, unknown commands,
UID modulo wrap/gaps, failed publication, explicit measured vs
unknown wire bytes, real physical-block accounting, timing samples,
force reasons and 8,192 seeded ordered records with an independent
texture-window oracle.

Do not claim real game opportunity from this offline fixture.
After M provides one reproducible opt-in Client trace in the
high-pressure flashlight/crowd scene, separate raw setter volume,
already-elided setters and residual publications. If proven-safe
whole-command savings are negligible or local-read/StateBlock
semantics cannot be preserved, **stop suppression work**; a zero
result is acceptable. If useful, S2 may propose a separately gated,
bounded, UID/reply-preserving compact-submit contract for M.

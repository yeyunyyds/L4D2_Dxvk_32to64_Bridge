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


## FR1 — bounded capture so the measurement does not become the bottleneck

The earlier standalone `s2_client_publication_audit.h` contains C49
`std::unordered_map` and `std::vector` bookkeeping. That is appropriate
for a **consumer-side interpretation**, not for directly executing per-Setter
on the hot x86 game thread, because it may allocate and traverse growing
maps every Draw/StateBlock interval.

`s2_client_capture_ring.h` now provides a separate, fixed-capacity
single-publisher/single-consumer flight recorder with **no allocation,
dynamic payload copy, sleep, spin, mutex, IPC side effects or throw from
the producer**. Default `CaptureRing<2048>` is a fixed footprint,
bounded at compile time to under 1 MiB of x86 VA. Instantiate once
with static/owned lifetime rather than on a game thread stack.

- Publisher **must** already own the *original* Bridge serialization
  mutex. Only it calls `context(sessionTag,frame,resetEpoch)`,
  `record()`, `publishedBlock()`, `sample()`, `force()`, `failed()`
  or `barrier()`. Do not introduce a second publishing lock.
- `CaptureEvent` stores immutable value copies and an ordinal; it never
  stores a pointer to a Client payload, COM object or x86 buffer. The
  `Record` may include an actual observed HRESULT when available;
  otherwise `hresultMeasured=false`. Absence of an expected reply
  cannot be labeled as success.
- The independent consumer invokes `drain()` or `drainWith()` to run
  expensive C49 / texture identity observation. This must **not**
  synchronously drain under the game's submission lock or synchronously
  log per Draw.
- If the ring fills, **only telemetry** is dropped; original Client
  submission and UID/HRESULT are never blocked, retried, delayed or
  suppressed. A skipped ordinal and a drop counter fence candidate
  windows, including the case in which the last lost event was Draw
  or Reset.
- Crucially, publisher-owned `exactSnapshot()` tracks successful
  publications per opcode, logical and *actually observed* wire bytes,
  actual physical PSCS block bytes, genuine observed HRESULT counts,
  forced flushes and wait-time samples **before** lossy enqueue. These
  aggregate counters remain accurate even when event details were lost.
  Read them only under the original publishing mutex or after the
  publisher has fully stopped.
- `concurrentStats()` reports ring accepted/dropped/high-water/backlog
  without accessing writer-only state. Its multi-atomic snapshot may
  be approximate during concurrent operation; totals are exact only
  after the publisher is quiescent and the consumer has drained. A
  nonzero drop rate invalidates event-level Shader/texture opportunity
  estimates and frame comparisons, **not** the independent exact
  publisher-owned command/byte totals.
- All per-frame/session tags are caller-provided. Neither a Draw nor a
  Present is automatically treated as a displayed frame. M/S4 must
  pass the authoritative session, frame number and Reset epoch.
- Because events cannot carry arbitrary C++ or COM pointers, this
  recorder does **not** create a cross-process shared-memory lease,
  x64 pointer channel or new PSCS protocol.

The separate `test_s2_client_capture_ring.cpp` requires original
UID and optional HRESULT equality after ring transport, 80,000 real
interleaved producer/consumer operations, forced overflow with dropped
Draw+Reset, overflow-independent exact counts, a global heap allocation
trap during the single-threaded publisher segment and the original
C49 consumer's interpretation. Workflow
`ipc3-s2-client-audit.yml` now also attempts a genuine 32-bit
MSVC Client-side compilation alongside Linux x64 GCC and Windows
native x64 MSVC.

**Remaining proof boundary:** these are test fixtures; a source-only
compile or local 80k-message simulation is **not** a live game trace.
Do not claim game FPS improvement, a successful low-overhead observer
integration or a verified suppressible command rate. M must own any
real Client hook; S4 must measure the observer's own CPU and drop rate
and reject a configuration that perturbs existing Direct/Scalar routing.

### FR1 two-stage opt-in for the first game capture

Prefer this division over turning on full C49 overlap observation for the
first high-pressure gameplay measurement:

1. **Exact-counts-only build:** `CaptureRing<2,false>`. The compiler
   eliminates all diagnostic event writes; only publisher-owned, bounded
   `ExactCounters` are updated at true source publication, real IPC block
   commit, observed reply or measured wait. `exactSnapshot()` requires
   the original writer mutex or a quiescent publisher. There is no new
   queue thread, per-command dynamic allocation or consumer C49 map. The
   `detailEnabled=false` flag means zero dropped events is **not** proof
   that any detailed events were collected.
2. **Targeted full-trace build:** `CaptureRing<2048,true>` in a
   fixed-lifetime object. An optional independent reader can replay ordered
   events through C49 and texture windows. Backlog, high-water and drops
   are checked; if detail loss is nonzero, the entire affected opportunity
   inference is **invalid** even though exact per-command/byte totals
   remain valid. The returned bool from `record()` is **telemetry
   acceptance only**; it must never control a real Client message.

Use independently identified full-frame and source-mode flags. Do not
infer actual frame number from Present nor physical IPC byte volume from
a logical record payload. The *first* M/S4 foreground scene should use
counts-only with identical command routing; enable complete detail only
after this overhead has been measured and found acceptable. It is
legitimate to stop at accurate raw/after-dedup/physical totals if detailed
tracking is too expensive.

### FR1 teardown and exception-safe observer

M must own recorder lifetime: after the original Client writer is quiescent,
call `close()`, let the optional analysis consumer drain the fixed
buffer, stop/join the analysis thread, **then** destroy the recorder.
Neither `close()` nor a rejected telemetry event may alter the original
D3D9 message delivery, reply or UID. A post-close detailed-event refusal
increments diagnostic loss and forces a candidate barrier on subsequent
drain; this is not a new game command failure.

Complex C49 consumer analysis can itself throw on memory allocation or
bad diagnostic payload. `drainWith()` catches all observer exceptions,
increments `consumerFailures` and fences the current candidate window
rather than letting a detached/observer thread terminate the game. A
nonzero consumer fault makes the corresponding detailed candidate
analysis invalid, while the original publisher-owned exact totals
remain independent. The consumer callback must perform no game render,
IPC reply or resource mutation.

**Evidence gates:** deterministic test intentionally throws on the second
accepted event, then checks consumer-fault counting, no throw back to
game-side code, explicit `close()` state, dropped post-close diagnostic
and final fail-closed barrier. Native x86 compile is separately required;
a green x64 test alone does not prove x86 interoperability.

## FR1 actual standalone CI result · 2026-12-11 Pacific

**PASS**: [Actions #48906780879](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906780879),
S2 tested source and workflow SHA
`6a45cea8a592e7c48bdf37bc298393c08b156190`.
The Linux GCC strict, Windows MSVC native x64 and **actual MSVC x86**
compiler/executable stages passed. CI log includes:

- `S2_FR1_100000_EXACT_ONLY_NO_EVENT_NO_HEAP_PASS`: 100,000
  source records, with mixed known/unknown wire-size markers and
  independent physical-block and CPU sample counters. No detailed
  telemetry event, queue loss or allocation was introduced.
- `S2_FR1_PRODUCER_ZERO_HEAP_UID_HRESULT_CONTEXT_PARITY_PASS`:
  source UID rollover, a separately measured HRESULT, frame/session/
  Reset tagging, exact recorded blocks and owner resource generation.
- `S2_FR1_BOUNDED_OVERFLOW_NO_BLOCK_AND_FAIL_CLOSED_PASS`,
  `S2_FR1_CONSUMER_EXCEPTION_SAFE_CLOSE_AND_JOIN_CONTRACT_PASS`:
  original messages are unaffected by a full diagnostic ring, a
  missing Draw/Reset, C49 exception or recorder shutdown.
- `S2_FR1_80000_SPSC_CORRECT_ORDER_ACCEPTED_..._DROPPED_..._PASS`:
  80,000 concurrent offered telemetry events, with exact accepted+lost
  accounting and order preservation for accepted values. This test
  intentionally saturates a small queue and **is not a game trace or
  an FPS benchmark**; drop percentages depend heavily on CI scheduling.

An earlier x86 Actions attempt failed solely from a PowerShell CI
regex quote, not from a C++ atomics/API failure; the corrected
x86 execution in the above run passed. No Client binary implementing
the opt-in hook has yet been assembled, so this does **not** establish
low overhead inside L4D2. M owns real Client installation; S4 owns
in-game observer perturbation checks. The S2 standalone component is
ready for that independent integration decision, not authorized
for a release or automatic merge.


## FR2 correction — raw/skip/physical denominator within exact-only mode

The initial FR1 `CaptureRing<2,false>` truthfully counted actual
PSCS publications by opcode, physical block bytes and waits, but the
older `PublicationAudit::originalApi()/existingSkip()` counters belonged
to the deferred heavy observer. Thus using only counts-only would not
separately measure raw source API and already-elided Client calls *by
op family*. This was a genuine observability gap under plan 2.0.

FR2 resolves it directly in the lightweight source recorder:

- `CaptureRing::originalApi(Op)` increments a relaxed, pre-dedup,
  **per-opcode atomic** counter from any original Client API thread.
- `CaptureRing::existingSkip(Op)` increments a separate relaxed
  per-opcode atomic only when the original Client truly returned
  without publishing. Estimated future supersessions must **never**
  increment this measure.
- `exactSnapshot()` includes these independent `originalByOp`,
  `existingSkippedByOp`, original/skip totals alongside existing
  `op[]` actual published counts, real wire and physical PSCS block
  bytes, forced flush and sampled waits. This does **not** change
  source UID, packet bytes, reply semantics or perform per-Draw logging.
- The aggregate should report **three** distinct denominators:
  raw source API calls, previously skipped Client calls, and
  successfully published original commands. A failed/invalid call
  can appear in raw calls without creating either a skip or a
  publication, so `raw - skipped == published` is **not** a universal
  invariant. Invalid API calls and failed publishing must remain
  separately visible.
- For multi-threaded source wrappers, relaxed per-opcode atomics make
  data-race-safe counts, but active-thread snapshots need not represent
  a single globally synchronized instant. For authoritative per-frame
  deltas M must use the original submission synchronization and a
  verified frame/Reset barrier. Never infer source calls solely from
  published UIDs.

The new CPU fixture simulates **110k raw Texture calls, 10k authentic
preexisting skips and 100k published Texture commands**, without
allocating a detailed event. A separate 120k operation test has four
independent original API threads concurrently updating different
Shader and Texture op families, including known early skips. Both
are verified with actual x86 compiler/runner gate before declaring
FR2 independently complete. This is still no game-captured redundancy
percentage.


### FR2 native x86/x64 regression result

**PASS**: [CI #48909152222](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48909152222),
source/compiler SHA `2fabc1fa61d7e3d20eab2d6548d7b496fd757593`.
Linux strict GCC, native Windows MSVC x64 and **actual x86** executables
all passed. The raw/dedup counters are independent and atomic by
opcode; 110,000 raw Texture API entries, 10,000 genuine earlier Client
skips and 100,000 successful PSCS publications were independently
verified with **zero detailed telemetry**. A separate four-thread
120,000-call F/Texture aggregate passed:
`S2_FR2_120000_MULTITHREAD_RAW_AND_DEDUP_ATOMIC_PASS`.
The original 80k bounded overflow, UID/reply, real physical bytes,
consumer-throw and source no-heap tests remain green.

A prior test-only CI attempt was corrected from one boolean list typo
and a missing MSVC capture of a local `constexpr` bound; neither
change weakened any assertion. The final independent code passed all
three CPU architectures. **There is still no in-game Client/Host
integration and no measured real source-call skip frequency or FPS.**

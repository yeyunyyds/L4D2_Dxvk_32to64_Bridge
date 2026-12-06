# LDB v1.4.0 core optimization — stage 1

Base: 399fa3d04d67b1534bd782cf5f7a2347127d7deb (v1.3.5). Experimental branch, no release or main merge.

- Gate LG creation-site capture and Parent creation with the same existing descriptor eligibility predicate. Ineligible resources cannot acquire a learned eviction decision; existing generic residency still owns them. No change to eligible fingerprint inputs, DB schema, recovery or wire protocol. Ineligible parent diagnostics may no longer be emitted.
- Replace bounded Host Query GetData heap scratch with aligned local scratch; preserve null data for zero-size polling, validation, HRESULT, S_FALSE and copied response. Existing extracted production query test checks all SDK result layouts and pending/error handling, with added alignment assertion.
- Enable existing Windows CI on this branch; production preparation, native correctness, PageBlock and normal build gates remain in place. Keep VERSION unchanged for this initial experiment; no publication requested.
- Deferred: module identity caching (module lifetime), per-mip recovery (KEEP missing-state contract), dynamic upload changes (measure first), query result caching (ordering semantics). No new hooks, threads, or leaked source code incorporated.

Acceptance: build matching x86 Client and both Hosts, pass native tests, compare against frozen v1.3.5 for map loading and gameplay; no claim of FPS gain before actual measurements.

## Stage 2 — production hot-path refinement

Source already suppresses many unchanged shader constants; do not add a second state cache. Use the existing known-packet constructor for all six shader constant setters, retaining field order, payload and reply contract; report failed publication. LG session fallback is monotonic, so skip new identity captures and Parent allocations after fallback (existing Parents remain responsible for recovery). Query Issue/GetData attribution uses existing default-off API wait diagnostics, including actual Host backend time; no new worker or protocol. No claim of game FPS benefit until paired field measurements. Dynamic direct upload and lazy mip restoration remain gated on semantic tests. Known 1x1 DXT1 and outdated Steam renderer hash are not this stage's scope.

## Stage 3A — packed texture hash

Replace per-row SHA-256 calls and heap Hasher allocation in eligible full surface uploads with one hashBytes call over the already packed logical IPC bytes, before blob publication. A packed-size mismatch leaves the hash failed, triggering existing conservative KEEP. Preserve row copy, color diagnostic behavior, shared-heap behavior and digest domain; no retained copy, provider caching or new configuration. Native retention tests compare incremental vs packed digest across compressed/uncompressed formats, padding and sizes, plus existing DB/recovery cases. Stage 2 field report: 369-second normal session, no new observed anomalies; diagnostics off, no performance conclusion.

## Stage 3B — provider and contiguous row fast paths

Prefer the SDK CNG SHA-256 algorithm pseudo-handle when available, falling back to the previous explicit provider on failure; every hash still owns an independent hash object. Share Hasher between streaming and one-shot paths. For full, positive-pitch tightly packed ordinary surface uploads with color diagnostics off, use one memcpy; retain the original row path for padded, partial or diagnostic transfers. ATI special upload branch remains untouched. Readback packRows shares the same tight-copy helper. Tests compare the old explicit-provider SHA-256 with both current digest paths and verify tight/padded/invalid row cases. No change to protocol, default configuration, persistent identity or recovery policy. Stage 3A CI passed, but latest crash session used Stage 2 and is not Stage 3 field validation.

## Parallel development CI

Experimental branch pushes use core-optimization.yml: preflight, five independent Windows jobs (candidate build, correctness, IPC, resources, compatibility), and an explicit all-jobs gate. All 32 original build/test steps remain present, and frozen fixtures/plugin/backend dependencies are preserved. Candidate artifacts are labelled candidate and can be inspected while tests run; they are not approved until full-gate succeeds. The normal release/main workflow and manual full build remain available and unchanged apart from removing the experimental push trigger. Before each push run python scripts/check_core_ci.py and review production/test extraction and warning-as-error boundaries. Fix Stage 3B native readback test std::fill value to uint8_t{0} (MSVC C4244 under /WX). Parallel runner availability and elapsed savings still require CI measurement.

## Stage 4A — buffer lock metadata and frame-query submission

The Source mesh path advances offsets by actual written vertex/index counts, so direct Lease uploads cannot safely infer complete overwrite from requested Lock size. Keep FULL_SHADOW, existing default optimizedDynamicLock=false and all Host ordering. Use an inline first Lock record for VB/IB with a lazily allocated FIFO for multiple outstanding locks; destroy overflow queue when drained. This removes eager std::deque allocations from ordinary buffer creation and repeated single-Lock metadata operations, without changing data pointers or content. Query Issue/GetData now use fixed-field known-packet serialization with explicit publication failure, preserving flags, reply shape, GPU sync and S_FALSE semantics. Tests extend FIFO/drain/reuse, overlapping pointers, fixed Query fields and failed submission. No new hook, worker, option or protocol. Stage 3 A/B full parallel CI passed; real-game validation still pending (development assumption only).

## Stage 2 + Stage 4A isolation candidate (Stage 3 withdrawn)

Field reports: Stage 2 returned to normal on repeated user checks; Stage 3A and Stage 3A+B are suspected regressions during map loading, including system-wide application freezes and a DWM crash (0xC00001AD). No definitive cause or allocation mechanism established. Restore the exact Stage 2 production patch sections for d3d9_surface.cpp, readback_hash.h and readback_layout.h, and the exact Stage 2 readback test files. Keep Stage 4A's d3d9_query.cpp and lockable_buffer.h sections and tests unchanged. The resulting production patch differs from Stage 2 in exactly those two Stage 4A sections. Keep the parallel workflow and all 32 original checks. Stage 3 entries above describe historical experiments, not active production behavior. Stage 4A previously passed CI on the cumulative branch, but has not been field-validated in this isolated combination. Stage 4B remains deferred until this candidate is validated. No new runtime option or other rendering changes.

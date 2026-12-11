# Candidate 37 — ordered pre-UID publication contract

Scope: isolated CPU-only model on the experimental branch. No game binaries, runtime path, IPC protocol, configuration or main changes.

C36 proved conditional draw-boundary state equivalence, but its synthetic trace IDs are not real transport UIDs. A partially successful sink also cannot be retried safely. C37 models the next ordering layer:

- Default-disabled compaction; pass-through mode preserves every input and its order.
- An exclusive publisher accepts only inputs not already allocated a transport UID.
- Numbering happens for emitted survivors, not suppressed writes; query/draw and other barrier events retain stream order.
- A throwing sink permanently poisons the publisher, including an ambiguous partial flush. No retry, fallback, or continued publication on that stream.
- Explicit final flush, rejection after finish, and exhaustion before UID wraparound.

The existing portable C36 CI compiles and exercises the new C37 contracts (no new workflow): contiguous emitted UIDs, default pass-through, observable state equivalence, partial and final-flush failure, mixed preallocated input rejection, and overflow. This is a model, not a measured FPS improvement or a proof of production reply accounting.

Remaining gates: actual Client writer ownership across generic/native/upload paths, real allocator and reply-router semantics, local validation and HRESULT/StateBlock equivalence, runtime reset and recovery ownership, and evidence that eligible repeated writes are frequent enough. The model does not claim to implement those gates. Do not integrate suppression into production or promote packages yet. No new profiling or user test requirement.

# M105 M — Real original-game post-Reset Mode1/Mode2 coverage boundary

## Grounding in the true C53 source

The first real M105 Mode0 user trial has confirmed a successful original
full-program backend Reset and visible live menu/map display. Central #29
now reopens Mode1/Mode2 development. A config setting alone must not be
mistaken for actual V2 Draw consumption.

The original Client32 C53 lifecycle currently guarantees:
- In the actual m105_original_client_resource_callsites.h,
  originalBackendResetFinishSource() clears enabled, identity and drawMode=0
  after real backend Reset S_OK; already-quiescent ACK disarm also clears.
- The actual CreateDevice integration stage invokes a one-shot original
  0xfffd Offer, source arm and configured drawMode only on initial
  successful CreateDevice. The Reset / ResetEx code does not re-offer.
- The actual originalIndexedDraw() must return LegacyBeforePublish when
  !ready(), even when the file option still requests Mode1 or Mode2.
- Actual Host64 original 0xfffc retires the S3 owner. S1 new implicit
  Link candidates remain an unverified postbackend shadow, not a new
  authenticated Host+Client epoch or new V2 Draw context.

This is not a Mode0 game failure: Mode0 deliberately runs legacy Draw.
It does show that changing config to Mode2 alone cannot guarantee the
post-menu/post-Reset Draw route is active.

## Concrete change and compile proof

The M postreset mode-coverage source stage accepts ONLY the real original
Win32 Client32 C53 source with the exact SHA256 from the merged M/S2
postrebuild Ready source stage. It separately checks the authentic source
disarm logic, CreateDevice one-shot, and real legacy Draw fallback.

It adds precisely one low-cost original-game Logger snapshot in EACH
actual Reset and ResetEx, under the already-existing opt-in source guard.
The snapshot is emitted after new Client-local implicit Link creation,
before the final ClientState Ready publication. It records ACTUAL
ready() and drawMode:

    M105_GAME_CLIENT_POSTRESET_DRAW_COVERAGE method=Reset active=0 draw_mode=0 new_original_offer_verified=0 pre_ready_source_scope=1 host_ack_proven=0 pixels_proven=0

The values of active and draw_mode are read live, not hardcoded.
The remaining fields truthfully prevent mistaken attribution of this
pre-Ready source snapshot to a new UID ACK, Host Link acceptance or
physical moving pixels. It adds ZERO per-Draw diagnostics and NO
new command, UID, queue, native replay, fake rearm or COM state changes.

Source-negative tests reject drifted actual Client Reset/ResetEx callsites,
missing merged Ready fence, changed one-shot source or old-epoch disarm,
and duplicate witness patching. Windows CI compiles the ENTIRE real
original Client32 DLL and Host64 EXE from ONE prepared original C53
source tree, not a substitute test adapter. CI output is source evidence
only; no player ZIP and no game run.

## Unblocked next stage vs remaining hard gate

M/S1/S2/S3 can continue Mode1 and Mode2 source integration offline.
Before a player performance trial, the actual source must preserve
strict original FIFO order, execute a genuinely authenticated NEW
host-owned one-queue CreateDevice/epoch offer AFTER the backend Reset
and new original implicit Links, verify original UID and Host ACK,
rearm source receipts against true new verified COM/S3 resources, and
prove Host real DXVK261 V2 Accepted for Draws from that same epoch.
No guessed UID, reused old S3 tokens or promoted unverified shadow.

The next accepted single test package must make the following clear:
Mode0 typed total=0; Mode1 at most one attempted actual eligible typed
Draw; Mode2 continuous actual accepted typed blocks, with low-overhead
Client/Host/DXVK counts and fallback reasons, then independent changing
on-screen pixels. The earlier successful Mode0 test is already complete.

Stable v1.3.8, M100 wire, original Reset source logic and existing
Mode0 player candidate remain UNCHANGED by this step.

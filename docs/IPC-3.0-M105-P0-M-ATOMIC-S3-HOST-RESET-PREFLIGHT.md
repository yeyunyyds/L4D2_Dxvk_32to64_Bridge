# M105 P0 — S3 #134 atomic COM preflight narrowly ported to M original Host

The previous M original verified Host registry `preflightOriginalHostRevocation`
checked its outer `activeOperations_` under `mutex_`, dropped that lock,
then separately checked the underlying Registry's private Pin and native COM
`pendingDrops` counters. A static identity verifier could begin between
these reads, giving Reset an admission snapshot that was never atomic.
The original one-way HostOwner finalizer still rechecks its own fences, but
that is not a license to preserve a known TOCTOU window.

This patch takes the minimal **read-only** change from S3 [PR #134]:
keep the existing outer `VerifiedDeviceRegistry::mutex_` held until the
inner `Registry::preflightHostEpochRevocation` finishes. The inner
Registry has its own mutex; no Host driver COM callback is invoked under
these two locks. Existing `Operation` callbacks run outside the outer
lock; they reacquire it only after their inner Registry calls complete.
We do not acquire this wrapper lock around COM QI/AddRef/Release or
change Register/Retire/Pin ownership semantics.

It retains M's **original** Registry h/cpp, original Host S3 interface,
original game resource ownership and all existing original IPC. It does not
import S3's additional deviceLost recovery/reconciliation methods, which
still require separate M one-way authorization and device-loss proof.
The only original Host preparation source-pin update is the canonical Git
blob of `m102_verified_device.h`, verified strictly on each CI prepare.

## Acceptance

The native Linux GCC / Windows MSVC tests compile the **actual M**
`m102_verified_device.h` plus `m102_registry.cpp` and execute:
(1) pending static COM verifier with zero public slots or Pins must yield
`Busy`, even across deviceLost; (2) deviceLost pending final COM Release
with zero public counters must yield `Busy`; (3) after callbacks return,
the preflight and strict new-epoch Reset can finish. The tests have synthetic
COM callbacks, *not* actual DXVK COM in this subtest.

A second independent Windows CI reruns the source-SHA-attested original C53
Client32↔Host64 physical FIFO with the full original `0xfffc` case, real
official DXVK261 backend Reset and x86 Writer reopen. It must pass both
original FIFO UID-order modes. Reuse existing proven binary, no renderer
rebuild, no player ZIP. As with #135, this is the full **extracted case**
in a native adapter, not a game Host program execution.

## Limits

This is NOT the S3 deviceLost stale-ledger reconciliation, live game implicit
SwapChain/Depth retirement, production Reset enable, successful gameplay
ResetEx, or a demonstrated changing physical DWM frame. Normal game Host
still has `m105ResetPositiveGateEnabled=false`; M100 wire and stable v1.3.8
are unchanged. Do not request game tests or FPS for this isolated atomic fix.

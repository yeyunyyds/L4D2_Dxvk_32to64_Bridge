# S3 M105 selective import — atomic original M Host COM preflight

Source base: `cc54e2d1a84db4e9b362b574a8c857616bb53d20` (M active research PR #76 after merged full original Host Reset-case native PR #135). This branch is based **directly on that M current source**, not S3's divergent registry-lost reconciliation fork. Merge target is M's experimental research integration branch only.

## Original verified preflight gap

The M Host S3 `VerifiedDeviceRegistry::preflightOriginalHostRevocation` previously checked `activeOperations_` while holding the wrapper mutex, **released** it, then checked the Registry's real pending COM Release/pin frontier via an independent lock. A verified Host COM operation could start in between the two observations. A preflight that appears clear would not establish a coherent snapshot of in-flight static verification and native COM state.

The fix holds the wrapper mutex until the inner Registry read-only preflight returns. No COM or user callback executes while both locks are held. The Registry method does not take the wrapper mutex, and the wrapper operation guards acquire wrapper only **after** the inner Registry operation releases its lock. This does not add a new queue, UID, IPC transaction or raw shared pointer transfer.

## New native regression

One real `registerVerified` static identity callback pauses before the COM resource is inserted (public Registry counters: liveSlots=0, outstandingPins=0). Both pre- and post-`deviceLost()` preflights must refuse Busy. After unblocking the callback, `registerVerified` fails `DeviceLost`, COM AddRef accounting remains balanced, preflight is permitted as a read-only check, and strict epoch retirement and new epoch create/retire work. The test compiles the **current M actual headers and Registry implementation** on native Linux and MSVC x64. Separate source guard checks for split-lock scope regression and five adversarial edits.

## Key limits

This patch **only hardens instantaneous preflight**; it does not prove a durable clean state after return. The M original 0xfffc reader must still verify authentic STOP, source UID, four publishers, UploadPool, old LoanFence tickets, original Ledger, COM, implicit Chain references, and strict one-shot HostOwner detach before genuine 72B ACK and backend Reset/ResetEx. **Nothing opens the gameplay positive Reset gate.** M remains responsible for one matched source+bin package and true original game Host process / displayed pixel proof. No changes to stable v1.3.8, M100 wire, DXVK261 or IPC1.

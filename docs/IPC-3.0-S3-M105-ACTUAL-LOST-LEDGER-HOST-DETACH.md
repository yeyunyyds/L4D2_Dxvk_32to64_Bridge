# S3: current M105 Host verified DeviceLost and live Ledger reconciliation

**Current M base:** `e74ca99ccdf83d25b63165a1b5469fbd67f0f7ca`, after M #154–#160 source integration, without changing original game configuration. This PR selectively imports the earlier S3 source-only recovery research into current **actual M** Registry, VerifiedDeviceRegistry, Host Ledger, S3 Owner, HostSession and single classified original Host Reset Finalizer.

## Problem and strict recovery boundary

If the exact installed x64 S3 `VerifiedDeviceRegistry::deviceLost()` actually drops all its old additional Host COM AddRefs while the original Host `Ledger` still contains active VB/IB/Texture records, ordinary Host Ledger `revokeLiveForAuthenticatedReset` calls `Registry::unregisterExact`, which correctly returns `Status::DeviceLost`. A real original 0xfffc Reset may then be irrevocably classified as partially committed although there are no S3 COM refs left to retire. A game-level `D3DERR_DEVICELOST` alone DOES NOT mean this underlying real Registry event occurred, and does NOT authorize cleanup.

Only the SAME installed `OriginalD3D9S3Device` may attest actual Registry `lost=true`, nonzero lossEvents, exact old epoch, no live lower Slots, zero outstanding Pins and private in-flight native COM Release `pendingDrops`, no Verified wrapper active operations, no Reset. The wrapper holds its mutex through the lower read-only test; `binding.quiescent()` covers Cookie Pin release still executing outside the map.

The original Host **must additionally** own genuine 0xfffc queue head, independently established x86 Publisher STOP, original Host UploadPool/loan drain and monotonic HostLoanFence close. The new branch lives ONLY inside the existing one-way classified finalizer. If and only if the exact same S3 owner proves completed true DeviceLost, Host Ledger marks stale old entries inactive without a second onRetire, fabricated Destroy UID, Source reply, game-owned COM Release or new IPC. Otherwise it takes the unchanged ordinary retirement branch. Strict S3 `resetAfterRetirement` and actual Host Endpoint detach still follow; partial failure still poisons, never replays.

## Newly fixed subtle prior research bug

The older S3 test-staging design sets a `lostEpochReconciled_` flag and makes `scope(d)` reject old resource callbacks, but `Ledger::matches(d,api)` used `scope(d)`. The actual M `HostDxvkV2::Endpoint::ready()` calls `Ledger::matches` during final `canDetachAfterOriginalQueueDrained()`. Therefore blindly carrying old S3 code would **prevent any successful Host Detach** after loss reconciliation. Current integration splits `sameInstalledIdentity` (for the exact old endpoint's authorized last Detach) from mutating `scope` (permanently rejects old `created/retired/current`). The native fixture asserts both properties.

## Verified and unverified

Win x64 MSVC and Linux GCC compile/run the actual current M `m102_registry.cpp`, real Verified wrapper and Host Ledger with synthetic native COM callbacks; reuses prior S3 loss scenarios and adds the exact old Host Endpoint identity/teardown assertion. Native cases include VB/IB/Texture old live refs, hidden COM Release callback still running despite public zero counters, CPU Pin while lost, wrong Host DeviceKey, nonlost empty Registry, old postloss mutators, strict new epoch and the danger of ordinary onRetire after loss. Windows also compile-checks original Host S3 Owner header against the production signature.

**Not proven:** any physical game invoking `VerifiedDeviceRegistry::deviceLost`, actual in-game DeviceLost recovery, genuine Source STOP/Original PSCS FIFO or reoffer, second true 0xfffd Host+Client new epoch handshake, DXVK pixels or FPS. Source STOP bools in native fixture are synthetic. M still owns sole default-OFF candidate integration and may choose to defer importing this correction until its game real-loss trigger is authenticated. This does not modify stable v1.3.8, M100 ABI or introduce Draw synchronization.

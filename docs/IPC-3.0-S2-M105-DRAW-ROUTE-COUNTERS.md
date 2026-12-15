# S2 M105 indexed Draw route counter component
Scope: independent opt-in component, M #29/#76; not yet installed in original Client32.
Source reviewed: m105_original_client_resource_callsites.h blob ef2104d24513115d2bd374eddf8333c497d21edb.
One relaxed lock-free increment per returned routing decision, no per-Draw logging.
M owns production staging/source locks, lifecycle integration and snapshot emission.
## Exact route mapping in originalIndexedDraw
- Same-device faulted stop -> StopBeforeAttempt.
- !ready / response required / wrong device -> LegacyIneligible.
- mode == 0 -> LegacyMode0.
- mode 1 exchange already claimed -> LegacyOneShotUsed.
- invalid mode -> StopBeforeAttempt.
- actual m105SubmitOriginalTyped Success -> Published.
- sourceProvedNoPublish && healthy -> FallbackBeforePublish.
- remaining submit failure after poison -> StopAfterAttempt.
Use a single note on each existing return; preserve control flow. Published means actual
submit Success, not Host received, backend completed or GPU/display. LegacyRoutes is
a decision, not proof the original caller successfully submitted the Native command.
The current function only covers indexed Draw, not every API Draw. Do not map its
total directly to S4 whole-device counters. Fallback cause is only known as safe
prepublication reject; use S4 other until an authoritative cause exists.
Mode1 attempt cap is the existing one-shot claim, not this observer.
Do not clear on arm() or configureOriginalDrawMode(): this could erase prior legacy
Draws or race a caller. M must define a caller admission/quiescence boundary at Reset,
archive old window and then clear before opening new window. Writer fence alone
does not cover legacy early returns. If no such boundary is proven, retain cumulative
diagnostic counts and do not declare an epoch partition.
S4 #148 v1 has no stopped bucket. Reject stopped windows for clean performance
admission rather than converting stops to legacy. Legacy dispatch confirmation,
nonindexed coverage, phase identity, fresh Offer/ACK, and actual log provenance
remain mandatory M/S4 integration items.
CI here covers only the portable counter component; no game, FPS, Win32 Client DLL
or source staging claim. No M100, original IPC1, stable or runtime default changes.

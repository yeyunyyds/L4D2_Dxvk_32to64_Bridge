# M105 P0 — actual original Host64 Reset and implicit COM telemetry joint gate

This is a laboratory compilation integration, **not** a gameplay patch.
M #127's Host Reset canary source and S1 #130's old implicit COM owned-Release
trace compiled independently, but both on the same original Host64 still
needed validation. The order matters: put S1 after M and its
`const bool m105ResetPositiveGateEnabled=false` source anchor is inside M's
canary-OFF preprocessor branch, hiding the trace when Reset canary is ON.

Stage M's genuine original C53 baseline, production Link/Owner, Client implicit
Link UID and Present UID first; stage the S1 real Host Link/Destroy/Unlink
trace second. Then stage M's existing `canary.patch` using
`scripts/m105_p0_compose_implicit_trace_reset_canary.py` after strict
S1 receipt SHA checks. The one-way Host finalizer and S_FALSE fallback
remain exact, and S1 only observes actual COM Release and map erasure.

The separate Windows x64 source CI must require both compiler markers in
one actual Host compile with `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1`,
`LDB_S1_M105_P0_IMPLICIT_REF_TRACE=1` and
`LDB_M105_P0_RESET_HOST_FINALIZER_CANARY=1`. No new Reset authority,
no extra COM Release, no source queue change, no user ZIP, no game run,
no DWM pixel claim; stable v1.3.8 and M100 ABI unchanged.

Passing joint compilation will **not** prove the old implicit references
were truly all released in the game, nor prove a physical production Host
positive Reset. Those remain separate runtime acceptance gates.

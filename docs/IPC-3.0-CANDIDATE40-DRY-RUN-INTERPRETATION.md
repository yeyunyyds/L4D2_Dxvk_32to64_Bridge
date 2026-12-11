# Candidate 40 — evaluate C39 observation without conflating repetition with removable commands

**Scope:** Experimental PSCS Client diagnostics and conservative offline interpretation. No protocol change, runtime call suppression, main/compatibility backup promotion or new FPS claim.

## Verified against the pinned Bridge Client

The existing `SetRenderState` Client method updates its shadow or StateBlock capture state, submits a `ClientMessage`, then executes `WAIT_FOR_OPTIONAL_SERVER_RESPONSE`. Under `GlobalOptions::getSendAllServerResponses()`, that macro consumes a per-UID Host response and returns the Host HRESULT. When this option is off it returns D3D_OK. The existing `getEliminateRedundantSetterCalls()` fast path can already skip **equal-value** setters, including a StateBlock-recording-specific branch. It does not prove that two *different* values can be collapsed before a Draw; nor does it validate all possible numeric render states. The C39 static hook records successful Native submissions only and has no visibility into local-only getters/stateblock side effects.

Consequently:
1. **all-responses ON** explicitly blocks any omission of a Host command without a correct new response mechanism. C39 remains observability-only in either mode.
2. **redundant-setter switch ON** can remove equal-value API calls *before C39 sees them*, so C39 same-value statistics may be lower than the workload's actual API repetition.
3. **changed-value repeats** are potential final-state overwrites, but Get*/StateBlock/history/validation, other Client call sites and backend side effects remain unproven. Do not equate these with safe removals.
4. The C39 bounded window treats native draws, other native calls, UID discontinuities, device changes, failures and capacity as barriers. Untracked local observations can remain invisible. The counters are lower/upper *syntactic* observations only, not a complete command graph.

## C40 changes

- The compile-time-off C39 summary adds `device_changes`, `all_responses`, and `redundant_switch` to each cumulative snapshot (no per-call log); unchanged command/UID/reply path.
- `scripts/analyze_c39_dry_run.py` reads **one** Client log, requires at least two complete cumulative snapshots, uses the last two and rejects counter resets, inconsistent counts or policy changes. Outputs actual window counters, a strictly labeled syntactic repetition fraction, and a permanent `safe_elimination_proven=false / commands_authorized_to_suppress=0`. It does not guess FPS/latency.
- `tests/test_c40_dry_run_analysis.py` exercises monotonic deltas, all-responses-on denial, malformed or mixed sessions, policy drift and empty render-state interval. The existing Windows/Linux contract workflow runs these tests.

Example usage for a future deliberately diagnostic Client log (not required for this commit):

```powershell
python scripts/analyze_c39_dry_run.py "l4d2-api-wait-client-example.log" > c40-readout.json
```

The filename is illustrative. C39 diagnostics must be compiled on explicitly; it is not a `bridge.conf` option. Samples require **at least two million native submissions** with the current summary cadence, and represent only the last interval. For shorter captures the analyzer will refuse to manufacture data. A diagnostic build is not a production FPS comparison.

## Stop/go gate

The current gate remains **NO runtime suppression**. A source-backed, device-safe, per-call HRESULT/StateBlock/getter validated admission rule, correct single-writer and reply lifetime, and representative high-load diagnostic data are prerequisites. If repeated setters are rare, stop investigating compaction rather than building more transport protocols.

Validated claims concern the pinned upstream Bridge source, not external game source or GPU time.

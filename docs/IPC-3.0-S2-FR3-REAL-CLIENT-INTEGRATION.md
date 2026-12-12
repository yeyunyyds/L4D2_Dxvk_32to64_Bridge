# S2 FR3 — real x86 Client-only read-only source hooks

**Remote-DXVK plan 2.0** · S2 independent branch:
`research/ipc3-s2-fr3-x86-source-hook` · forked from
`experimental/ipc-3.0-pscs` at `fa42d82ade8ca1177da2790b3661f0de4699bb00`.
This is **not** a release, M integration commit, game performance measurement
or authorization to suppress anything. The existing x64 Host and x86 Host
source remains unchanged. M owns shared integration, DXVK and gameplay packages.

## What is actually hooked

`scripts/prepare_s2_fr3_real_client.py` overlays the **pinned public
upstream** after `prepare_pscs_native_hotpath.py overlay`. It verifies
the Native source hashes and uses exact, once-only source anchors.
The opt-in definition `LDB_PSCS_S2_READ_ONLY_AUDIT=1` is passed **only to
the x86 Client** by `scripts/build_s2_fr3_real_client.ps1`.

1. At the start of the real seven D3D9 wrapper methods:
   `SetVertexShaderConstantF/I/B`,
   `SetPixelShaderConstantF/I/B`, `SetTexture`, count an
   original API entry by exact family **before invalid args/device
   error early returns**, using relaxed atomics and no command UID.
2. The existing source's `SetVertexShaderConstantF` contains two
   already implemented fast return points for `skip`: the ordinary
   no-diagnostic early return and the delayed return when legacy
   data capture is enabled. FR3 increments the already-skipped
   VSFloat counter only at those precise return sites. No speculative
   skip is counted for vertex I/B, pixel F/I/B or Texture, and no
   state update/StateBlock/getter/COM semantics change.
3. In the real `DeviceBridge::Command` destructor, after successful
   `finish()`, and only if the original Client writer mutex is
   held (`m_locked`), count one successfully queued Generic
   Shader/Texture record with the original `s_cmdUID` and object
   ID. This is **Client queue commit** — it does not assert that Host
   has yet consumed this command. Failed/incomplete submissions are not
   counted as successful.
4. At the original `pscs_core::StreamWriter::flush` publication
   frontier, count the **actual** `used` block bytes immediately
   after `producer.published.store(++seq)`. This is physical PSCS
   block traffic. Scope: **all instrumented x86 Client PSCS writer
   blocks**, not only Device Bridge nor only Shader/Texture bytes.
5. Every 65,536 successfully queued observed operations, emit ONE
   bounded summary with seven families' raw/skip/queued counts and
   total PSCS physical blocks/bytes. There is no per-Draw logging,
   per-call heap allocation, extra writer mutex, detailed event queue
   or new reply/wire/UID field. Logs are diagnostic and may perturb
   some Client CPU; S4 must calibrate before any timing claims.
   A source handler thread may race the sampling moment even though
   all counters are atomic; do not treat a summary as a synchronized
   frame boundary.

`experiments/ipc-3.0/core/s2_fr3_live_hooks.h` reuses the already tested
FR2 `CaptureRing<2,false>` and original read-only observer header.
The shim is entirely compiled out of ordinary Client and Hosts unless
the explicit flag is defined. The original build tree is source-locked
by the existing Native manifest and a separate four-header FR3 receipt.

## Frozen real binary identity and gates

`prepare_s2_fr3_receipt.py` rejects unprepared/stale Native PSCS source,
missing or duplicated hooks and extra header drift. It creates a distinct
`pscs-native-s2-fr3-readonly` receipt/build ID incorporating all source
SHA-256 hashes, `release_version=null`,
`audit_default_enabled=false` and `gameplay_validated=false`.

`verify_s2_fr3_package.py` reads **actual Meson compile_commands.json**
for all three compiled roles, demands that the source flag appears on both
x86 Client D3D9/API and Command implementation translation units and
**never** in x64 Host or x86 Host compile commands; also verifies
packaged binary SHA-256 and full frozen source identities.

`.github/workflows/ipc3-s2-fr3-real-client.yml` runs the pinned actual
Windows/MSVC matched Bridge build and captures diagnostic receipts as
a named **NOT-GAME** artifact. The build is a compiler/identity gate,
not a gameplay correctness, FPS, P99 or long-frame measurement.

## Remaining functional evidence; M integration contract

After all real compiler gates, M may review whether a separately
identifiable opt-in build is needed for a short same-scene run.
The first comparison must be summary instrumentation OFF/ON with
identical original route and shader/texture logic. No other
modifications are implied. Capture source raw-by-op, already-skipped,
actually queued, physical bytes and unchanged Host route receipts.
Never add times from nested client/host spans. If the source call
rates are low, or the instrumentation is too costly, **stop**.

The FR3 source only observes 7 known method families and the currently
proven existing VSFloat skip. The exact observed source-op
`raw - skip - queued` difference can include invalid calls,
DeviceLost, state failures, and other paths; never blindly attribute
the entire difference to safe suppression. No time/latency claim is
justified until an actual game P99 and a matched A/A self-overhead
test is available.

## Independent actual x86 Client build and source gate result

**PASS** — [CI #48912259373](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48912259373),
tested source and workflow revision `f730b455ec7ef642947be67efed6a812e33435c2`.
The genuine prepared pinned source accepted the seven FR3 hooks
(`S2_FR3_ACTUAL_PREPARED_CLIENT_ONLY_HOOKS_PASS 7`) and was compiled
as a matched Windows/MSVC Release package. The actual Meson compiler
commands and packaged SHA receipts verified:

| Component | Compilation records | Carrying FR3 Client opt-in |
| --- | ---: | ---: |
| Real x86 Client | 54 | 54 |
| Real x64 Host | 25 | 0 |
| Real x86 Host | 25 | 0 |

Frozen compiled package ID:
`ldb-pscs-s2-fr3-audit+e84da487d11923f2`.
The native C++ atomics/ABI proof also passed
`S2_FR3_FOUR_INDEPENDENT_PSCS_PUBLISHERS_ATOMIC_PHYSICAL_PARITY_PASS`:
75,000 successful synthetic Device queue submissions, 80,000 raw
source setters, 5,000 existing early skips; four independent
physical PSCS publishers contributed 160,000 blocks and 15,360,000
actual *test* bytes without a race or detailed-event drop. This is
an independent counter model and **not real game traffic**.

**Safety improvement:** Client Device queue `queued` counts remain
writer-owned under the original Device mutex. Physical PSCS byte
and block counters became **separate relaxed atomics**, because
Device/Module/other queues may have independent original mutexes.
They are copied into the bounded summary, not mutated through the
single-publisher FR2 ring. As a result, the actual summary is
concurrent/approximate across independent counters, never one
fully synchronized GPU frame.

The first preparation attempts rejected untouched TU absence from
the Native overlay manifest and Windows CRLF/LF canonicalization.
Both were corrected *without removing source SHA locking*. First
genuine Release compiler success belongs only to #48912259373
and must not be attributed to earlier source-preparation runs.

### Log parser and evidence restrictions

`scripts/analyze_s2_fr3_client_log.py` consumes the real bounded
`LDB S2 FR3 counts` source receipt and refuses missing/duplicate,
malformed, non-monotonic or overflowed integer fields. It emits
source raw/skipped/queued counts for each of seven families, with
physical bytes kept in their wider all-Client-queues scope.
It **never** computes safe-to-elide calls from raw-minus-skip-minus-queued.
If a matching build-info file is supplied, it validates the *variant*
but cannot independently match the log to its process/session
without a separate M/S4 session attestation. It never guesses FPS,
frame time or a CPU speedup.

Independent [CI #48912565747](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48912565747)
**SUCCESS** on synthetic parser success, missing fields, duplicate
keys, bad signed/oversized counts, rollbacks and misidentified build
metadata. Its source-only SHA
`54129400eccf8287d212ae5bd27f689f60427572`
is newer than the compiled C++ source revision, and does not imply
a second changed Client binary.

**Decision:** make FR3 available as a separate default-off
M-reviewed opt-in x86 Client capture. Do not merge into integration
or release, do not ask for an isolated game test that duplicates
M's upcoming combined high-pressure test, and do not interpret
CI as proof that real L4D2 is frame/UID equivalent with observation
enabled. M must align the source summary with M75 Host route and
S4 game-present frame receipts before performance judgments.

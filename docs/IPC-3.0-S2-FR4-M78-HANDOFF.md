# S2 FR4 → M78: exact integration seams and capture validity

**Ownership:** S2 supplies source-only experimental hooks, M owns every
shared Client/Host/DXVK binary and same-session M78 game package, S4 owns
observer self-overhead/presented-frame evidence. Do not merge this research
branch or modify `main` based on this handoff.

## Existing compiled FR3 baseline, now FR4 checkpoint improvement

- Last actually compiled original FR3: [real x86 Client/x64+x86 Hosts
  #48912259373](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48912259373),
  matched build `ldb-pscs-s2-fr3-audit+e84da487d11923f2`,
  source SHA `f730b455ec7ef642947be67efed6a812e33435c2`.
  Instrumentation only on 54/54 x86 Client compilation records and no
  Host (0/25+0/25), verified source/binary SHA.
- FR4 adds first/each 256th *queued* Present and queued Reset/ResetEx/
  Destroy source checkpoints, plus original Client PID/UID/device and queued
  Reset/Present counters. This is necessary because FR3 previously logged
  only every 65,536 successfully queued setters and might emit **no**
  diagnostic during a short foreground session.
- **FR4 requires a newer independent source/CI receipt.** Do NOT use
  the green original FR3 compiler as proof of the new FR4 Client.
  The strict parser has [independent CI #48915825256
  SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915825256);
  native FR4 Client compiler requires its own green Actions run.
- No Shader/texture command is suppressed or reordered. Original
  per-setter HRESULT, UID, Client shadow states, StateBlock behavior and
  PSCS wire bytes are unchanged by the source-only instrumentation.

## Exact four source locations for M's existing unified build

Source generator:
[`scripts/prepare_s2_fr3_real_client.py`](../scripts/prepare_s2_fr3_real_client.py),
only on this independently built PR. It runs **after**
`prepare_pscs_native_hotpath.py overlay`, before
`prepare_pscs_native_build.py` freezes source SHA.

| Real prepared file | Exact anchor / result | Meaning |
| --- | --- | --- |
| `src/client/d3d9_device.cpp` | Seven `Direct3DDevice9Ex_LSS<EnableSync>::Set{Vertex,Pixel}ShaderConstant{F,I,B}` and `::SetTexture` `try {` entrypoints | Before pre-existing early returns; 7 raw-source per-op relaxed atomics. |
| Same x86 Client TU | **Only** the two existing VSFloat `if(skip...)` returns, before actual return | Exactly actual previous Client dedup. Other Setter equality is NOT a skip. |
| `src/util/util_bridgecommand.cpp` | The original Device specialization of `DECL_COMMAND_FUNC(, ~Command)`, under original `m_locked` writer mutex, after real successful `finish()` and before `++s_cmdUID` | Count successfully queued **Generic** Shader F/I/B or Texture with original UID; first queued Present, every 256th queued Present, queued Reset/ResetEx and Destroy checkpoint. A queued Present is NOT a physically displayed frame. A queued Reset is NOT a successful Host Reset. |
| `src/util/ipc_full/pscs_stream.h` | Immediately after existing `s.producer.published.store(++seq,std::memory_order_seq_cst)` | `physicalBlocks` and `physicalBytes` use separate relaxed atomics because Device and Module/response writers can have independent original mutexes. They count **all Client PSCS writer blocks**, not just seven observed setters. |

Exact no-event implementation:
[`experiments/ipc-3.0/core/s2_fr3_live_hooks.h`](../experiments/ipc-3.0/core/s2_fr3_live_hooks.h)
reuses `CaptureRing<2,false>` with no detailed event buffer writes, no
per-Draw logs, no heap/extra lock on source hook. Read-only Source
wrap must be compiled with `LDB_PSCS_S2_READ_ONLY_AUDIT=1` on **x86
Client only**, default OFF and separately frozen matched build ID.
Do NOT apply the original S2 script blindly after M77's distinct M74/M75
overlays: M must reconcile its changed Client source anchors and
existing cross-role receipt, abort on source SHA mismatch.

## FR4 checkpoint summary schema v2

All field values are unsigned integer strings, once per source
checkpoint under the original Device bridge writer mutex. Same original
`LDB S2 FR3 counts` prefix, plus **required**:

- `checkpoint_reason`: 1 = 65,536 setters, 2 = first queued Present,
  3 = each 256th queued Present, 4 = queued Reset/ResetEx,
  5 = queued Device destroy.
- `checkpoint_uid`: original **queued** command UID, may wrap.
- `checkpoint_device`: existing original Client bridge handle.
- `client_pid`: x86 process ID, must match the game Client PID in
  the M78 session manifest. It is not the Host or the DXVK DLL PID.
- `reset_commands_queued`, `present_commands_queued`: cumulative
  source-side queued command counts, not physical Host success or
  original PresentMon displayed-frame counts.

Seven op families each report separately:
`raw_*`, `skipped_*`, `queued_*`, where `*` belongs to
`vsF,vsI,vsB,psF,psI,psB,tex`; also
`physical_blocks`, `physical_bytes`, `wire_records_unknown`.
A successful original Generic `Command::finish` is queued, not
verified Host-executed. Physical bytes include OTHER client traffic.
Raw/skip counts are atomic on API threads; queue counts are Device-mutex
owned; block counts are separate cross-stream atomics. Even on one
Logger line, these counters are NOT a globally synchronized frame
sample. Do not infer `raw-skipped-queued` means safe elision.

`scripts/analyze_s2_fr3_client_log.py` has strict v2 receipt,
same-PID and monotonic raw/skip/queued/PSCS byte validation,
boundaries, UID-wrap support and safeguards against deriving FPS.
M78 must **also** verify full game PID, build ID, package hashes,
same process session/epoch, actual M75 Host executed-route receipts
and S4 original *displayed* frame capture. FR4 does not solve
S4's distinct Host v3-Direct vs v4-Texture Direct subroute
attribution blocker: do not identify that subclass solely from
coarse M75 `direct` counts.

## Correct single consolidated field experiment

M78 field goal remains one bounded, consented game installation with
empty → crowd lights OFF → crowd lights ON segments using source
and Host logs plus actual PresentMon displayed-frame durations.
Instrumented/disabled scene sequences must have independent
identical-source route profiles, and observer A/A self-cost must be
measured. No separate S2-only game run. Recording diagnostics should
be enabled only on the selected opt-in Client binary; the baseline
and fallback must remain available unchanged. Prefer first/256 Present
source-checkpoint pairs around section boundaries, while reporting
the imperfect checkpoint-time alignment, not invented exact per-frame
source attribution.

**Current S2 deliverables:** research PR #30 FR2 offline foundation;
PR #33 actual Client source compiles, FR4 extended checkpoints; PR #31
GI1 speculative copy path is *parked* due inconsistent Windows CPU
results. No L4D2 high-pressure FPS/P99 or eliminable packet ratio
has been measured in any of these experiments.


## FR5/FR6 offline safety improvement for M79+ · 2026-12-11

The original FR4 compiled Client printed a full `Logger::info(format_string(...))`
**inside the original DeviceBridge command mutex**. That makes an otherwise
read-only observer capable of extending Client command-gate hold time and
potentially introducing Logger→Bridge lock-order contention. This is an
*identified source-instrumentation risk*, **not** evidence that the earlier
M79 AppHangB1 was caused by FR4: M79 did not integrate this instrumented
Client, and its WER report lacks a hung-thread stack.

**FR5 moves formatting and all diagnostic I/O after the original**
`++s_cmdUID` → `s_commandOwned=false` → original
`m_mutex.unlock()` → `++s_cmdCounter` lifecycle. While the
*original* Device writer mutex is owned, a checkpoint only copies
a bounded `ExactCounters` snapshot, the queued UID/device and the
checkpoint reason. No exception path replays a command. A sparse
`std::optional<ExactCounters>` means the several-hundred-byte snapshot
is **not zero-initialized on every Draw/command** and is constructed only
on the first/every 256th queued Present, queued Reset/Destroy or the
65,536-Setter volume boundary. The real generated
`util_bridgecommand.cpp` is validated using a fail-closed source-order
gate in `prepare_s2_fr3_receipt.py` and attested in the matched package.

**FR6 adds the required same-binary runtime OFF/ON mode.** The
compile-time `LDB_PSCS_S2_READ_ONLY_AUDIT=1` still goes to x86
Client **only**, never Host; it means *ability to observe*, not that
observation is enabled. The instrumented x86 Client now latches the
process environment variable **once**, when first used:

- Absent `LDB_S2_CLIENT_COUNTERS`, or values other than the exact
  literal `1`: source observer **OFF**, including raw API, existing
  skip, queued Command and cross-stream published bytes.
- Exact `LDB_S2_CLIENT_COUNTERS=1`: source observer **ON**, read-only.
  The flag is latched for the process lifetime; it cannot mutate
  observation behavior midway through a scene.
- Both modes use the **same exact x86 Client/Host/DXVK binary hashes**.
  The only permitted variable in this particular observer A/A is the
  process environment at game start, and the normal M78 host-route
  mode must remain identical. A separate, new process is required for
  each OFF/ON run; a Steam-delegated existing game process is not
  proof that a new environment was applied.
- Neither mode changes original D3D9 return, UID, command byte
  format, PSCS credit/reply, reset logic or Host replay. The OFF
  mode still contains a tiny `enabled()` branch; it is not equivalent
  to an uninstrumented original Client. S4 must still estimate
  timing self-overhead with matched original game frames.

The small Linux source model runs identical binary in four fresh
processes (absent, `0`, `11`, `1`) and verifies strict default
OFF versus full seven-family source and four publisher ON counts.
Actual x86 MSVC package receipt additionally requires
`client_log_outside_writer_lock=true` and
`client_counters_runtime_opt_in=LDB_S2_CLIENT_COUNTERS=1`.
**Never claim FR5/FR6 native compiler green based only on the prior
FR4 compile**; use the new run/commit SHA and verify all three roles.

The official central DXVK baseline has since changed to **official
2.6.1** for future M/S1 work. This S2 Client-source observer is
backend-agnostic but its *standalone historical matched package*
is NOT a license to mix older Host/DXVK binaries with M79 or a new
2.6.1 build. M alone owns building a complete same-source,
same-session package. No new L4D2 game run requested for this S2 fix.


### FR5/FR6 final offline receipts (confirmed native compiler)

[CI #48939260467](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939260467)
passed the full real three-role Windows/MSVC matched package after
**post-unlock sparse snapshot FR5**. The later source includes a separate
opt-in switch:

**[CI #48939610965](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939610965)
SUCCESS on both jobs**, exact source + workflow SHA
`abb1a88cb9f32b3f0af381fb075006c54d29c7d9`.

- x86 Client: **54/54** actual MSVC Release compilation commands
  carry `LDB_PSCS_S2_READ_ONLY_AUDIT=1`.
- x64 Host **0/25**, x86 Host **0/25** carry that compile definition.
- Real source lock-order attestation: bounded `fr4Snapshot.emplace`
  under the original Device mutex, followed by original UID advance,
  original owner transition and mutex unlock, then original command
  counter increment, **only then `Logger::info`**.
  A sparse `std::optional<ExactCounters>` never initializes a full
  snapshot on every ordinary command.
- Packaged frozen build ID:
  `ldb-pscs-s2-fr3-audit+12cd2488cbdccd59`,
  distinguished from pre-FR6 FR3/FR4 packages; both original bridge
  x64/x86 Hosts remain uninstrumented.
- Four Linux fresh invocations of the **same one** compiled Client
  source-model executable with absent/`0`/`11`/`1` env:
  first three produced **zero exact counters**; exact `1`
  emitted the expected independent source counts and four-publisher
  atomic physical blocks, as well as first/256th Present and
  Reset/Destroy checkpoints. This is NOT a Windows game-time
  ON/OFF proof, only portable runtime semantics proof.
- [Strict parser CI #48939588277](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939588277)
  SUCCESS on the new default-OFF build receipt with bounded source
  semantics and no inferred FPS.

**Integration gate remains unchanged:** M owns all actual M79/M80
Client/Host/DXVK bundle work and all real-game tests; S2 does not
request a new game session. The prior M79 AppHangB1 is a separate
unresolved Client hang, **not attributed to FR5/FR6** (not present
in its game binary). The new central official DXVK 2.6.1 baseline
means the standalone FR6 package is **not a replacement** for the
full matched official-source package. When M adopts these
independent source-only hooks, verify unchanged packet/UID/HRESULT,
same-build original presented-frame A/A, runtime source mode
attestation by real PID, and distinct Host v3/v4 Direct route
execution before identifying a performance benefit.

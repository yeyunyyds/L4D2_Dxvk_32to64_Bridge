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

**Current test status:** native source overlay and three-role actual
MSVC build CI initiated; no result claimed before the full compiler
and artifact verification gates complete.

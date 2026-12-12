# S4 · M79 first Client AppHang offline WER / original Bridge log evidence

**Plan:** Remote-DXVK execution plan 2.0,
blob fa736a3f0573ddff3859efc27d78abd5c29d1c2e.

**Scope:** Independent evidence parsing and causality restraint.
No game execution, no Host/Client/DXVK hotpath, no anti-cheat hooks,
no new game test request, no real-game FPS claim.

## Current historical evidence and attribution

Engineering issue #20 already established the following observations
from a *real* user M79 game session. These were reported by M after
accessing an original Windows WER file; **S4 has NOT personally
reprocessed the original real WER in this branch** because its bytes
were not included in the current source CI. The regression fixtures
under tests/ are completely synthetic and are never actual gameplay.

- Real Client: left4dead2.exe, game variant Left For Neko;
  real original session GUID
  641167f0-1878-4531-ba4f-f6968f2f72d8,
  x86 Client PID 19304, x64 Host PID 23880.
- First M79 A game trial: build b109a7ef61decedb,
  139,899 Host NativeScalar Draw executions, 0 Direct,
  Reset=1. This is **successful execution prior to hang**, not
  proof that game continues to respond to window messages.
- WER 1001 report classified the game process as AppHangB1,
  not a confirmed APPCRASH/Client AV. EventTime source FILETIME
  134415237342907783 converts to
  2026-12-12T04:35:34.290778Z
  (2026-12-11 20:35:34.291 PST).
  The Windows upload occurred ~4 s later; Host reports game peer
  exit 0xcfffffff at 04:35:38Z.
- Earlier CreateTexture(1x1 DXT1) D3DERR_INVALIDCALL logs
  around 20:35:14.592–.595 PST, and LockRect failure
  around 20:35:16.533 PST, precede the WER time by
  ~19.7 s and ~17.8 s. **They could be relevant but this
  temporal order alone cannot prove causation.**
  Similarly, Host's peer-exit 0xcfffffff is NOT the original
  Client exception status and cannot be used as one.
- WER Report.wer metadata lists 178 client-loaded modules,
  including left4neko.dll, L4D2BridgePlugin.dll, L4D2Visual.dll,
  L4D2DangoMusic.dll, L4D2CheckAndFix.dll and RTSSHooks.dll.
  Module *presence* is not stack ownership; screenshot text
  KERNELBASE.dll+149392 does not provide a cause or a full
  call stack.
- The archived WER file described in issue #20 contained no
  client thread stacks, dump or wait chain. Windows classified
  the process as unresponsive; S4 cannot infer whether the game
  thread was blocked on Host response, rendering/UI event pump,
  a plugin, a GPU driver, or a separate failure.
- Previous M79 Windows x64 custom DXVK 3.2.1 allocation-null
  hardening was independently tested against forced OOM but
  does **not** prove the subsequent Client AppHang is fixed.
  The second M79 A game trial reportedly executed 6.1 million
  NativeScalar Draws and quit normally; this does not remove
  uncertainty from intermittent first-load hangs.

### Correct current evidence status

- Windows-reported game Client hang: **observed**.
- Identified faulting Client thread/wait API: **unknown**.
- Host DXVK AV during this M79 first trial: **not observed in
  the cited report**.
- M79 OOM fix fixes *this particular* hang: **not established**.
- M79 gameplay reliability regression vs stable: **not established**.
- Actual in-game P99/long-frame improvement: **unmeasured**.

## New executable S4 tool: original WER and real M79 source ZIP

scripts/s4_m79_wer_archive_triage.py reads existing files only.
It accepts original (nonedited) Windows Report.wer, optional raw
M79-A-session.zip from M's already delivered collector, and optional
Windows Event Viewer XML export (IDs 1000/1001).

Example, with **placeholder paths** replaced with existing genuine
files (not a request for another gameplay test):

    python scripts/s4_m79_wer_archive_triage.py \
      --wer "Report.wer" \
      --m79-field-zip "M79-A-session.zip" \
      --local-log-date 2026-12-11 \
      --log-utc-offset-minutes -480 \
      --out "s4-m79-original-evidence-adjudication.json"

The date and UTC offset flags are only for a log that uses unqualified
local [HH:MM:SS.mmm] timestamps; they must be anchored to the actual
capture/local timezone. Do not guess day or offset (especially near
DST or midnight). If uncertain, OMIT these flags; original WER UTC
remains valid, while local Bridge event times remain unknown. The
tool never guesses timestamps by pretending the WER reported
a precise *hang onset*. Its EventTime is a reported Windows event,
not a high-precision root-cause start timestamp.

The input M79 collector currently accepts .log/.txt/.json/.csv in
selected game directories but does not collect .wer from Windows
ReportArchive; WER remains a separate optional input. This is a
collector *coverage limitation*, not evidence that WER did not
exist. S4 does not patch M's original collector or pretend the
raw WER appears inside the original M79 ZIP.

The tool independently checks:

1. WER UTF-16 BOM decoding, EventType, original FILETIME,
   target game name, and SHA256; it does NOT reinterpret WER
   hang signature P4/P5 as an exception code.
2. M79 archive original per-file SHA256, file length, exact
   manifest inventory, duplicate/unsafe ZIP entry rejection.
3. Original M75/M78/S3 Host receipt JSON matching collector's
   claimed totals and route count reconciliation.
4. Host session GUID uniqueness; ambiguous or mixed Host
   sessions are explicitly marked unfit for one-WER attribution.
5. Client/Host event ordering, with absolute UTC only if
   the original ISO timestamp exists or the log local date
   and offset are independently supplied.
6. Original loaded-module presence vs actual fault attribution:
   all timestamps are annotated as evidence, not a causal
   explanation. No hidden call-stack or FPS is fabricated.

It writes a structured JSON review with exact original artifact
hashes, possible event associations, and explicit unsupported
conclusions. The tool deliberately does not extract private WER
module lists verbatim into GitHub or upload a real user's trace.

## CI proof and limitations

The S4 test uses ONLY fictional WER and fictional M79 source
bytes to test behavior; it does not contain or represent an
actual user report. Tests reject false AppCrash classification,
bogus FILETIME, raw archive SHA mismatch, a M75 route-count
contradiction, hidden extra ZIP file, duplicate paths, ambiguous
second Host session, wrong Windows XML event, and invented
Client-stack attribution.

Source:
- scripts/s4_m79_wer_archive_triage.py
- tests/test_s4_m79_wer_archive_triage.py
- .github/workflows/ipc-3-s4-m79-wer-offline.yml

**Independent offline CI accepted:** [Windows + Linux #48939178978](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939178978) SUCCESS. Both OS jobs passed all 24 fictional-WER/schema and counterexample tests; no real-user WER was uploaded to that CI and no game was launched.

The offline audit cannot determine *where* the Client blocked
without an original suspended/hung Client thread stack or a
WER memory dump. Because the user has asked for offline progress,
this remains a **dependency for diagnosis**, NOT an instruction
to conduct another game trial now.

## DXVK upstream baseline separation

On experimental main commit 654e993556da59511b189ca760b855e2e0394b47,
central switched FUTURE shader/texture receiver research to official
DXVK 2.6.1, exact upstream SHA
2b1a284f8453baa2bd193709b67e5183074c74ba.

The earlier M79 OOM and AppHang test package was built with
custom DXVK 3.2.1. Its evidence remains real historical evidence
*for that original build only*, not a result for the new official
2.6.1 port. No mixing 3.2.1 Host/client/custom DLL with
unverified 2.6.1 DXVK and no A/B gain inference from different
upstream source without a separately matched control. S4 records
the upstream-version boundary, it does not build or modify either
runtime baseline.

**Next offline work if available:** independently inspect an
existing original full hung-Client thread/wait-chain dump. Merely
re-reading Report.wer without a stack cannot identify the
blocking function. S4 can continue code review and evidence
acceptance without requiring a new gameplay run.

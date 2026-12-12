# S4 directly installable field module — integration contract

**This is a real deliverable, not just a research document.** It
contains one self-contained standard-library Python 3.10+ offline
measurement module that can be included as
measurement/s4_field/ in an existing M79 experimental game ZIP.
The S4 builder also creates ONE complete M79+S4 research ZIP,
not loose, untracked scripts. It does **not** modify any
Host/Client/DXVK DLL, bridge.conf, ABI or game content. It
does not replace S3's separate x64 runtime integration library.

## Exact source and version boundary

Initial integration target is genuine Windows M79 combined artifact
#16595614917 from CI #48927239469: inner ZIP
m79-oom-guard-unified-RESEARCH.zip, source
ca34f220120cc8c730fb900c020c362e3fbebf08,
Bridge build ldb-pscs-c53-host+ed60326e4498096a,
and custom DXVK SHA256
d1aed7a43393bd7512347ad57b242bc7567d8e47168596a385dc224755b6afe5.

This original research candidate uses modified upstream 3.2.1:
167f9de161a4f1b71a5e53f6202ac3d241952ae1.
Future official v2.6.1 research source
2b1a284f8453baa2bd193709b67e5183074c74ba
is a **different** runtime. S4's installer refuses
unknown/M82/2.6.1 binary identity by default.
An explicit --allow-unknown-source is only for developer
preparation, and produces an attestation marking the
new build *unverified* for in-game acceptance. This
cannot convert independent x64 source parity into
real x86 Client+Host game proof.

## M packaging: one source-locked module → one finished candidate

After extracting M's original GitHub research-artifact ZIP and
finding the nested original game candidate:

    py -3 scripts/s4_build_field_module.py build \
      --out S4-FIELD-MODULE.zip

    py -3 scripts/s4_build_field_module.py install \
      --candidate m79-oom-guard-unified-RESEARCH.zip \
      --module S4-FIELD-MODULE.zip \
      --out M79-S4-UNIFIED-EXPERIMENT.zip

    py -3 scripts/s4_build_field_module.py verify-integrated \
      --zip M79-S4-UNIFIED-EXPERIMENT.zip

These are examples of packager commands; an actual GitHub
Actions run supplies the source SHA from the checkout.
CI also downloads the **original M79** artifact,
performs the actual installation, and uploads
ready-made module and complete unified experiment ZIPs.
Do not mix standalone DLLs from later branches into the
source-locked full candidate.

The complete integrated ZIP contains all original game
files **byte-for-byte unchanged** and new
measurement/s4_field/ Python scripts/README.
It includes S4-FIELD-INSTALL-ATTESTATION.json with
SHA256 for *EVERY* original game and S4 file, the exact
original nested candidate ZIP hash, original BUILD-INFO
identity, matched DXVK SHA, S4 module ZIP hash and
actual S4 Git commit. This closes the historical
M79 seven-unlisted-measurement-file digest gap at the
NEW integration layer without falsifying or overwriting
M's old BUILD-INFO or claiming it was originally complete.

Only the pinned, independently tested original M79
research candidate receives
source_locked_known_M79_candidate=true.
The S4 module's Python source itself is enumerated
and hashed in measurement/s4_field/S4-MODULE.json,
which is verified before running commands.

## Direct use after ONE genuine experimental game session

From the extracted unified experiment root, M79's
measurement/m79_collect_field.py and S4's new
measurement/s4_field/run.py reside together.

Collect the **existing** real M79 logs after closing
the game (no new launch script, no hidden Steam
environment inheritance and no replacement of
bridge.conf):

    py -3 measurement/s4_field/run.py capture \
      --game-root "D:\Steam\steamapps\common\Left 4 Dead 2" \
      --mode A --minutes 90 --out M79-A-original.zip

This invokes M's existing source-preserving
m79_collect_field.py as-is. Do not start a new test
just to use the command if an original ZIP already exists.

Independently review an existing original field archive,
and optionally an original Report.wer from the
same game session:

    py -3 measurement/s4_field/run.py postgame \
      --field-zip M79-A-original.zip \
      --wer Report.wer --out S4-M79-review

If PresentMon original display-tracked frame CSV and
explicit real empty→off→on scene markers exist, add:

    --original-presentmon PresentMon-original.csv
    --scenes scene-boundaries.json
    --game-pid 19304

The PID 19304 is a **historical** user game session
example only; replace it with the Client PID from
this exact original capture. The converter accepts
only true DisplayedTime/MsBetweenDisplayChange, never
MsBetweenPresents or a game FPS overlay. It preserves
raw-file SHA, display semantics, source process and
missing ETW tracking. If no original displayed-frame
CSV exists, P99 is unknown; no fabricated samples.

For the source-locked A/B/A-A/observer-on-off multi-run
adjudication with the required genuine game Host logs
and capture-provenance JSON:

    py -3 measurement/s4_field/run.py review-ab \
      --manifest evidence/m75-input-manifest.json \
      --out-json evidence/S4-independent-review.json \
      --out-md evidence/S4-independent-review.md

The one-command wrapper calls the independently
reviewed S4 M75 analyzer with Host execution
receipt/Reset and original PresentMon/source SHA
controls. It refuses to promote v3-vs-v4 optimizations
from M75's coarse Direct count, and refuses
nonidentical display-time metric semantics between
A/B trials.

## Acceptance contract for mandatory actual-game handoff

S4's completed independent CI is only **stage 1**.
Once a feature requires real gameplay verification,
S4 must deliver the following rather than
asking M to assemble research snippets:

1. A directly importable module or packaged binary,
   with exact file SHA/build/source version and
   default-OFF/zero-runtime-overhead boundary.
2. One combined package with *all* original and added
   files SHA-addressed. No additional independent
   game installs or launch scripts per subnode.
3. A single field capture entrypoint and one source-
   preserving diagnostic/measurement review path.
4. Clear outcome: executable synthetic parity, original
   game boot/hang proof and physically displayed P99
   remain separately graded, not inferred.

If the actual goal is to measure S1/S3 runtime
counters, that compiled collector must come
from the genuine same-source M/S3 runtime package.
S4 cannot add GPU instrumentation by copying
an offline Python observer into measurement/.

**Known live P0:** original M79 user AppHangB1 was
observed on another build and has no frozen Client
thread stack. This S4 module does not fix hangs.
Do not claim any L4D2 FPS benefit until M's exact
same-source experimental game test returns
original displayed-frame data and actual Host
executed receiver counts.

# S4 M79 — original seven-mode Host / patched DXVK research package audit

**Status:** independent inspection of genuine experimental CI artifacts;
not a new game test, FPS improvement or Client AppHang diagnosis.

## Two real artifacts, one matched source

- Real Windows x86 Client -> x64 Host -> custom DXVK CI:
  https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48927239469
  COMPLETED SUCCESS, actual tested source SHA
  ca34f220120cc8c730fb900c020c362e3fbebf08.
- Original M79-OOM-GUARD-EVIDENCE-48927239469, artifact
  #16595764791, original downloadable ZIP SHA256
  70051bca274944b4f3758b6f54d1a26b65b10bd7504d7aaa781609dd3cb94fce.
- Original M79-OOM-GUARD-S1-S4-RESEARCH-48927239469,
  artifact #16595614917, original downloadable ZIP SHA256
  7559fc0b5128460b4241fe88fe705b3affc2f0c64a01b215700ff9d18c2dcdf0.
- Inside it: m79-oom-guard-unified-RESEARCH.zip SHA256
  26a34f65bc7cb6bf472ac06dc6f48cc6acaf4a7ad687fe9d76710dab5647ed97.
- Bridge build ID ldb-pscs-c53-host+ed60326e4498096a.
  Real x64 custom DXVK DLL SHA256:
  d1aed7a43393bd7512347ad57b242bc7567d8e47168596a385dc224755b6afe5.
  Original seven-mode C66 evidence JSON SHA256:
  d9bf05299de962c1b543fe1077c15d04024ce410973f54c2f4ddf5e69fd40514.

The build and source differ from the **earlier user M79 AppHang trial**
(build b109a7ef61decedb). Do not assume the identical fault behavior
or reliability without separate game evidence.

## Genuine x86/x64 experimental correctness, not real-game FPS

| Actual mode | Executed Direct | Native Scalar | Host Reset |
|---|---:|---:|---:|
| ordinary-host | 0 | 8 | 1 |
| upload-v5 | 0 | 8 | 1 |
| merged-v5 | 0 | 8 | 1 |
| inplace-v5 | 0 | 8 | 1 |
| direct-draw-upload-v5 | 8 | 0 | 1 |
| texture-scalar-upload-v5 | 0 | 8 | 1 |
| texture-v4-upload-v5 | 8 | 0 | 1 |

Actual seven Host source logs, original x86/x64 process IDs and
unique session GUIDs, M75 shutdown route and Reset counters, M73
per-ACK execution proofs, M71 v3 versus M74 v4 distinct DXVK
receiver-consumed markers and eight full-frame pixels per mode
are independently checkable. Pixel parity and Reset are bounded
synthetic fixture facts. They are not L4D2 performance figures.

The authentic M79 overlay pins old custom DXVK 3.2.1 source
167f9de161a4f1b71a5e53f6202ac3d241952ae1, records original
source before/after SHA for dxvk_buffer.cpp / dxvk_image.cpp,
and introduces deterministic test-only exported injection helper
LdbDxvkM79ArmNextAllocationNullV1. The actual tested DLL contains
this export as well as native Draw v3, texture v4 and Upload v5.
Neither compilation nor the synthetic correctness tests establish
that the earlier Client AppHangB1 was fixed.

## S4 discovered exact seven-file packaging attestation gap

The shipped nested candidate is 20 files. BUILD-INFO.json still
declares milestone = M77, with only **nine payload files** in
files_sha256 and four known metadata sidecars. The seven new
assets outside that cryptographic file list are:

- measurement/analyze_s2_fr3_client_log.py
- measurement/audit_m78_s3_raw_host.py
- measurement/m75_presentmon_import.py
- measurement/m78_field_suite.py
- measurement/m79_collect_field.py
- measurement/IPC-3.0-M78-UNIFIED-ALL-NODES.md
- measurement/IPC-3.0-M79-RECOVERY-FIELD.md

Five are executable field-measurement Python scripts. Every
listed Bridge PE/DXVK SHA DOES match the original manifest,
and the original outer sidecars match their inner ZIP copies.
There is **no evidence the actual ZIP was tampered**.
The defect is the old M77 manifest was not expanded after
M79 added additional field tools.

An original-artifact mutation control changes an unlisted
Python script identically inside and outside the ZIP.
The old BUILD-INFO file SHA list STILL passes while
the script has changed; the S4 auditor MUST therefore
return full_package_source_integrity_attested=false.
This is a concrete provenance blind spot, not a graphic
correctness issue.

## Recommended M-owned offline fix

Do not trigger extra game testing or rebuild DXVK to fix
a metadata omission. After ALL measurement source files
are copied into the final staging tree, compute an M79
versioned content-addressed manifest covering every
measurement/*.py and *.md. Include exact source SHA, CI run,
matched bridge build, actual DXVK upstream and DLL SHA.
BUILD-INFO cannot hash itself recursively: keep the
metadata and signature as a separate named sidecar and
verify exact outer/inner consistency. Mark the new package
milestone M79; retain original M77 artifacts as history.
Only then may S4 mark full payload integrity as complete.

The central engineering direction now selects official
DXVK v2.6.1 SHA 2b1a284f8453baa2bd193709b67e5183074c74ba
for **future** receiver research (main 654e9935).
The original M79 candidate still uses customized 3.2.1:
do not mix binaries or relabel the old OOM/Client-hang
tests as results for unbuilt custom 2.6.1.

## S4 implementation

scripts/s4_m79_original_package_audit.py independently consumes
two original real GitHub artifacts, checks raw Host receipt/Reset/pixels,
source SHA, PE architecture, DXVK exports, all listed hashes,
outer-versus-inner copies, and explicitly reports each omitted
measurement file with its OBSERVED SHA. These observed values are
not misrepresented as original BUILD-INFO claims.

tests/test_s4_m79_original_package_audit.py exercises true original
source ZIPs and adversarial byte edits (not synthetic FPS).
.github/workflows/ipc-3-s4-m79-package-audit.yml cheaply
re-downloads the authentic source/package artifacts, no
graphics rebuild or gameplay launch.

**S4 original-artifact re-audit CI accepted:** [#48939617444](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939617444) SUCCESS. Both real GitHub artifact archives were re-downloaded and their unchanged original files audited. 15 tests (one original acceptance and fourteen altered-content controls) passed; result artifact #16601508955 contains s4-m79-real-raw-source-and-payload-audit.json. Its original flags distinguish verified binary hash subset = true from full package integrity = false. No custom DXVK rebuild or game execution occurred in S4.

**No actual game P99, long-frame rate, freeze-free reliability or
stable-release permission has been obtained by this review.**

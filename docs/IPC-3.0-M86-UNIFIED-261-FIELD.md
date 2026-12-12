# M86 · one matched official DXVK 2.6.1 game research candidate

**No automatic release; no user-game FPS claim; no mixing with S2 FR6/M79
3.2.1 binaries.** The M85 genuinely executed Windows x86 Client → x64
Host → official 2.6.1 DXVK acceptance run is
[48951557906](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48951557906)
at source SHA `a2b40a0efcf0127f4c7856bdf2752d74986e1385`.
It used the unchanged accepted S3 DLL, SHA256
`21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86`.

M86 packages **only those exact already-passed binaries**. It hard-fails
unless the eight pixel hashes, the post-execution M85 v4/v5 4+4 counts,
M75 one-device/no-duplicate UID, Reset, real C62/v5 upload, S3 collector
and 16 Shader constants / eight Direct Draw receipts all agree. Three
synthetic x86/x64 modes were executed in the same paired CI, but the
game has not yet run this binary combination.

## Single in-game package

Install the entire `bin/` four-binary set as a **matched replacement**,
with a complete backup and no game/Host process running. Do not mix an
existing DXVK or Host binary. The default `bridge.conf` is experimental
profile **A** (NativeScalar). Under `measurement/configs/` are full
config files for **A**, **C** (texture v4 Direct), **C-Shader-v5**, and
**C-Shader-v5-evidence**. Replace the whole
`bin/.l4d2bridge/bridge.conf` rather than relying on Steam environment
inheritance; completely restart game and Host after every change.

The evidence profile enables bounded source-origin S3 V8/V9 and exact
M85 v3/v4/v5 Host attribution. Do NOT use that profile for timing;
use the regular three profiles with diagnostic API Wait and per-Draw text
logs OFF, and independently capture actual **presented** frame times.
A single game session can capture empty → horde light OFF → ON and
screen/compatibility health. Quantitative performance evidence needs
proper paired A/C/V5 repeats, same map, driver, resolution and models,
and S4's actual sample/provenance checks. A game hang is separately
recorded under Issue #20, not hidden or explained away.

M86's `M86-FULL-PAYLOAD.json` covers **all included files and scripts**
with SHA256; `--verify` refuses additions, deletions and corruption.
The reviewed binary source is immutable and recoverable from the original
CI artifact. Original S2 **FR3** is built into x86 Client and remains
default off. S2 **FR6** was independently verified against OLD modified
DXVK 3.2.1; it is not in this package and must not be swapped into it.

No L4D2 proprietary game-engine source is placed in the repository.

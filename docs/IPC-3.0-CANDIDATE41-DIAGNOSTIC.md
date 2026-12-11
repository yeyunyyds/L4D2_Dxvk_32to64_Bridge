# Candidate 41 — separately identified, opt-in C39 diagnostic package

**Status:** CI build-gated diagnostic proposal. Not a release, not on main, no change to default package. The C39 observer never suppresses a command. This file is written before game validation; only the workflow can establish successful compilation and packaging.

## Completed baseline CI evidence

- [Candidate 14 native x86 Client/x64 Host and startup/IPC cross-process compile](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48696746974): completed success; x86 Client diagnostic code was compiled in that non-publishing build, but the `CL` inherited compiler definition had not been independently verified in a compile receipt.
- [C39/C40 portable Win/Linux contracts](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48697135941): both completed success.
- [Native matched experimental package](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48696507132): completed success for default-off C39.

## C41 experimental build separation

`scripts/prepare_pscs_c41_diagnostic.py` runs **after** the existing frozen native receipt and rejects any release/validated source. It creates a separately namespaced build identity `ldb-pscs-c41diag+<hash>` that includes the original protocol source digest, diagnostic definition and architecture roles. All three Client/Host binaries receive that same build identity. The underlying wire/protocol hash is unchanged because no transport record changes.

Only the x86 **Client** receives `-Dcpp_args=/DLDB_PSCS_C39_DRY_RUN=1` at Meson setup. Both x86/x64 Hosts remain default-off. The package checker rejects a diagnostic build unless `compile_commands.json` proves that the actual Client `d3d9_device.cpp` was compiled with that definition and no Host source received it. Every binary must still contain the distinct diagnostic build ID and the package has three matched PE-role checked hashes. No cross-mixing with any normal package is allowed. The standard package workflow does not call C41 preparation and continues to compile without the flag.

The new workflow packages its output as an isolated **CI artifact only**, not a GitHub Release or main promotion. Both its file paths and BUILD-INFO label it diagnostic and not game tested. Its release build/manifest must pass before anyone installs it.

## Faster, bounded C39 evidence

C39 now logs an early first cumulative snapshot after 65,536 successful/failed native attempts, followed by a checkpoint on every 262,144 attempts. This is only compiled into the explicitly diagnostic Client. A single short high-load session can produce at least two snapshots without many minutes of idle time; exact duration depends on game activity. Do not infer elapsed time from command counts. Per-call logging is still disabled. The normal build performs no C39 observation.

When a diagnostic package **successfully builds**, a minimal optional in-game capture is: install all three files from the **same diagnostic ZIP**, keep default game/config settings, run a single repeated scene for a few seconds or as required for two `LDB C39 native dry-run` lines, exit, and analyze only the corresponding single Client session log:

```powershell
python scripts/analyze_c39_dry_run.py "<Client log file>" > c40-readout.json
```

This readout counts syntactic potential rewrites only. Even `all_responses=0` is not an authorization to suppress setters. There is no FPS claim, pixel equivalence proof, or VAC safety guarantee. Keep the existing matched standard package backed up and restore **all** binaries together when finished; never replace just the Client DLL.

## C42 decision

Use real C39 samples and the existing NVIDIA equal-value optimization first. Do not build a new last-write-wins sender based solely on synthetic state traces. StateBlock, local-only GetRenderState, required HRESULTs, generic/upload barriers and Host ownership remain gating constraints.

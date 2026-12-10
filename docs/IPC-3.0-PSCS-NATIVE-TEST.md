# PSCS native lifecycle test-only build

**Unstable engineering experiment, not v1.3.8, not a production upgrade.**
Compared to the frozen compatible PSCS checkpoint, this native build bypasses
the Command object and old body serializer for eight selected D3D9 APIs, including
draws and shader binds. All other commands use the original Bridge API and
ordered transport compatibility fallback. The original 32-bit Client / 64-bit
Host architecture, resident x64 DXVK backend, lease ownership and memory-isolation
goal are preserved by design, but must be verified in an actual game session.

## Proven before packaging

Candidate 15 CI [48519260154](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48519260154):
468 cross-process regression pairs, 32 startup order/architecture pairs, exact
x86 Client and x64 Host Release compilation pass. Standalone paired scalar
results versus the PSCS compatibility layer: state C1/C8/C32
1.535/1.064/0.972; mixed 1.520/1.153/1.054.
These are *synthetic process fixture* throughput ratios, not measured game FPS
or x86 virtual address space. High-gear results fluctuate; no claimed general
C32 improvement. Compilation alone does not prove the D3D9 resource lifetime
and presentation path work in a real L4D2 session.

## Preparation and rollback

1. Use a local/offline test environment, not VAC-protected multiplayer; no
   anti-cheat safety guarantee. Exit L4D2 and any Bridge Host processes.
2. Back up the existing *matched* trio and logs. Verify ZIP SHA256 against
   SHA256SUMS.txt and ensure the exact same build ID in BUILD-INFO.json and
   Client/Host logs.
3. Replace only `bin/dxvk_d3d9.dll`,
   `bin/.l4d2bridge/L4D2Bridge64.exe`, and
   `bin/.l4d2bridge/L4D2Bridge32.exe` using one package. Do not install one
   process binary without the others. No automatic installer is supplied.
4. Preserve the existing external DXVK backend, plugins, game files, settings,
   config and retention files. Do not overwrite ReShade or L4N plugins.
5. To roll back, exit both processes and restore the saved three files.

## Test order and required observations

Start with no unusual model mods: launch → map load → movement, look/flashlight
→ one map change → clean game exit. Only then test the high-model pressure scene
and flashlight while comparing against the exact v1.3.7 setup and against the
PSCS compatibility fallback. Use the same resolution, graphics settings, mods
and `batch=8`. Repeat comparable captures at least three times; collect
FPS, mean and p95/p99 frametimes, Client/Host CPU, free x86 VA and largest
contiguous free region where available. Preserve logs *before* and after exit
if possible. Specifically verify DrawPrimitive/DrawIndexedPrimitive, shader
bindings, SetIndices, SetStreamSource and generic/lease fallbacks. Capture
startup build identities, any host/device reset errors, latency and all crashes.

**Stop criterion:** any black screen, renderer freeze, silent missing draw
submission, corrupted resources, mismatched build, material regression or new
startup/exit failure. Restore the matched original trio and retain logs and
reproduction steps. Treat the earlier 1×1 DXT1 allocation failure and necola.dll
shutdown execute fault as unresolved observations, not proven PSCS regressions.

Do not promote to main/v1.3.8, do not label performance improvement, and do not
claim VAC safety without separate validation.

# M83 first active M engineering integration (official DXVK 2.6.1)

M83 is **not** another independent S1 or S3 renderer change. It actually
pairs the unchanged, SHA-pinned real M81 x86 Client + x64 Host, proven by
Windows run #48939972635, with **S3 run #48945973723** single official
DXVK 2.6.1 DLL. The exact S3 build contains S1 v3/v4/Shader-v5, C62
buffer Upload-v5, M79 one-shot OOM recovery and S3 V8/V9 observer exports.

## Phase A: paired engineering gate

Three actual Client->Host->DXVK sessions use one matched set of source
binaries (no change of DXVK between modes). Profile A uses C62 v5 uploads
and Host NativeScalar Draws. Profile C uses the same C62 v5 upload and
texture-v4 Direct Draws. Profile C+Shader-v5 adds inline x86 float4 and
DXVK v5 Shader Direct Draw. All enable an actual nonnull programmable
PixelShader textured test; full framebuffer parity must hold through a
genuine Reset, along with route exclusivity, C62 upload receipts and
exactly 16 direct Shader constant records / eight v5 Draws. All underlying
environment feature toggles are set OFF and config must override them.

Inputs are downloaded from original passed GitHub Actions runs and
verified against independent SHA256s, PE machine architecture and
versioned S3 source/capability manifest. This is not a game FPS test.
Verbose M73 logging is for diagnostic correctness only.

## Phase B: M-owned Host collector wiring

The S3 ready-to-import `s3_host_collector.lib` from the same S3 ZIP has
not yet been linked into M's x64 Host. The collector's original native
D3D9 test uses `d3d9.dll`; M's actual Host loads a file named
`d3d9vk_x64.dll`. This filename difference requires an explicit
source-locked M-owned adapter update before Host Attach succeeds; never
just claim S3 stats when only DLL exports load.

M must then arrange before-load observer config, Attach to its live
HMODULE/session/epoch, Rebase only after successful Reset, bounded Emit
at quiescent points and Close before FreeLibrary. Do not log per Draw,
hold locks, change GPU staging/fence thresholds, or enable by default.

## Phase C: actual game

Only after paired-process acceptance and M-owned Host telemetry can
M prepare ONE same-package L4D2 field test, toggled through bridge.conf.
Include S2 read-only Client stats and S4 original PresentMon/host-identity
tools. No game-performance claim until actual displayed-frame P99 and
the flashlight high-pressure A/B evidence exist.

M79 Client AppHangB1 remains independently recorded in Issue #20;
no game source or proprietary implementation is in the repository.

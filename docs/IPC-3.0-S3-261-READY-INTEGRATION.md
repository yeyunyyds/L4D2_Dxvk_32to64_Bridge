# LDB S3 · DXVK v2.6.1 complete integration module (x64 Host)

**STATUS:** isolated research / default OFF. This is a *ready-to-import
module*, not a claim that it is enabled in the released LDB build.
A single CI-produced artifact supplies the **same exact official
v2.6.1 custom DXVK x64 DLL** containing S1 v3/v4/v5/C62/M79
AND S3 V8 staging + V9 UP observer, a real linkable x64
`s3_host_collector.lib`, all four required Host headers,
the exact source/capability manifests, the full native-D3D9
same-process graph verdict, and this README.

## What M needs to import (no S1/Client rewrite)

1. Copy `d3d9.dll` to the existing **x64 Host-only DXVK
   module location** of one M-controlled same-package field build.
   Do not put it in the x86 game process or mix it with a previously
   built Client/Host or an older DXVK (historical 3.x) DLL.
   S1 v3/v4/v5/C62 and M79 behavior is built into this same DLL.
   The normal D3D9 scalar fallback is retained.
2. Place `s3_host_collector.lib` and the four `.h` files in
   Host's normal C++17 x64 build inputs. Add the library to MSVC's
   existing Host linker arguments; **no new source-side IPC
   opcodes, gameserver modules or DirectX imports**.
3. **BEFORE loading d3d9.dll**, if the existing M `bridge.conf`
   experiment switch has been explicitly set to opt in, set both
   `LDB_S3_DXVK261_OBSERVER=1` and
   `LDB_S3_DXVK261_UPDRAW=1` in the **x64 Host process
   environment**. Unset them in the default case. Do not edit the
   game's environment, DXVK allocator limits or VP flags.
   These toggles are read once on first D3D9 access. Changing
   config during a running DXVK session requires the normal
   new-process test/restart. S3 does **not** silently invent or
   change M's `bridge.conf` parser.
4. After M obtains the already loaded x64 `HMODULE d3d9`
   and its own correct Host session ID, and before starting an
   observed scene, call **`ldb_s3_host261::Attach`** with that
   HMODULE, session ID, current device epoch and the exact
   **`s1-c62.json.files["d3d9_device.cpp"].after`** SHA
   plus **`s3-integrated-identity.json.m79_manifest_sha256`**
   from *this same package*. The module fails closed on a
   wrong loaded library name, missing exports, wrong identity
   schema, source SHA, capability set or detached Host state.
   Do not treat telemetry failure as rendering failure.
5. At one **actual Host quiescent point** after ordinary route
   and native receiver work for the chosen session/scene, call
   `ldb_s3_host261::Emit`, passing a callback to the
   **existing Host log stream**. It emits one bounded JSONL
   record with original effective DISCARD calls/descriptor
   bytes, actual staging upload requests/requested bytes,
   original buffer/texture Wait checks, original fence wait
   calls/QPC and separate original UP draw/vertex/index logical
   requested bytes. It also emits loaded-upstream/C62/M79
   identities, Host PID/session and device epoch. The caller
   handles log file path and flush/lifetime; the module does
   no file IO and no per-Draw event logging.
6. On an actual successful D3D9 Reset, emit the old epoch
   **before** module resources are recycled, then call
   `ldb_s3_host261::Rebase(session,new_epoch)` only after
   Reset succeeds. It rejects repeated/non-monotonic epochs
   and stale old-epoch Capture requests. Call
   `ldb_s3_host261::Close` **before** M unloads DXVK.
   Never call the old function pointers after FreeLibrary.

### Minimal explicit call-site pattern (adapt to M's existing logger)

```cpp
#include "s3_dxvk261_host_collector.h"
static ldb_s3_host261::Session s3;
// existing Host config, before DXVK LoadLibrary:
if (bridgeConfig.s3Dxvk261Telemetry) {
  SetEnvironmentVariableA("LDB_S3_DXVK261_OBSERVER","1");
  SetEnvironmentVariableA("LDB_S3_DXVK261_UPDRAW","1");
}
// after the already loaded matching x64 DXVK DLL is acquired:
auto status = ldb_s3_host261::Attach(
    &s3, loadedDxvkD3D9, hostSessionId, deviceEpoch,
    exactC62SourceShaFromThisPackage,
    exactM79ManifestShaFromThisPackage);
if (status != ldb_s3_host261::Result::Ok) {
  // Log a single diagnostic status and continue the original game path.
}
// end of a quiescent scene, NOT inside the Draw hot path:
ldb_s3_host261::Emit(&s3, deviceEpoch,
   [](void* context,const char* text,size_t n) {
     static_cast<ExistingHostLogger*>(context)->write(text,n);
   }, &existingLogger);
// after a successful actual DXVK device Reset:
ldb_s3_host261::Rebase(&s3, ++deviceEpoch);
// before the real DXVK DLL is unloaded:
ldb_s3_host261::Close(&s3);
```

This is an x64 **Host connection contract**, not a claim that
M's specific `bridge.conf` field or logger name already exists.
Use M's exact existing settings parser and log callback when
inserting the small hook. No S3 code should own Host plugins,
Steam launch, M's test-package lifecycle or game windowing.

## Versioned and complete source graph

Original upstream must be **exact**
`doitsujin/dxvk@2b1a284f8453baa2bd193709b67e5183074c74ba`
(official v2.6.1).

The build workflow applies each independently source-locked
component to the *same* disposable public tree in this order:

```text
S1 C45 → C48 → C50 → C51
      → S1 texture v4 → S1 shader v5
      → S1 C62 typed dynamic VB/IB upload v5
      → S1 M79 one-shot OOM guard
      → S3 V8 global staging/texture + original DISCARD
      → S3 V9 original bound per-Draw UP copy
      → S3 final versioned combined identity export
      → ONE x64 MSVC d3d9.dll
```

S3 V8's default pristine-only source check remains in place
for isolated use. The composed option requires both **true**
S1 C62/M79 source manifests and checks the **entire SHA256**
of the actual C62-transformed `d3d9_device.cpp` before making
any instrumentation changes. M79 build inputs are also checked
from their source manifest; no partial or stale S1 receiver
is silently accepted.

The versioned export
`LdbDxvkS3Integrated261IdentityV1` includes the exact
official upstream, S1 C62 whole-source SHA256, M79 manifest
SHA256 and all seven S1/S3 capabilities. The independent
V8/V9 snapshots remain additive and **default OFF**.
The Host static collector checks exact x64 HMODULE and
function ownership, identity/version/source, the same
process's opt-in state and monotonic epoch before accepting.
There is no user-game source code, no x86 wire struct,
no PSCS queue changes and no S1 v3/v4/v5 ABI edits.

## Actual acceptance gates and limits

**One GitHub Actions workflow**
`.github/workflows/ipc-3-s3-261-integrated-real.yml`
builds a real source-matched DLL, then reuses the full S1
same-DLL tests: x64 custom v3/v4/v5/C62 graphics, original
128×128 full pixel parity, non-null textures, Shader constants,
StateBlock, Reset, typed VB/IB uploads, M79 controlled OOM
and genuine whole-batch malformed rejects. The same DLL is
then tested by **five fresh original public D3D9 processes**
with S3 V8/V9 counters, HWVP/SWVP, direct/backed mapping,
observer ON/OFF and exact pixel matching.

The Host adapter is compiled by actual MSVC into a linkable
`s3_host_collector.lib` and linked into this real test.
It additionally checks negative bad C62 SHA and wrong DLL,
one matching loaded actual DXVK module, per-session bounded
JSONL emission, default-off silence, Reset epoch rebasing
and stale epoch rejection. A failure blocks the final ZIP.

**No validated performance claim.** Neither this software
Vulkan suite nor a linked Host C++ module by itself proves
M's x86 Client→Host receipt is using the custom v5 path or
that game displayed-frame P99, high-pressure flashlight FPS
or Client AppHangB1 improved. M still owns one same-package
x86 Host integration and S4 independent field P99. Never
increase staging in-flight guards, bypass GPU fences, force
SWVP/HWVP or enable diagnostic defaults based on this proof.

## Package artifact contents

```text
s3-dxvk261-ready-integration.zip
  d3d9.dll                      exact matching compiled S1+S3 x64 DLL
  s3_host_collector.lib         linkable x64 Host integration code
  s3_dxvk261_host_collector.h   M-facing API
  s3_dxvk261_global_staging.h   shared snapshot ABI V8
  s3_dxvk261_per_draw_up.h      shared snapshot ABI V9
  s3_dxvk261_integration_contract.h  version/capability identity ABI
  s1-c62.json, s1-m79.json     original S1 source attestations
  s3-integrated-v8.json, s3-integrated-v9.json
  s3-integrated-identity.json
  s3-integrated-dll-hash.json
  s3-integrated-real.json
  README.md
```

**If this exact workflow is not green, do not present the ZIP
as accepted or put its DLL into a game package.** Retain the
draft branch and fail closed on all schema/source/pixel checks.

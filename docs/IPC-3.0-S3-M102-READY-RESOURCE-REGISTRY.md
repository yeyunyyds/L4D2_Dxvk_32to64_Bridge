# S3 M102 — Persistent Host/DXVK resource registry (3.0.1)

**Status:** experimental x64 C++17 linkable research module, not installed in a live game or custom DXVK. Central [#29 M100–M106](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7660212460), S3 [#23 M102](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/23#issuecomment-7660343747).

## Locked original M100 ABI

This branch is a direct child of M100 PR #66 and deliberately keeps **M100 contract v1 unchanged**. The only approved wire representation is `ldb_m100::ResourceToken`:

```
uint32 slot, uint32 generation, uint32 deviceEpoch, uint16 kind, uint16 reserved=0
```

- M100 original `m100_contract.h` SHA256: `1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`.
- M100 golden bytes SHA256: `fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a`.
- Official DXVK source remains v2.6.1 `2b1a284f8453baa2bd193709b67e5183074c74ba`. No ABI v2 and no new runtime lane introduced.

## Directly integrable native files

- `experiments/ipc-3.0/direct-span/m102_registry.h`: public C++17 `Registry`, `Pin`, `Refs`, `Status`, counters.
- `experiments/ipc-3.0/direct-span/m102_registry.cpp`: native x64 implementation; Windows MSVC builds a **real static .lib**; Linux GCC builds an .a for independent tests.
- `experiments/ipc-3.0/direct-span/m102_fixture.cpp`: original exact M100 304-byte golden, real decoded VB/IB/Texture binding lookups and fake x64 COM-ref callbacks, adversarial lifetime/Reset/wrap/churn fixture. *Fake reference-counted test objects are not the game's native COM objects or renderer.*
- `.github/workflows/ipc-3-s3-m102-registry.yml`: original locked M100 ABI + native x64 MSVC / Linux GCC static library link and execution. Published Windows artifact includes the library, current source and M100 header/manifest.

**Host owned ordered lifecycle** (single ordered original PSCS control stream, no second unordered queue):

```cpp
ldb_m102::Registry registry(/*epoch=*/2, {actualCOMAddRef, actualCOMRelease});
ldb_m100::ResourceToken realToken = /* trusted original Host create receipt */;
// same token x86 Client uses; contains NO pointer
auto rc = registry.registerExact(realToken, actualHostX64ComResource);
// later original ordered Replace: registerExact(same slot, strictly greater generation, new object)
// later original ordered Destroy: unregisterExact(current token)
// Reset only AFTER Host borrowed blocks + resource pins drained: reset(nextEpoch)
// DeviceLoss invalidates all future lookups immediately: deviceLost()
// Process shutdown: shutdown()
```

**S1 single receiver-side preflight and apply**:

```cpp
// AFTER the M100 receiver decoded and fully checked the entire block once
// and BEFORE any renderer state mutation. On any failure reject entire block.
ldb_m102::Pin vb;
if (registry.acquire(parsedVertexToken, vb) != ldb_m102::Status::Ok)
  return ldb_m100::Delivery::PreflightRejectedNoEffects;
// Repeat for distinct referenced VB/IB/Texture tokens, hold all pins.
// Pin::get() gives x64-only original resource; never persist it in IPC.
// Only after all required tokens are pinned and entire block validated:
// apply original renderer operations; keep every Pin until synchronous
// DXVK consumption completion, then let RAII release all pins.
// Partial apply is NOT safely retryable; stop/poison, never replay.
```

**Invariants and failure boundaries:**

1. Registry owns exactly one AddRef reference per registered real x64 resource; Pin holds its owner object without changing the public v1 token. Unregister/Replace invalidates new lookups immediately but preserves objects held by in-flight Pins until their **last** release. COM Release callback executes outside the registry mutex on normal retirement.
2. Epoch mismatch, wrong kind, retired slot, stale or aliased generation, zero slot/gen, invalid reserved, and missing object fail closed. A slot keeps generation high-water after unregister; UINT32_MAX generation cannot wrap within the same device epoch. Reset requires a strictly greater epoch and all resource pins drained. Epoch wrap fails closed.
3. Device loss/shutdown invalidates the table; previously acquired Pins outlive Registry itself safely. S1 must drop Pins on success/failure and treat partial apply as no-replay.
4. No shared-memory COM pointer, no Host snapshot per block, no per-block rebuild. Lookup still uses a Host-local mutex and hash table: **this is a testable mechanism, not a claim of net CPU gain**.
5. This is **not** production Host hookup or in-process DXVK integration: M105 still must call ordered create/destroy hooks on genuine x64 objects, pair borrowed span lease with final synchronous receiver completion, verify actual Win32 shared-memory acquire/release CAS, check real pixels and time all stages. M102 alone neither handles the full M100 decode nor proves real GPU behavior. COM callback functions must be noexcept and never reenter this Registry.
6. Registration/lookup/replacement/destruction, their COM AddRef/Release, mutex contention, retained resources, and failure cleanup belong in **all-chain** costs. No unmeasured cost is zero. No new game package, no modification to frozen M90/M99/stable.

## Reproduction (CI or local)

Linux:
```sh
g++ -std=c++17 -O2 -pthread -Wall -Wextra -Werror -pedantic -c experiments/ipc-3.0/direct-span/m102_registry.cpp -o m102_registry.o
ar rcs m102_registry.a m102_registry.o
g++ -std=c++17 -O2 -pthread -Wall -Wextra -Werror -pedantic experiments/ipc-3.0/direct-span/m102_fixture.cpp m102_registry.a -o m102_fixture
./m102_fixture experiments/ipc-3.0/direct-span/m100-golden.hex
```

Windows x64: MSVC `cl /EHsc /std:c++17 /W4 /WX` compile `m102_registry.cpp` to an object, `lib /OUT:m102_registry.lib m102_registry.obj`, link `m102_fixture.cpp` with `m102_registry.lib`, then run against the same M100 golden. See CI for exact shell.

The fixture reports `M102_OFFLINE_CHURN` with four separate approximate per-call costs (`register_ns`, `acquire_ns`, `pin_release_ns`, `unregister_ns`) across 20,000 same-slot generation-churn cycles, plus a threaded replace/resolve test. Wall-clock sampling overhead is included; these are CPU-only fixture values and must NOT be extrapolated to game frame time. The exact stages and batch-size effects remain S4/M105 measurement work.

**M handoff:** copy/import **the complete M102 .h, .cpp and matching MSVC-built .lib together with the already approved M100 header** into the M105 research build, install ordered real Host create/destroy events, and give S1 a single `Registry&` while the borrowed span is valid. Do not mix against a different header SHA or patch M100 wire silently. No user game test requested by S3.

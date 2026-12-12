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

## M105 3.0.1 follow-up: registration-time static identity vs dynamic consumer checks

In response to [central S3 task 7661257082](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/23#issuecomment-7661257082), this branch adds **opt-in**, header-only `m102_verified_device.h`, layered over the **same original** `Registry` and M100 token, with no new shared-wire fields and no duplicated per-block resource map. M105's existing `M102DeviceBinding` adapter currently checks `DeviceKey(sessionNonce,streamId,deviceEpoch,hostDeviceId)` but passes all `registerExact/acquire` calls into a single-epoch registry: a wrong-device key must fail at the wrapper/adapter boundary, because a bare M100 token has no hostDeviceId.

`VerifiedDeviceRegistry` binds immutable `HostDeviceIdentity` (same field order/meaning as M105 `DeviceKey`) and only exposes:
- `registerVerified(presentedKey,token,realCOM,staticVerifier,ctx)`: Host-owned trusted ordered Create/Replace only. A required, `noexcept` platform callback independently verifies genuine native **resource class and canonical owning COM device** against the Host's verified identity; missing/false callback rejects registration. Validation is **once per registration/replacement**, not every Draw. The callback is required for this checked variant; no unchecked registration entry leaks through it.
- `retire(presentedKey,token)`: an ordered destroy; old generation remains stale, true in-flight `Pin` remains live until release.
- `acquire(presentedKey,token,out,optionalDynamic,ctx)`: read-only; verifies exact Host session/stream/epoch/device key, resource token epoch/type/generation via the ORIGINAL registry and handles optional dynamic device-loss status. **Does not repeat static QI/GetDevice in the wrapper.** No setter or Draw in preflight. 
- `reset(oldKey,nextKey)`: only same session/stream/hostDeviceId, strictly greater epoch after all Pins drained; wrong identity or pinned lifecycle fails closed. `deviceLost/shutdown` invalidate future resolves.
- `VerifiedCounters` separately records registration-time static checks/rejections, dynamic checks/rejections, wrong-key refusals. Original registry still reports pin/resolve/create/retire counts. Thus M/S4 can report amortization in stable vs frequent-rebinding scenes without hiding validation cost.

**Critical no-go boundaries**: (1) The supplied `staticVerifier` in the synthetic fixture checks fake object tags; this is NOT a proof that the actual M Host now queries `QueryInterface/GetDevice` correctly. M must implement a real trusted x64 COM static checker, and S1/M must agree on which checks are immutable and which still need per-consume validation. (2) It does **not** remove any S1 existing DXVK QI or public setter; only once M imports this variant and corroborates identity and all native pixel/UID/error gates can S1 compare the two receive paths. (3) A CPU `Pin` surviving synchronous DXVK consume is NOT a GPU completion fence; DXVK retains its own GPU-safe resources separately. (4) The existing M105 `M102DeviceBinding` and its opaque callback cookie API are owned by M; S3 provides this switchable **C++ Host-local** checker and does not silently replace shared M105 callbacks. (5) Wrong-device at same epoch must be rejected even if slot/gen/kind match. Original unverified Registry remains as the control, and must not be confused with the new verified path when assigning performance differences.

New original native fixture verifies same-epoch wrong device, wrong resource type, static check called only on register/replace, 20 repeat consumer resolves without any static recheck, one dynamic refusal, in-flight replacement, Reset Busy and drain, deviceLoss and reference-count balance. The CI is still original Windows x64 MSVC and Linux GCC, using the M100 source-locked golden.

### Cost-comparison extension (source-only)

`m102_fixture.cpp` now prints `M102_VERIFIED_CPU_ONLY` for the **same** real compiled x64 native fixture object on old unchecked Registry versus optional checked `VerifiedDeviceRegistry`: 15,000 static-device repeated acquires and 3,000 successive generation-changing replacements with acquires. The checked path performs **one** static callback at initial registration, none during 15,000 repeated acquires, then exactly 3,000 more on replacements; dynamic checks and object lifetimes remain covered by adversarial tests. The output reports each arm's steady and churn nanoseconds, including timer and test harness overhead. This is not order-balanced production data, not whole Host/DXVK CPU, and is not a justification to bypass S1's current per-consume QI before M verifies actual canonical device semantics. More robust A/B ordering and M105 native whole-chain accounting remain separate gates.

## 3.0.1 M105 real COM resource lifecycle extension

The M102 optional DeviceKey-bound static registration verifier now has a **genuine Windows D3D9 COM canonical GetDevice** implementation and a source-locked, directly linkable **M105 ResourceApi** adapter. See [M102→M105 production resource handoff](IPC-3.0-S3-M102-M105-PRODUCTION-RESOURCE-HANDOFF.md) for the original M100/M105 SHA locks, whole-slot Pin cookie safety, actual MSVC x64 D3D9 VB/IB/Texture + two-device identity positive tests and the mandatory real-game Host/DXVK integration gates. This is an opt-in research candidate only, not a demonstrated game speedup. Original Registry remains unchanged as the control.

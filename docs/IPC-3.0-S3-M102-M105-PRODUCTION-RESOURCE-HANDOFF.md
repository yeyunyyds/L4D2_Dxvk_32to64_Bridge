# S3 M102 → M105: real Host D3D9 resource identity and lifecycle handoff

**Status: isolated experiment, DEFAULT OFF.** This handoff extends S3 [PR #67](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/67) against the unchanged M-owned [M105 PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72) Host-local ResourceApi. No M90/M99/stable files, official DXVK binary or released runtime changed.

## Source locking and direct M105 import

- M100 wire header SHA256 **1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff** and original 304-byte golden **fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a** are immutable.
- M105 original Host-local interface **m105_integration_seam.h** SHA256 **1b9f5b076ff465a8b5cb1852fd7d1c244b14f043c7f88a5654d109705e0822a0**, pinned at M source commit **0d607741bf1236cde19b5a701b25029ecfa44776**. Its identity is checked in Windows/Linux native CI.
- The code is **m102_registry.h/.cpp** (unchanged persistent registry), **m102_verified_device.h** (device-key-bound optional wrapper), **m102_d3d9_attestation.h** (genuine Win64 D3D9 COM class and canonical GetDevice identity attestation, only on ordered CREATE/REPLACE) and **m102_m105_verified_adapter.h** (the unchanged M105 ResourceApi callback signatures).
- A new compiled Windows x64 **m102_registry.lib** can be linked with the original M100/M105 headers and S3 optional headers. The test build stages **one physical M100 header**, because two copies of the same #pragma-once header in different physical paths cause C++ double definitions even when both hashes are identical. The build never modifies either source header.
- Original game PSCS UploadPool, StreamWriter/Reader, UID-authority receipt, credit/reply/Reset barriers and normal Host device registration remain strictly **M-owned**. S3 does not invent a new queue, UID, or wire field.

## Host adapter use

~~~cpp
using namespace ldb_m102;
const ldb_m105::DeviceKey dev = /* Host's trusted live device identity */;
HostDeviceIdentity key = fromM105(dev);
VerifiedDeviceRegistry registry(key,{actualComAddRef,actualComRelease});
D3D9StaticIdentityContext staticContext{key,actualHostD3D9Device};

M105VerifiedBinding binding{};
binding.identity = dev;
binding.verified = &registry;
binding.staticVerifier = &verifyD3D9StaticIdentity;
binding.staticContext = &staticContext;
binding.originalUid = /* ORIGINAL PSCS lease-bound UID-authority callback */;
binding.uidContext = /* original Host source-UID receipt */;
ldb_m105::ResourceApi resourceApi = m105VerifiedResourceApi(&binding);
~~~

Host performs the resource creation/replacement/retirement only in the **existing ordered original control stream**. M105 V2 receiver obtains **one** pin for each referenced token in the same original borrowed span. On partial decode/UID/DeviceKey/resource failure, the receiver must reject the entire block **without any renderer state change**. Once a block has begun applying, error must poison and **never replay** scalar operations. The receiver releases every Pin after synchronous consumption. The borrowed original PSCS upload lease and ACK are returned only under M105 original-queue completion discipline.

### Identity, Reset and GPU ownership

1. Each VerifiedDeviceRegistry instance belongs to **one** Host (sessionNonce,streamId,deviceEpoch,hostDeviceId). Wrong device at the *same* epoch fails. The M100 token itself contains no hostDeviceId and must never be treated as independent proof of it.
2. At Host registration/replacement, the real Win64 static verifier calls QueryInterface for the exact VertexBuffer, IndexBuffer or Texture2D COM interface, obtains its owning device through GetDevice, and compares canonical IID_IUnknown identity with the **trusted Host-owned device**. It never trusts arbitrary x86 pointers or serializes a COM address.
3. At read-only acquire, the original registry still checks epoch/kind/generation, live slot and device lost/closed status. Static COM QI/GetDevice is **not repeated** by the optional S3 wrapper for every Draw. Optional dynamic device validation remains independent; M and S1 must decide which additional checks remain essential in the actual renderer.
4. Replaced or retired objects remain retained while pinned. The new M105 adapter uses **monotonic opaque local cookies** in a bounded-by-active-pins map instead of a raw Pin pointer cookie: duplicate/stale/foreign release is refused without deleting an unrelated reallocated object; strong COM owner release occurs outside map locks. The additional allocation/lookup cost must be measured, not treated as free.
5. On Reset, M must first stop new publication and drain original leased blocks and scoped Pins. The registry refuses reset while pinned, and requires strictly increasing epoch. The Host must then update the **M105 DeviceKey**, verified registry and trusted D3D9 attestation context together. DeviceLost and shutdown prohibit new resolves.
6. A CPU Pin surviving until the synchronous DXVK callback returns is **not** a GPU fence. After enqueueing GPU work, official DXVK must separately retain internal GPU-safe objects as necessary. The original UploadPool credit may be returned at CPU consume completion without claiming GPU completion.

## Offline evidence vs production gates

- A source-pinned genuine M105 C++ API integration fixture exercises same-epoch wrong device, static verifier absent/wrong kind, dynamic device refusal, original UID delegation, stale/forged and double Pin cookie, in-flight replacement/retirement, Reset drain, CPU release separate from a mock GPU retained reference and final COM reference balance. Test objects are intentionally fake COM; these prove adapter mechanics, **not** real game/DXVK pixels.
- The Windows D3D9 smoke uses **actual system COM/D3D9**; positive resource identity tests run only when the runner can create a D3D9 device. If no graphics device is available it must print an **explicit NOT A POSITIVE TEST**. Positive D3D9 identity equivalence remains unproven until actual real-device resource fixture passes; mere compilation is not such proof.
- Existing M105 official DXVK261 full-frame tests already prove the **original S3 registry** can pin actual VB/IB/Texture through a full raster path. The **new** checked optional adapter is **not yet** the original source of those already-green raster tests.
- M105 still lacks live old-game D3D9 command callsite and original PSCS queue/UID/barrier/Reset lifecycle integration; a source-only seam compile is not a game runtime or user FPS result. S4 owns matched 1/2/4/8+ CPU and P99/long-frame acceptance. No subnode-only user install.

**M105 handoff:** import S3 source and corresponding MSVC x64 library as an **opt-in** alternative ResourceApi, preserve the old M105 adapter and public D3D9 path as the byte-identical baseline. M must provide genuinely authenticated Host device and original UID callbacks and own native lifecycle hookups. Only after true full-pixel/status/ref and paired whole-chain cost validation may S1 consider removing any repeated static identity queries from its internal consumer.


## Verified native CI receipt — 2026-12-12 (not gameplay)

[**Actual source-locked Linux GCC + Windows MSVC x64 CI #49042600454: SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49042600454); exact tested S3 source SHA **92dc15ec5d24ac49b684f57bf7e36d9a7b4e5896**. Windows ready source + MSVC x64 static lib Actions artifact **16645039226** (S3-M102-M105-SOURCE-PINNED-VERIFIED-WIN64). Original unmodified M105 Host-local interface SHA256 **1b9f5b076ff465a8b5cb1852fd7d1c244b14f043c7f88a5654d109705e0822a0** and M100 header SHA256 **1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff** were checked in native CI. Windows Git CRLF was normalized **only during file SHA measurement**, not by editing contract files.

**Original real MSVC x64 job printed these exact proof labels:**
- **M102_M105_VERIFIED_ADAPTER_STRICT_PIN_LIFECYCLE_PASS:** compiled real M105 callback ABI with S3 adapter and fake x64 reference-counted objects, checked wrong same-epoch device, missing or false static verifier, wrong resource kind, deferred in-flight destruction, stale/duplicate release cookies, UID authority delegation, Reset Busy/drain and distinct CPU-vs-GPU-simulated strong references.
- **M102_REAL_D3D9_DIFFERENT_CANONICAL_DEVICE_REJECT_PASS:** runner successfully created a **second genuine D3D9 device** and proved the original three resource objects could not be attested to that distinct COM device.
- **M102_REAL_D3D9_VB_IB_TEXTURE_CANONICAL_OWNER_AND_PIN_PASS:** runner created real Win32 Direct3D9 VertexBuffer, IndexBuffer and Texture2D objects, positively verified exact interfaces and owning device canonical IUnknown, checked wrong kind and wrong Host DeviceKey, and passed all three Registry pin/retire/Reset lifetime gates.

This is **stronger than an API-only compile or synthetic COM result**, but still **native Windows Direct3D9**, not the new optional verified adapter in a real official DXVK261 receiver, original PSCS game runtime, true GPU-fence audit or gameplay P99. The already-green M105 official DXVK261 full-frame receipt uses the original unverified S3 Registry; M and S1 must explicitly rerun their genuine pixel and error checks with this **new opt-in checked ResourceApi**, plus actual Host source device/creation hooks, before claiming a DXVK correctness/performance gain. CPU costs for extra monotonic cookie bookkeeping, attestation at resource churn, and potential removal of receiver QI must be measured as separate A/B variables.

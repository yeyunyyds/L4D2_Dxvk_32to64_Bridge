# S1 M103 — S3 original-vs-checked on the SAME public DXVK261 UID-V2 path

**M105 priority, research-only, default-OFF, Draft [PR #78](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/78).** Central dispatch [#29/7663204074](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7663204074), S1 [#21/7663198736](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/21#issuecomment-7663198736). No extension of S1 internal private DXVK opcode scope; [previous S1 PR #73](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/73) remains default OFF due to absence of paired receiver benefit.

## Single-variable control

Both routes call **exactly the same actual x64 official DXVK v2.6.1 public original-UID V2** (`LdbDxvkM105QueryDirectSpanReceiverV2`) through original M-owned `HostDxvkV2::consume`, same actual D3D9 device, same original MSVC x86 M101-produced 304-byte M100 wire, same genuine VB, IB, non-null Texture2D, VS+PS float constants, Indexed Draw and real software Vulkan ICD.

The only variable switched within a 2-route matched trial is the x64 Host-local S3 resource adapter:

| A | B |
|---|---|
| Original `m105ResourceApi(&M102DeviceBinding)` over `M102 Registry` | Verified `m105VerifiedResourceApi(&M105VerifiedBinding)` over S3 `VerifiedDeviceRegistry` |
| Caller asserts original DeviceKey/epoch | Registration-time actual canonical COM type/owning-device attestation plus DeviceKey/epoch |
| Each resolve `M102::Registry::acquire` and heap `Pin` | Each resolve `VerifiedDeviceRegistry::acquire` and opaque, monotone Pin cookie |
| Original UID V2 oracle unchanged | Same original UID V2 oracle; no altered source |

The original receiver **still independently performs QI/GetDevice for every bound resource**, so this experiment does **not** prove the receiving DXVK's own repeated COM checks were eliminated. The S3 wrapper may in fact cost more because of its lifetime cookies and locks. Neither route changes the actual M100 ABI (80-byte header, 304-byte canonical golden), Host opcode-body scanning rule, M105 production code, Client/Host game DLL, M90/M99 or v1.3.8.

## Real graphics acceptance

New real Windows CI: [#49049216735](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49049216735) — **pending until actual terminal status is inspected**. Workflow `.github/workflows/ipc-3-s1-m103-s3-v2-ab-real.yml` builds actual pinned official261 x64 DXVK DLL after previous proven S1 v3/v4/v5/C62/M79; actual x86 M101 generates original golden; new fixture `tests/ipc-3.0/direct-span/s1_m103_m102_registry_v2_ab.cpp` preserves M's real checked-S3 attestation and forged UID/real-Pool negative and adds:

- 128 Draw and 768 original M100 records per sample; six AB/BA reversed-order pairs + a warmup for each stable same-texture and **actual alternating textured output**. No artificial null-texture shortcut.
- New legitimate source-fixture ordinal/UID per input; checksum re-signed, exact 304B size, original original-UID oracle. UID fields are **not** assumed contiguous with transport ordinal outside the fixture; actual game original UID-gaps remain M-owned.
- Full 128×128 render-target pixel equality across both S3 adapters for each paired source; nonblank real output, verified adapter quiescence, all scoped COM Pins balanced and **no static COM registration recheck during 128 Draw**.
- Same actual source existing M105 checked S3 tests require mismatched device and type rejection, original FIFO/loan replay refusal, forged source UID zero Pin, in addition to original S1 general C62/M79 regressions.

Strict `scripts/s1_m103_review_s3_public_v2_ab.py` requires all **24 complete** samples and terminal graphic assertion before writing a JSON receipt. Reports paired median of percent savings and win count per workload; **QPC submit wall** is not thread CPU, not whole Host original game CPU, not actual Present P99 and not game FPS. S3 independently owns registration-time and high-frequency replacement full lifecycle costs; these QPC read-only trials **exclude one-off registration, texture creation and retirement**.

## Lifecycle requirements and remaining blocker

Original S1 [same-device public vs private Reset CI #49046611993 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49046611993) already proves true DXVK261 same-device D3D9 Reset, M102 outstanding Pin refusal, epoch 2→3, new COM resource rebind, generation 4→5 replacement, stale-generation no-effect and full-pixel equality **for the original M102 table**. The M-owned checked S3 module separately passes genuine COM wrong-device/type and in-flight lifetime fixture. **A new SAME-DLL direct paired checked-vs-original S3 true Reset test is not yet independently green** and should not be inferred from the two separate suites.

S1 and M must retain the public V2 route if the checked S3 path cannot pass matching pixels, forged UID zero-effect, Reset/drain or exact original PSCS provenance. Even after green native tests, actual original game `Create/Destroy/Reset` token reply/ACK, old UID source and Live M105 Endpoint and physical Present P99 are still M/S4-owned; none are automatically proved by these synthetic native fixtures. No M106 game package or separate user game test requested.

## Actual first-run log and CI orchestration repair — 2026-12-13 UTC

The first completed Windows MSVC x64/official261/Vulkan run is marked **FAILURE only because the subsequent inherited M105 regression executable was incorrectly invoked with one path rather than both `<dxvk-d3d9.dll> <m105-original-x86-source.bin>`**. The actual new S1 raster fixture and strict receipt reviewer executed to completion before that mistake. The exact workflow invocation has been corrected in the isolated branch. **Full regression chain is not accepted until the rerun finishes.**

- [Initial AB CI #49049216735 failed at later inherited M105 usage](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49049216735); original real Windows log `S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS static_registration_checks=6 original_pins=5382 checked_pins=5382 actual_dxvk261=1 internal_path=0` and all 24 accepted distinct samples.
- Stable 128 real Draw: original QPC median **316.20 μs**, checked **352.00 μs**; paired median checked saving **-11.790%**, **1/6** wins.
- Actual alternating Texture2D 128 real Draw: original **310.00 μs**, checked **357.85 μs**, paired median checked saving **-22.506%**, **1/6** wins.
- [Full corrected workflow rerun #49053285537](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49053285537) **in progress at this report**, do not claim terminal success.

**Engineering decision**: the checked S3 security/identity/lifetime strengthening yields real pixel/UID/pin equivalence in this controlled public-V2 original fixture, but is **LOCAL COST NO-GO** as a speed optimization. It does **not** remove the receiver's own per-record COM validation. Caller may select it for correctness once M authorizes original production resource integration, not for a demonstrated FPS gain. These microbenchmarks measure QPC *wall*, excluding original registration/replacement creation cost, threaded CPU and physical Present P99.


## Final terminal Windows DXVK261 acceptance, canonical base path

**Whole workflow is now GREEN** — [CI #49053285537](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49053285537), exact tested workflow fix commit `3c7421d55c2a706fc5436a748845b442e887e32c`, job #150887144017. The previous one-argument regression-invocation failure is closed without disabling any test. Original real M105 x86 M101→M102→DXVK V2 full color render, original UploadPool source UID/lease and forged original UID no-effect, existing v3/v4/v5/StateBlock/C62 buffer upload/M79 OOM, AND this S1 24-sample public V2 old-vs-checked comparison all run through the SAME official261 MSVC x64 build and pass.

Exact second 24-route matched pixel/UID/Pin complete evidence (sample reproducibility, not comparable cross-run speed):
- stable, **original 306.700 μs vs checked 445.400 μs per 128 Draw**, paired median checked saving **-45.115%**, **0/6** wins;
- real nonnull alternating texture, **original 357.600 μs vs checked 456.850 μs**, paired median **-21.051%**, **0/6** wins;
- 5,382 original and 5,382 checked real COM Pins, each fully released, six registration-only COM checks, zero extra registration COM QI per Draw; actual `S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS`.

Both original and repeat data prove the SAME public V2 receiver can render equivalent pixels with checked registry, but **the checked variant is persistently locally slower on this controlled experiment**. No admission as speed optimization. Wall time includes Host local submit, native S3 Pin and actual DXVK work; not thread CPU, original game PSCS pressure, frame time, or Present P99. The actual DXVK receiver still performs its own per-record COM validation.

**Handoff**: keep original M102 as public V2 correctness/performance baseline; checked S3 is optional safety/attestation experiment only, default OFF, pending M-owned actual game Create/Destroy/Reset, authenticated control reply and source UID lifecycle. S1 does not own Host game code and does not merge M106.

# S1 M103 S3 verified-vs-original: genuine SAME-device D3D9 Reset gate

**Scope**: isolated child of [S1 Public-V2 S3 A/B Draft PR #78](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/78), own [Draft PR #79](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/79). Actual CI [#49049675003](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49049675003) **in progress**; not yet green. This file documents acceptance, not inferred results. No M100 ABI/Client/Host/runtime modifications.

## Exact A/B

Public genuine original DXVK 2.6.1 x64 `LdbDxvkM105QueryDirectSpanReceiverV2` and original M100 304-byte x86 writer source remain exactly the same. No private M103 fastpath is enabled. Old `M102 Registry + m105ResourceApi` and checked S3 `VerifiedDeviceRegistry + m105VerifiedResourceApi` share the **same physical D3D9 device**, RT, actual VB/IB/Texture2D, shaders and original M105 UID-v2 source. Both are measured in a *separate 24-route stable/true alternating texture* test against identical pixels/UID/HRESULT/strong Pin scopes.

## Distinct lifecycle test

The child adds `tests/ipc-3.0/direct-span/s1_m103_s3_public_v2_same_device_reset.cpp`, with no new production hook. After the real original M test and A/B, it must prove:

1. A real, live original VB Pin in each S3 variant; both Reset-to-next-epoch attempts return Busy and the COM object remains identical.
2. Both Pins drained, original and verified registries advance epoch 2→3; **the actual D3D9 device** (not a freshly created device) performs genuine Reset after unbinding/releasing default-pool COM objects.
3. Recreated real VB, IB, nonnull 2×2 textured sampler, VS/PS and RT bind to that same device. Fresh original M100 304B block with new epoch, authentic fixture UID/ordinal, physically new token generations and a re-signed checksum is consumed via the unchanged PUBLIC V2 adapter with original and checked registries. Both must equal a separately drawn real scalar baseline, full pixels and float-state readback.
4. Stale old epoch request must be rejected before any Pin. A VB generation 4→5 replacement while both original and checked registries hold an in-flight Pin must preserve the prior real native VB object until release. Old generation is rejected, new generation again produces the same complete real pixels without duplicate replay.
5. All S3 scope counts balance, checked adapter is quiescent, no unchecked COM pointer crosses M100 shared bytes; actual GPU lifetime still independently owned by DXVK after CPU Pin returns.

Any failure is **NO-GO** for promoting the checked S3 variant; M-owned game Create/Destroy/Reset/Reply/UID hooks are separate and not proven by this native fixture. The existing S1 [old-M102 only public/private Reset proof #49046611993 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49046611993) must never be incorrectly cited as the checked S3 version passing. Original M90/M99/v1.3.8 and current user game package untouched.

## Actual first-run log and CI orchestration repair — 2026-12-13 UTC

The first completed Windows MSVC x64/official261/Vulkan run is marked **FAILURE only because the subsequent inherited M105 regression executable was incorrectly invoked with one path rather than both `<dxvk-d3d9.dll> <m105-original-x86-source.bin>`**. The actual new S1 raster fixture and strict receipt reviewer executed to completion before that mistake. The exact workflow invocation has been corrected in the isolated branch. **Full regression chain is not accepted until the rerun finishes.**

- [First Reset CI #49049675003](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49049675003) real official261 Windows log: `S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS` followed by `S1_M103_S3_PUBLIC_V2_SAME_DEVICE_RESET_REPLACE_PASS epoch=3 vb_generation=5 real_pixels=1 original_pins=5392 verified_pins=5390 verified_registration_checks=10 busy_reset_refusal=1 old_epoch_no_pin=1 stale_generation_no_state=1`. Both scopes balanced independently; counts need not be identical because the bad-generation test intentionally pins a different number of preceding old resources.
- The original independent old M105 regression afterwards failed with **usage** because the workflow omitted the obligatory x86 source golden argument. This does NOT itself disprove Reset, but the overall CI is not terminal-green. [Corrected complete rerun #49053291705](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49053291705) **in progress at this report**.
- The checked-V2 Reset acceptance is limited to the native original COM/Vulkan fixture: real game original Create/Destroy/Reset and authenticated reply/ACK remains M-owned and unproven.


## Final terminal Windows DXVK261 Reset acceptance

**Whole workflow now GREEN:** [CI #49053291705](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49053291705), exact tested workflow-fix commit `ca6af9a5d5b431444ec31a2ac9ecb0b4d61d8b07`, job #150887162618. The inherited original M105 raster fixture now receives both DXVK DLL and original x86 M101 304-byte source file. The corrected pipeline keeps all original M105 Host/UploadPool original UID/lease, S1 v3/v4/v5/C62/M79 and same-device checked Reset gates; all passed.

Actual independent full real official261 V2 original-vs-checked same-device Reset receipt:

```
S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS static_registration_checks=6 original_pins=5382 checked_pins=5382 actual_dxvk261=1 internal_path=0
S1_M103_S3_PUBLIC_V2_SAME_DEVICE_RESET_REPLACE_PASS epoch=3 vb_generation=5 real_pixels=1 original_pins=5392 verified_pins=5390 verified_registration_checks=10 busy_reset_refusal=1 old_epoch_no_pin=1 stale_generation_no_state=1
```

Every Registry has independently balanced its own Pin/Release count. The different old and checked total counts result from intentionally different fail-closed negative paths; they are not COM leaks. This validates genuine native same D3D9 device Reset, both real S3 registries Busy until in-flight Pins drain, epoch2→3 and token re-registration, actual VB/IB/Texture/Shader recreation, new original UID-V2 fully colored exact pixel/float-state matches, and live old VB COM ref preserved across generation4→5 replacement, with old epoch/gen zero effect.

A second 24-route cost sample collected in the successful Reset run also showed checked slower, **static 254.450→280.100 μs/128 Draw, paired -20.462% (1/6 wins)**; **true texture churn 265.350→300.350 μs, -18.646% (1/6 wins)**. These are uninstrumented QPC submit wall, not CPU or FPS. The *native full source fixture* and Windows CI are successful; **original game lifecycle and Present P99 remain unproven** and M-owned. Checked registry stays DEFAULT OFF; this test isn't authority to change the public game bridge or M106.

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

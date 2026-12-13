# S1 M103 · official DXVK 2.6.1 private internal state/Draw research

**Research-only, default OFF.** S1 [Draft PR #73](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/73) is a child of M105 source integration [Draft PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72), not a production game package. Original M90/M99/stable are frozen.

## Exact authority and compatibility

- Public upstream official DXVK v2.6.1 `2b1a284f8453baa2bd193709b67e5183074c74ba`; source prep demands this exact revision.
- M100 wire remains the same 80-byte header, 16-byte record, original 304-byte sample, and authoritative header SHA256 `1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`.
- Actual x86 M101 original writer + x64 M105 UID-v2 source authorization + S3 original M102 persistent COM resource registry are inherited unchanged. **The original ordered PSCS game production source-to-UID authority is an M-owned outstanding runtime blocker.**
- No new opcode, no client/host on-wire change, no new cross-process resource pointers, no v1/V2 ABI modification. The new `LdbDxvkM103PrivateExecutorControlV1` is an x64 DLL **research-fixture switch only**, OFF at process launch. V1 stays old baseline. Only strict UID-authorized V2 can enter private route; missing UID source fails closed.

## Genuine internal execution

The M100 `decodeOnce` validates the entire packet, validates checksum during that single traversal, and stores bounded decoded record descriptors. The M105 v2 oracle authenticates each original UID/ordinal **before** any COM resource Pin. The receiver then asks the existing S3 M102 adapter for scoped real VB/IB/non-null Texture references and confirms COM type/device/epoch.

Only after all of those steps may the private receiver call `dxvk::D3D9DeviceEx::M103ApplyPrivateDecoded` on the same real object. It holds **one original DXVK frontend `LockDevice` per qualified block** and reuses existing public-DXVK extracted original internal bodies:
- `C51SetStreamSourceUnlocked` for VB;
- `C51SetIndicesUnlocked` for IB;
- `C61SetStateTextureUnlocked` for sampler/nonnull texture;
- `SetShaderConstants<...Float>` for VS/PS constants (two corresponding sites);
- `C50DrawIndexedPrimitiveUnlocked` for the indexed Draw.

The path deliberately retains original DXVK state tracking, shader dirty-state processing, validation, command-stream recording and resource lifetimes. It removes six public COM `Set*/Draw*` dispatches and their **individual frontend wrapper locks for this six-record original block**; there is still one private call to each corresponding DXVK internal operation. It is **not one GPU command**, not general zero-copy, and not elimination of all per-record work. Qualifying blocks use no public `SetStreamSource/SetIndices/SetTexture/SetVertexShaderConstantF/SetPixelShaderConstantF/DrawIndexedPrimitive` calls from the private apply body. Source audit lives at `scripts/s1_m103_audit_private_calls.py`; **static callsite count is not a dynamic hardware trace**.

Any structurally malformed final record, missing/forged original UID source, wrong generation, incorrect resource COM kind or wrong device must fail before any state mutation. An unexpected error after the first internal operation returns PartialExecutionStopNoReplay (or DeviceLost) and may have committed a prefix; it is never scalar-replayed.

## Actual evidence

- [Official Windows x64 MSVC + real Vulkan CI #49037163199 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49037163199) using same built DXVK DLL: default public baseline and explicitly enabled private V2 both produced full-frame pixel equivalence with real indexed Draw/VS+PS float/non-null texture, 5882 colored pixels and S3 true COM pin balance, with malformed signed tail/forged monotone UID/stale generation fail-closed. Original v3/v4/v5/C62 and M79 independent tests pass in the same build.
- **Matched 96 real trials already final:** [official261 uninstrumented actual DLL CI #49042034377 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49042034377), original real Windows job #150850542940; 96/96 records complete, each full-frame pixel equality and strict original M105 UID-v2/S3 Pin parity, 6 reverse-order pairs per workload/group + one warm-up. All routes submit **128 actual Draw and 768 original M100 records per sample**, grouping 1/2/4/8 Draw, genuine alternate nonnull texture pixels.

  | Same compiled official261 DLL, QPC submit wall μs/128 Draw | Public median | Private median | paired median saving | Wins/6 |
  |---|---:|---:|---:|---:|
  | static, 1 Draw/block | 228.70 | 246.90 | **-1.53%** | 3 |
  | static, 2 Draw/block | 244.65 | 205.05 | +12.18% | 4 |
  | static, 4 Draw/block | 202.80 | 217.55 | -6.65% | 1 |
  | static, 8 Draw/block | 221.50 | 208.85 | +1.83% | 3 |
  | true alternating texture, 1 Draw/block | 233.10 | 239.10 | **-0.26%** | 3 |
  | true alternating texture, 2 Draw/block | 226.40 | 218.75 | -5.25% | 2 |
  | true alternating texture, 4 Draw/block | 224.00 | 220.70 | +1.92% | 4 |
  | true alternating texture, 8 Draw/block | 212.35 | 206.40 | +0.49% | 3 |

  *Paired median saving* is the median of six (Public − Private)/Public ratios, **not** the ratio of median durations. Apparent positive or negative differences between those two summaries are expected from noisy trial distributions. No grouped distribution reached the conservative 5/6 positive-pair gate. Under the actual short-batch likely dominant, 1-Draw trial, both workloads showed negative paired median and only 3/6 wins. Accordingly **performance admission is NO-GO**; this says nothing about actual game FPS or full end-to-end native Host costs. `GetThreadTimes` CPU not resolved/recorded in this suite; **thread CPU unknown**, QPC wall is not CPU.

- **Public D3D9 call count now truly dynamically proven:** [distinct instrumented official261 DLL CI #49042337634 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49042337634), original Windows job #150851474926. Actual original COM wrapper counters measured `public Direct = VB 1, IB 1, Texture 1, VS float 1, PS float 1, DrawIndexed 1, total 6`; public Host route =6; private Direct **0** and private Host **0**; checksum-valid forged original UID both modes 0. Counter probes do not run in the uninstrumented cost DLL. `scripts/s1_m103_audit_private_calls.py` also source-verifies original internal-method calls, one lock, and UID-before-Pin sequencing. The counted scope is precisely six D3D9 wrapper methods; it does not assert all other DXVK or Vulkan calls disappear.

- **Genuine SAME D3D9 DEVICE Reset/lifecycle gate now terminal GREEN:** [official261 Win64 real Vulkan CI #49046611993 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49046611993), original job #150865497549. PUBLIC and PRIVATE pass original actual reset of the SAME Device9, old S3 M102 Busy while scoped Pin held, drain and epoch 2→3, recreation of real VB/IB/RT/non-null Texture/VS/PS, new authenticated original 304B/UID-V2, old epoch 0 effects, VB generation 4→5 replacement while old Pin still holds previous COM, stale generation fail-closed, new real full-pixel + shader-float readback parity. Terminal receipt per mode: `S1_M103_REAL_SAME_DEVICE_RESET_REPLACE_UID_V2_PIXELS_PASS mode=public/private epoch=3 new_vb_generation=5 pins=16 releases=16 reset_refused_live_pin=1 texture_nonnull=1 vs_ps_float=1`. The same run also re-evaluated another independent 96 paired submit-wall sample: 1 Draw/block static **-4.08% paired median, 3/6 wins**; actual texture churn **-2.72%, 1/6 wins**. Static 4 Draw/block had an isolated +6.48% at 5/6, whereas its churn version -4.25% 2/6 and short batches remain negative. Hence **no stable promotion**, and this run does NOT validate the S3 checked adapter's Reset path (only original M102 Registry).

## Remaining before any integration recommendation

1. **Completed:** separate instrumented DLL measured Public=6 / Private=0 dynamic public-wrapper method entry points; keep counter-only binary excluded from all QPC timing.
2. **Completed for original M102 only:** native public/private real same-device Reset, epoch/gen rollover, live Pin refusal and replacement all green. **Separate checked S3 VerifiedDeviceRegistry A/B Reset remains unproved**. New public-v2 S3 single-variable [Draft PR #78](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/78) investigates this without enabling private M103.
3. Quantify true thread CPU and original game actual group distribution, input wait, Host and actual Present P99. 1-Draw behavior matters: game short-batch costs cannot be extrapolated from 8-Draw ideal groups.
4. **Performance stop:** none of the eight grouped/churn modes attains 5/6 paired win count; no candidate promotion to M106 on this cost evidence. M owns the old PSCS production Writer/UploadPool/order/UID lease + Host/Reset/Query/Reply lifecycle. S1 does **not** modify M queue, M90/M99, stable or publish M106.

**Decision: private DXVK M103 mechanism and pixels VALIDATED but isolated local submit cost NOT STABLY FASTER; stay DEFAULT OFF, PR #73 DRAFT, do NOT promote as an optimization or M106 release.**

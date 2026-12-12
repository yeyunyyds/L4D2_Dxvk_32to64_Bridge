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
- New paired cost test `tests/ipc-3.0/direct-span/s1_m103_private_pairs.cpp` and strict reviewer `scripts/s1_m103_review_private_pairs.py`, run on the same real x64 DLL through `.github/workflows/ipc-3-s1-m103-private-real.yml`: every workload/group uses 128 Draw, 6 original records per Draw, real S3 nonnull alternating texture test, 1/2/4/8 Draw batch size, six reversed-order Public/Private pairs plus one warmup, 96 output records, all matched UID / full-frame pixels and per-Draw HRESULT. Grouped blocks are synthetic original-format blocks with fresh correct FNV and original queue-oracle fixture, NOT actual game traffic. Source test SHA is pinned to the CI run before any performance claim.
- QPC submission wall time includes UID, S3 acquire/Pin, DXVK decode/preflight and device submission. It is **not measured thread CPU**; full-frame readback wall includes GPU waiting; neither is in-game FPS, actual Present P99 or end-to-end PSCS latency. 96-record result/paired median and 5/6 win threshold are unavailable until the new CI completes.

## Remaining before any integration recommendation

1. Add a dynamic public-wrapper invocation counter if needed to independently confirm static zero callsite inference; keep counter overhead disabled for timing to avoid bias.
2. Test private V2 actual same-device D3D9 Reset, correct slot generation/epoch rollover, replace/unregister and active Pin drain, not just the older v5 Reset path.
3. Quantify true thread CPU and original game actual group distribution, input wait, Host and actual Present P99. 1-Draw behavior matters: game short-batch costs cannot be extrapolated from 8-Draw ideal groups.
4. M owns the old PSCS production Writer/UploadPool/order/UID lease + Host/Reset/Query/Reply lifecycle. S1 does **not** modify M queue, M90/M99, stable or publish M106.

**Until these gates pass, the private route remains off and PR #73 remains draft.**

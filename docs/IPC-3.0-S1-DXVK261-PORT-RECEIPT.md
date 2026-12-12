# S1 · official DXVK 2.6.1 native v3/v4/Shader-v5 port evidence

## Version identity and exact scope

- Official `doitsujin/dxvk` release **v2.6.1**: `2b1a284f8453baa2bd193709b67e5183074c74ba`.
- Source-only gate [CI #48938833930](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48938833930): **SUCCESS**. Exact pristine upstream SHA, three original D3D9 source files and negative wrong-repository guard.
- Full original-overlay source dry-run [CI #48939154031](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939154031): **SUCCESS** on the exact pristine 2.6.1 checkout, six unmodified original-ABI overlay stages, source symbols and six stage manifests. Source-only; no C++ compiler, Vulkan or game FPS claim.
- First MSVC x64 [CI #48939133285](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939133285): **FAILED only at compile** because official DXVK v2.6.1's original ShaderConstant template uses `DxsoProgramTypes`, rather than later custom DXVK 3.2.1's `D3D9ShaderType`; no pixel test executed. Corrected in `scripts/s1_261_shader_v5.py`, source SHA `ddc565d27656d2d5cd4ceab8f9bea75d05f371e6` (strictly following official v2.6.1 VS/PS original public setter and preserving Float constant semantics). New fast source overlay [CI #48939507406](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939507406) **SUCCESS**.
- **REAL OFFICIAL 2.6.1 FULL MSVC + Vulkan [CI #48939507404](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939507404) — SUCCESS**, tested commit `ddc565d27656d2d5cd4ceab8f9bea75d05f371e6`. Actual compiled `d3d9.dll`, genuine software Vulkan, independent v3/v4/v5 export ABI, full texture/Shader/Draw pixel parity, real StateBlock Capture/Apply, genuine D3D9 Reset, adversarial preflight with zero execution, two physically sampled texture stages and texture/float negative controls all passed. Four independent textured Shader-v5 combo generations preserved colored=5253/full-frame hash=`a766cb1e2b3e914d`. Original CI also passed the independent static and real two-texture/VS/PS churn 18-sample strict reviewer. This is a valid **standalone x64 modified official DXVK** acceptance, NOT M Host/Client/real-game FPS.
- S1 new official-v2.6.1 research-only scripts: `scripts/s1_261_c45.py`, `s1_261_c48.py`, `s1_261_c50.py`, `s1_261_c51.py`, `s1_261_c61_extract.py`, `s1_261_texture_v4.py`, `s1_261_shader_v5.py`. Legacy scripts and their original pin `167f9de1` are UNTOUCHED.

## Concrete source migration

The original D3D9 `D3D9DeviceEx::QueryInterface` implementation
changed since older custom 3.2.1: in official 2.6.1 an explicit
`bool extended = m_parent->IsExtended() && ...` separates the
`*ppvObject = nullptr` assignment from the original IUnknown
dispatch. S1 C45 official-2.6.1 adapter adds the internal
`ldb_c45::DeviceMarker` check *before* the official `extended`
conditional, preserving the public behavior and returning the
original same-device COM object. All other verified original setter,
Draw, resource-binder, SetStateTexture and Meson anchor checks
remain exact and fail closed on drift. No size/UID/HRESULT, device
lifetime or ABI contract was weakened.

The order is strictly C45 Query v1 → C48 single-lock state →
C50 Draw v2 → C51 typed VB/IB+shader v3 → C61 real texture v4 →
S1 VS/PS constant float v5. Texture-v4 and Shader-v5 each use an
independent capability negotiation. **S1 Shader-v5 is not the
separate C62 VB/IB Upload-v5 ABI.** Source manifests record the
original official source SHA and edited-file hashes.

## Required actual acceptance (DO NOT conflate stages)

1. Original official 2.6.1 `d3d9` compiles in MSVC x64 after the
   research overlay and exports all expected native C45, v3/v4/v5
   capability entrypoints. Must reject wrong version/fingerprint.
2. Actual D3D9 + software Vulkan renders full reference pixels for
   independent stage0/1 texture, typed texture identity,
   nonnull VS/PS float c5/c2, original VB/IB, continuous two Draws
   in one native packet and authentic StateBlock Capture/Apply.
3. Real `IDirect3DDevice9::Reset` with release/rebuild/resources
   and recycled x64 resource IDs preserves pixels and correctness.
   Malformed state/resource/float vector overflow and wrong-device
   cases reject the entire packet with `executed=0`; no state
   mutation before scalar fallback.
4. The 18-record six reversed-order static and 18-record actual
   alternate-two-texture plus VS/PS-constant churn CPU submit
   reviewers both pass. There are no actual Host, x86 Client IPC,
   real-game, GPU timestamp or physical Present metrics in this
   standalone fixture; game FPS/P99 must remain null.

## Real official v2.6.1 local CPU evidence — NEGATIVE for Direct submit

Every row below is the **same actual source-locked v2.6.1 D3D9 DLL**
within its own forward/reverse six-triplet workload, 128 true Draws,
14 public commands per Draw. All 128×128 full-frame pixels exactly
matched the ordinary D3D9 reference in every timed condition.
Measurements in **microseconds**, lower is better.

| 128 Draw workload | public scalar14 CPU submit | Direct native14 CPU submit | Direct native112 CPU submit | public / native14 / native112 full RT readback |
|---|---:|---:|---:|---|
| Repeated static state | **104.35** | 232.50 | 170.40 | 4983.80 / 4775.90 / 4487.75 |
| Actual two-texture + c5/c2 Shader float churn every Draw | **102.65** | 247.05 | 184.10 | 4938.60 / 5165.50 / 4484.15 |

**All Direct CPU submit comparisons lose to public scalar
in 6/6 paired trials, for both workloads.** Static native112
submit was ~1.63× slower and high-churn native112 ~1.79×
slower than public D3D9 in this local x64 setup.
The source-locked strict reviewer explicitly recorded
`inconclusive_or_negative` for both native variants and
both workloads.

The full readback **median of mode medians** can be tempting:
native112 was numerically lower than scalar in both workouts.
But true paired full readback is positive in only
**3/6 static trials** and **4/6 high-churn trials**;
paired median change is actually -0.95% static,
+4.40% high churn, including large opposing outliers.
This fails a reproducible-benefit gate, and the readback
contains software-Vulkan completion/scheduling, **not
physical game Present**. Neither these readings nor the
historical 3.2.1 benchmarks can justify a gameplay P99/FPS gain.

The fixture creates its public D3D9 device with
`D3DCREATE_SOFTWARE_VERTEXPROCESSING`, not
`D3DCREATE_MULTITHREADED`. The actual game device behavior flags,
Client IPC overhead, Host lookup/preflight/credit and independent
physical presented-frame timing are not sampled here.
Hence this experiment neither proves S1 direct useful in the
full Remote-DXVK system nor proves that Host-route integration
could never help; it demonstrates that **local single-lock savings
alone are not empirically adequate** to offset the receiver's
cost in the tested configurations.

**S1 stop/go:** no further arbitrary native opcode/batch
expansion; keep isolated receiver default OFF. The next
material step must be M-owned original Host route and disjoint
Host+DXVK net CPU/physical game long-frame evidence, or a
provably identical input/producer with a genuinely lower local
receiver CPU cost. O1 shortened-copy branch is not a
matched same-binary official-2.6.1 comparison and is not
authorized for integration.

## Next stage if and only if complete real CI passes

Submit exact 2.6.1 tested source/manifest/ABI details to M as
default-OFF optional Shader-v5 receiver. M owns real x86
Client→x64 Host/modified-DXVK execution and UID exclusive Draw,
real texture StateBlock/Reset and full Host fallback-before-execution
proof. S4 must independently attest actual matched physical
presented frames and the M79 field package. M79 AppHangB1 is
a distinct Client process issue without thread stack; S1 port
does not fix the hang or authorize replacing installed M79 DLLs.
No stable release or default-on flag.

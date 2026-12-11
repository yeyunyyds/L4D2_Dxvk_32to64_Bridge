# C49 — Read-only x86 Client ShaderConstant overwrite audit

**Status:** experimental observer, source and portable unit tests committed, full matched Client/Host CI pending. No real game data yet. Never use these candidate counts as evidence that any command can safely be suppressed.

## Why pivot after C48?

The real custom DXVK **C48 single-lock test** passed compiler and state parity with both D3D9 device modes in [CI #48724517173](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48724517173). For 1,600 groups of four state mutations each, no-multithreaded device: 86 μs ordinary COM, 145 μs single-lock batch; `D3DCREATE_MULTITHREADED`: 79 μs COM, 120 μs batch. Each measurement is one tiny unpaired software-driver microbenchmark, not an accurate percentage reduction, GPU time, bridge-host tax, or game FPS. Neither mode shows a positive speed signal. Do not extend C48 opcode coverage or ship its DLL without new evidence.

The C41 high-stress evidence found ~327,945 Host ShaderConstant calls/s with flashlight ON. Thus the next promising opportunity is to **remove truly redundant source state transmissions before Client UID allocation**, rather than transfer more individual calls to another layer. The new C49 does NOT yet remove anything; it establishes whether this opportunity exists in realistic traffic.

## What this observer actually measures

`experiments/ipc-3.0/core/c49_shader_overlap.h` is a small bounded C++17 model for the six existing `Set{Vertex,Pixel}ShaderConstant{F,I,B}` operations. It processes accepted register ranges, the exact constant type/stage, device ID and Draw order; reports: calls, register writes and bytes observed, prior register writes overwritten before their next Draw, and **entire previous calls fully superseded** by later writes. Overlap requires same device, same shader stage, same type and same register address; partial overlap does not count as a fully superseded call.

Two deliberately different candidate windows are tracked. **Strict structural estimate** fences at every non-shader generic command and non-Draw native state setter. **Draw-only optimistic upper bound** tolerates a short known neutral setter list but fences on Draw, unknown generic operations, device-ownership error, malformed range, failed transmission and UID gaps. Shader writes and draw/other commands are observed under the original Bridge writer mutex. Both bounds are **not** proven safe for eliminating commands: local-only getters and StateBlock paths, per-setter HRESULT, shadow-state mutation and resource side effects require independent safeguards. The numbers deliberately do not conflate an overwritten register with a whole removable API call.

`scripts/prepare_pscs_c49_client.py` applies a compile-guarded trace hook to the pinned prepared Native Client. Every `SetShaderConst` macro still allocates its original generic command and UID, serializes all data, and waits for exactly the same optional response. Native hotpath Draw opcodes only notify the observer; their bytes and UID order remain unmodified. The observer itself is bounded and only logs counters every 262,144 shader calls; with `LDB_PSCS_C49_AUDIT` unset the new include/observer code is absent from the compiled game runtime.

The frozen build receipt is unique (`pscs-native-c49-audit`), marks `audit_read_only=true`, `audit_default_enabled=false`, `gameplay_validated=false`, and requires the audit preprocessor flag **only on the x86 Client**. Both x64 and x86 Hosts compile without this diagnostic. Build scripts reject mixing code versions and do not publish a release.

## Verification / go-no-go

1. [C49 Windows+Linux portable tests](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c49-shader-audit.yml) require exact float/INT/BOOL spans, partial vs complete overwrites, Draw and unknown fences, multiple devices, bad lengths, failed commands and valid UID rollover `MAX−1,MAX,0,1`.
2. Real matched three-role MSVC build checks the read-only observer is actually compiled into only the x86 Client, as shown in `compile_commands.json`, and that the same architecture/build ID is packaged without release promotion.
3. Only after build tests pass is a brief *diagnostic* run useful: collect C49 counters in a reproducible 10–30 s high-pressure scene with two Draw-heavy loads, and compare strict full-call redundancy against optimistic draw-only upper bound. **There is no gameplay measurement yet.**
4. The stop condition is low opportunity or high semantic uncertainty: if whole-call redundancies remain rare, do not build a risky Client shadow/delta fast path. Consider a safer keyed shader-constant register upload packing or other architectural changes only if the observed opportunity justifies the work.

## Explicit limitations

C49 is telemetry only and adds CPU/logging overhead. Strict and draw-only rates are bounds of a deliberately incomplete trace, not actual eliminability; reporting them as predicted FPS gains would be misleading. The exact compatibility with local StateBlock recording, Get*ShaderConstant and HRESULT must be separately established before proposing any on-by-default suppression. Stable main, backup and C46/C48 experiments remain unchanged.

## Actual matched C49 compile milestone

[C49 Windows/Linux + Release build CI #48727610740](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48727610740) **passed all three jobs**: both portable CPU observer tests, plus the real prepared three-role Windows/MSVC Release build. Source instrumentation overlay passed (four exact-source files), the frozen x86 Client-only audit binary identity was `ldb-pscs-c49-audit+d821bd8641a57c33`, and the package verified exact build ID and SHA-256 of all three binaries and that `LDB_PSCS_C49_AUDIT=1` was passed **only to the x86 Client**.

After that passing build, a further fail-closed safety refinement was committed: skip observer bookkeeping when generic Command construction failed before acquiring the original writer mutex. Its newer build is separately validated; do not use the earlier CI result as proof that the newest amended binary also compiled.

**No actual scene has been run with C49 yet.** The observed strict/optimistic supersession fractions, CPU overhead and value of Client-side command elimination in L4D2 therefore remain unknown. A *successful synthetic model plus successful compiler* is not performance evidence.

Source review of the existing LDB Client wrapper also found a prior, guarded local ShaderConstant dedup path (`m_stateDedup.constantsEnabled` plus register comparison). C49 notes are attached to the actual `SetShaderConst` message macro **after** that existing skip decision, so it counts residual real message attempts, not raw game Setter calls or work already eliminated by prior optimizations. Native Draw records are observed under the shared original writer lock. Any queued/deferred payload serialization remains unchanged, so this measures logical submitted API order, not independently proved physical Host decode order.

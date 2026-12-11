# C48 — One DXVK device lock per Native scalar state batch

**Status:** experimental, default OFF, compile/runtime validation required; not a game build. This continues C45/C46 without changing existing Bridge runtime protocol, Client, production x64 Host, main or backups.

## Grounded motivation

- C47 [live-D3D9 parity run 48710887606](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48710887606) created an actual custom-DXVK D3D9 device and passed a four-command scalar state equivalence/UID/HRESULT check.
- In that single, extremely small same-DLL CPU microbenchmark, ordinary direct COM setters took **36 μs** for 6,400 calls, while C45's parsed four-record batch took **101 μs**. Treat this as a **negative signal**, not a statistically reliable or game-representative performance ratio. C45's batch path still called the exact original concrete setters, thus acquired a fresh D3D9 device lock for every render or sampler Setter.
- DXVK pinned source confirms `D3D9DeviceEx::SetRenderState` locks using `LockDevice()`, and `D3D9DeviceEx::SetStateSamplerState` also locks. Simply moving a Host switch into DXVK does not remove these operations.

## Actual source changes, no separate state engine

`scripts/prepare_c48_dxvk_single_lock.py` requires **public DXVK commit `167f9de161a4f1b71a5e53f6202ac3d241952ae1`**, and applies only after the exact-source C45 DLL overlay. It rewrites three disposable DXVK files:

1. `d3d9_device.cpp`: preserve the *original* `SetRenderState` and `SetStateSamplerState` external semantics (both still acquire their original lock), but extract the original inner state-update bodies into `C48SetRenderStateUnlocked` and `C48SetStateSamplerStateUnlocked`. These extracted bodies retain original validation, StateBlock recording, dirty-state flags, color/blend/texture behavior and HRESULT. No duplicated engine logic or altered opcode protocol.
2. `d3d9_device.h`: opt-in `C48ApplyScalarPrefix` entry and private unlocked helper declarations. This is an internal C++ method, not a new public COM ABI.
3. `c45_dxvk_receiver.cpp`: retain original **whole-prefix preflight**, ABI fingerprint, DXVK device-token `QueryInterface`, UID/HRESULT result storage and fail-stop on partial execution. After successful preflight and device attestation, call the concrete `C48ApplyScalarPrefix` instead of looping over old public setters.

The concrete method acquires **one** `D3D9DeviceLock`, parses each prevalidated record in order, updates the same internal state through the extracted code, emits each original UID/HRESULT and advances `executed` only after the current operation. A failed batch is not replayed. `SetSamplerState` preserves original invalid-sampler handling and state index remapping before invoking the inner body.

**This removes only the repeated per-Setter DXVK lock acquisition for eligible Native state batches.** It does *not* remove IPC, Host dispatch for noneligible messages, shader-resource lookup, four individual state mutations, or C45 preflight/QI; it is not a DXVK CS byte-for-byte passthrough.

## Verification gates

[C48 independent Windows CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c48-dxvk-single-lock.yml) checks out pinned DXVK, applies C45 then C48, compiles an actual x64 `d3d9.dll` under MSVC, and executes C45 DLL export handshake. It then attempts the *same* live D3D9 device and state/UID/parity/malformed-block checks as C47, using Mesa Lavapipe and the full SDK environment that previously produced a passing C47 run. C48 receives a **separate experimental DLL artifact**; never mix it with an unmodified, stable Bridge distribution.

**Go:** only if real device parity passes, no resource/StateBlock or HRESULT regressions are observed, and a controlled multi-run same-source/same-DLL microbenchmark suggests lower CPU work. Then test the *actual C46 Host* with matching C48 DLL at default-off and opt-in settings. Real-game FPS must be verified separately.

**Stop:** if exact-source overlay or compilation fails, if internal state parity differs, if C48 causes device locks or reentrancy faults, or if CPU savings are negligible once measured. The fallback is the ordinary C45/Host path (ABI v1 still unchanged), not an unverified fast path.

## Separate C47 Vulkan initialization blocker

Repeated C47 runs with the same DLL under a Windows software-Vulkan CI runner produce an execute-null fault `0xC0000005` at `Direct3DCreate9`, with saved return address `d3d9.dll+0x1E3FAE`. This occurs **before any Native command**. C47's very first run had successfully initialized with a full installed Vulkan SDK, whereas later failures used runtime-only provisioning. We therefore separately added an **A/B of full SDK vs runtime-only with the identical binary**, and an MSVC linker-map lookup for the actual calling symbol. Do not interpret a software-driver boot crash as a C48 state-logic failure without inspecting stage markers.

**No FPS improvement has been demonstrated**; the current task is proving whether reduced repeated device-lock work offsets C45's batch processing overhead.

## C48 benchmark correction: the multithreaded device flag matters

Source inspection confirms DXVK initializes `D3D9DeviceEx::m_multithread` from `(BehaviorFlags & D3DCREATE_MULTITHREADED)`. The earlier C47 real-device test created a device with only `D3DCREATE_SOFTWARE_VERTEXPROCESSING`, so its locks were effectively disabled. A one-lock-vs-four-lock experiment cannot be judged by such a no-lock test alone. The LDB Host forwards the game's `BehaviorFlags` into its D3D9 CreateDevice calls; the actual flags must be measured rather than assumed.

As of [0eddcfaa](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/commit/0eddcfaa77325b53553b67ee6a80240a1496738e), the C47 live test accepts an optional `--mt`, creating a D3D9 device with `D3DCREATE_MULTITHREADED`. C48 CI runs **both** modes on its exact same custom x64 DXVK DLL and reports separately labeled microbench results, while maintaining state parity, UID rollover and malformed-suffix preflight checks in both modes. Do not confuse a synthetic device created with MULTITHREADED with proof the real game's Host uses that flag. This additional result still omits IPC/Host bookkeeping and is not gameplay FPS.

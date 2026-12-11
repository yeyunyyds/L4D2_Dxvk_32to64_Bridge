# C45 — A real customized DXVK x64 DLL receiver, first build/ABI gate

**State:** EXPERIMENTAL; neither installed nor wired into the LDB Host production reader. Does not modify main, backup, v1.3.x releases, the existing PSCS Native wire or the game's binaries.

## Exact source baseline

The DXVK source used for this first isolated attempt is public `doitsujin/dxvk` pinned to `167f9de161a4f1b71a5e53f6202ac3d241952ae1` (observed December 10, 2026). LDB's Bridge opcode contract comes from the existing pinned public `NVIDIAGameWorks/dxvk-remix` source at `9aa74f8dfad2188efbd0f717c64d9f8fa909787e`. No private game engine sources or extracts are included.

`scripts/prepare_c45_dxvk.py` refuses any other DXVK commit or drift in the two exact Bridge opcodes: SetRenderState 105 and SetSamplerState 117. It overlays three **new/modified** public-DXVK source targets in a disposable source checkout only:
- Copies `c45_bridge_receiver.h` and `c45_dxvk_receiver.cpp` into `src/d3d9/`.
- Adds `c45_dxvk_receiver.cpp` to the D3D9 DLL's Meson target.
- Adds a private receiver device marker `QueryInterface` branch to DXVK's own D3D9DeviceEx implementation.

This intentionally avoids an unofficial cast from an arbitrary Host D3D9 COM pointer to a DXVK internal C++ object. Only the exact customized DXVK DLL can attest the marker; otherwise the receiver refuses the device. The marker retains a matching COM AddRef/Release.

## What the actual DLL export does

The new `LdbDxvkQueryBatchV1` C ABI export returns a constant ABI v1 receiver only for matching ABI version and protocol fingerprint. The receiver accepts **Host-owned** `IDirect3DDevice9*`, expected Bridge object ID, raw unchanged PSCS Native bytes, record count and an array of UID/HRESULT results. It first validates an **entire** bounded 128-record group with no side effects, requires one device ID, Native lane 4, exact opcode/word count and available bytes. It validates device ownership by private QueryInterface marker, then calls the *concrete* DXVK D3D9DeviceEx implementation for SetRenderState or SetSamplerState, in original order. It records every completed UID/HRESULT. A C++ exception after partial application reports `PartialFailure`, and replay through the old Host path is **forbidden**.

**Crucial:** This first DXVK receiver deliberately calls its original SetRenderState / SetSamplerState routines, and those still perform their usual state validation/locking. It eliminates **external Host per-command COM virtual dispatch** in principle once wired, but does not yet eliminate DXVK frontend work or prove a speedup. It does NOT deserialize DXVK's C++ command objects between processes.

## Verification

**Verified DLL milestone:** [Windows x64 C45 build + load CI 48707119342](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48707119342) **passed**. The pinned public DXVK was compiled as a real MSVC Release x64 D3D9 DLL, the custom exported C ABI was found via `LoadLibrary`/`GetProcAddress`, and the test emitted `C45_LOADED_REAL_DXVK_DLL_EXPORT_PASS`. This proves the export/ABI works on a real DLL, **not** that a Host has invoked it with live rendering commands. This first passing run predated the fix for valid Bridge UID zero, so a new run is required before claiming the corrected receiver was compiled and loaded.

**Protocol correctness correction:** The pinned Bridge initializes `s_cmdUID=0`; C45's original preflight rejected UID 0 in error. Both the receiver and borrowed-prefix helper now preserve UID zero and eventual 32-bit wrap. The Win/Linux portable borrowed-prefix regression includes a UID-zero case.


The [C45 standalone real DXVK x64 build](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c45-dxvk-receiver.yml) checks out pinned public DXVK, applies exact source seams, attempts actual release D3D9 DLL compilation, and compiles a separate x64 test app that calls `LoadLibrary`, `GetProcAddress` and validates ABI acceptance/rejection. The test is GPU-independent: it checks a missing device is rejected; it **does not claim to execute real state setters without a D3D9 device**, and it is not a game benchmark. A compile-only or export-only pass is not a proof of gameplay correctness.

## Known integration blockers before LDB Host can use the export

1. **Keep the single Host reader:** Native PSCS is currently consumed by one `drainNativeScalar` callback per item. Changing this to a whole-batch handoff requires an *atomic native-prefix* lifetime under the existing block reader/credit lock; must not introduce a second independent shared-memory consumer.
2. **Mixed Native opcodes:** Only SetRenderState and SetSamplerState are supported. Any stream/indices/shader/draw/generic/upload record must terminate a candidate prefix **before execution**. A preflight rejection may fall back only if `executed=0`.
3. **Complete Host side effects:** The current Host handler records command histories, API-wait metrics, color-state observations and optional per-UID responses. Direct DXVK ingestion must preserve all these behaviors; in particular, it must not silently bypass `l4d2_color::observe`.
4. **Responses/faults:** Any Host `sendAllServerResponses` option must preserve the exact UID-to-HRESULT mapping. `PartialFailure` requires fail-stop, never replay. If the DXVK DLL export is absent, mismatched or disabled, use the existing single-record Host dispatch unchanged.
5. **Wire contract / safety:** The proof uses a pinned opcode mapping and local protocol fingerprint, **not** a final production version negotiation mechanism. ABI extension and compiler compatibility require an exact release fingerprint and no blind pointer lifetime assumptions.
6. **Performance criterion:** This initial receiver mainly tests whether a real DXVK library can host a batch ABI. To make the optimization truly worth the cost, a later version must reduce *measured* end-to-end Host+DXVK CPU time (for example by using a single state lock/dirty-state flush for a validated batch), rather than merely relocating the old loop.

**Go/no-go after the first real DLL build:** If DXVK compiles and loads, build a separate Host opt-in integration on the same experimental branch with a complete fallback and side-effect parity. If the compiler exposes major DXVK ABI assumptions, fix narrowly or stop. Do not install/benchmark this test DLL in the game before the Host integration and matched package exist.

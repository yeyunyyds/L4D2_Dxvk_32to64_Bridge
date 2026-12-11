# C47 — Live customized DXVK x64 D3D9 device semantic parity (software Vulkan)

**Status:** Test code and CI build requested; do not claim pass until the actual Windows run emits `C47_REAL_DXVK_STATE_TEST_PASS`. This is an isolated, non-installable laboratory probe. It does not replace the game Bridge and must not be treated as evidence of FPS gain.

## Why this test exists

C45 compiled a real patched DXVK DLL and confirmed `LdbDxvkQueryBatchV1` through `LoadLibrary`. C46 compiled the real x64 Host integration (matched x86 Client/x86 Host) while keeping direct mode default OFF, but has not exercised a *real DXVK D3D9 device*. C47 removes the next blocker using a software Vulkan ICD on a GPU-less GitHub Windows runner.

### Provenance and reproducibility

- Pinned public DXVK source: `doitsujin/dxvk@167f9de161a4f1b71a5e53f6202ac3d241952ae1`.
- Pinned public Bridge command enum: `NVIDIAGameWorks/dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e`.
- Uses **C45 v1**, not the incompatible ABI v2 prototype based on DXVK v2.6.1. No private game engine source is involved.
- [C47 Windows workflow](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c47-real-dxvk-device.yml) recompiles the same modified DXVK DLL from source and loads it in a dedicated x64 process.
- Installs **Mesa Lavapipe** as a software Vulkan implementation, pinned Vulkan SDK version in workflow; sets `VK_DRIVER_FILES` and `VK_ICD_FILENAMES` to the explicit x64 `lvp_icd.x86_64.json`. The software ICD removes hardware GPU availability as a prerequisite, but may differ in Vulkan extensions/driver behavior from the user's graphics card.

## Live device test contract

`tests/ipc-3.0/dxvk-direct/test_c47_real_device.cpp`:

1. Loads the actual modified `d3d9.dll` and resolves `Direct3DCreate9` and `LdbDxvkQueryBatchV1`. Rejects mismatched ABI/fingerprint.
2. Creates an actual hidden Win32 window and DXVK-backed `IDirect3DDevice9` on the software Vulkan driver. **This must succeed for a PASS.**
3. Reads initial `D3DRS_ZWRITEENABLE`, `D3DRS_ALPHABLENDENABLE`, and sampler stage 0 U/V address modes.
4. Applies a selected changed state through the **ordinary D3D9 COM setters**, records their readback and restores initial values.
5. Creates exactly four original 16-byte PSCS Native headers plus scalar payloads. The batch includes UID `0` and `UINT32_MAX` (legacy initial/wrap edge cases).
6. Checks that unknown Draw suffix, truncated body and wrong device object ID return without executing a prefix or changing the actual D3D9 state.
7. Applies the complete original batch through the exported custom DXVK receiver, checks `Status::Ok`, four UID/HRESULT pairs, and **the same state readback as ordinary COM**.
8. Executes a small, same-DLL/same-device CPU microbenchmark of four direct COM calls against the four-record batch. The printed microseconds **do not** represent GPU time, gameplay frametimes, or a result for the user's real game.

**Important:** This tests actual modified DXVK with a *test D3D9 device*, not the LDB Host process or the Client→IPC→Host pipeline. GPU pixel output, StateBlock, Reset, resources, Draw and optional Host replies still require separate integration tests before any game install.

## Go/no-go

- **If the test cannot create a device**: distinguish Lavapipe setup/ICD capability from patch-level DXVK failures. Do not promote a test merely because `LoadLibrary` passed.
- **If state readback differs**: stop; investigate concrete DXVK device mapping, HRESULT, state validation or resource lifetime. No in-game run.
- **If state parity passes but CPU work is unchanged**: do not automatically extend batch support to Draw. C45 currently invokes DXVK's original setters in a loop and is not a genuine DXVK private-state bulk update. Favor pre-UID state reduction or a single-lock private batch only after an attributable improvement exists.
- **If state parity passes**: next independent check is C46 real Host + exact C45 DLL with a controllable synthetic Client/Host stream, under the same observer and reader/credit lifetime. Keep default OFF until that is also proven.

## Install safety

The CI artifact and C47 test executable are not production binaries. Do not copy any of them into a stable LDB install; do not mix DXVK 2.6.1 ABI v2 with C45 2026 source ABI v1. Main and the previous backup branches remain unchanged.

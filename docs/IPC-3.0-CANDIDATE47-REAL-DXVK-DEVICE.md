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

## First real-device outcome and negative CPU evidence (2026-12-10)

[CI run 48710887606](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48710887606) **passed**, with actual output:
- `C47_REAL_DXVK_DEVICE_CREATED`
- `C47_REAL_DEVICE_STATE_PARITY_PASS uids=0,UINT32_MAX,1,2 records=4`
- `C47_SAME_DLL_MICROBENCH_ONLY groups=1600 calls=6400 baseline_us=36 batch_us=101`
- `C47_REAL_DXVK_STATE_TEST_PASS`

This is **real software-Vulkan-backed D3D9 state execution**, not merely the presence of an exported function. However, the historical first run used the set `0, MAX, 1, 2`, which contains the UID extremes but is **not a real modulo-32-bit wrap sequence**. A later test was corrected to `MAX-1, MAX, 0, 1`.

In this narrow CPU-only repeated-state microbenchmark, the C45 batch receiver took **101 μs** vs **36 μs** for four direct COM setters per group (~2.8× the elapsed time). This is neither a gameplay FPS result nor a rigorous confidence interval. It is a **negative signal** against the assumption that merely moving Host dispatch into a custom DXVK export is faster. The C45 receiver still validates every record, queries device identity and calls four original setters. A real Host reader may have different costs. Do not promote C45/C46 as a performance optimization based on this measurement.

[CI run 48711010432](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48711010432), with the corrected UID sequence, compiled the modified DXVK and the test harness but **failed inside the live-device step without emitting an application-level C47 success/failure marker**. The log is insufficient to attribute this failure to UID wrap, shader/Vulkan behavior or the test runner; do not silently label it a protocol regression or a passing run. A third run with runtime-only Vulkan provisioning [48711813169](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48711813169) independently reproduced the failure. Crucially, an isolated **same-DLL reuse run** [48712956512](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48712956512) used the **unchanged exact binary from the passing 48710887606 run** and emitted: `C47_PROCESS_ENTRY`, `C47_DLL_LOADED`, `C47_STAGE_ABI_PASS`, `C47_STAGE_WINDOW_PASS`, then exited `0xC0000005` (access violation) **inside `Direct3DCreate9`, before the D3D9 frontend/device was returned and before any Native batch record or UID was constructed/executed**. The UID-wrap change is therefore **not the immediate cause of this observed exception**. [Identical-DLL fast crash run 48713576266](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48713576266) definitively reports a **first-chance execute access violation at address NULL**, `code=0xC0000005 access=8 target=0`. It occurs after `C47_STAGE_WINDOW_PASS` but **before `C47_STAGE_D3D9_FRONTEND_PASS`**, during the call to the customized DLL's `Direct3DCreate9` export. It is **not caused by executing a Native packet or a UID wrap**, because neither occurs before this point. The immediate fault address is NULL, so it has no owning DLL; its caller's module/return offset and the null function pointer's origin are still undetermined. The test has now been extended to inspect the faulting x64 thread's saved stack return addresses, without suppressing the crash.

## Go/no-go

- **If the test cannot create a device**: distinguish Lavapipe setup/ICD capability from patch-level DXVK failures. Do not promote a test merely because `LoadLibrary` passed.
- **If state readback differs**: stop; investigate concrete DXVK device mapping, HRESULT, state validation or resource lifetime. No in-game run.
- **If state parity passes but CPU work is unchanged**: do not automatically extend batch support to Draw. C45 currently invokes DXVK's original setters in a loop and is not a genuine DXVK private-state bulk update. Favor pre-UID state reduction or a single-lock private batch only after an attributable improvement exists.
- **If state parity passes**: next independent check is C46 real Host + exact C45 DLL with a controllable synthetic Client/Host stream, under the same observer and reader/credit lifetime. Keep default OFF until that is also proven.

## Install safety

The CI artifact and C47 test executable are not production binaries. Do not copy any of them into a stable LDB install; do not mix DXVK 2.6.1 ABI v2 with C45 2026 source ABI v1. Main and the previous backup branches remain unchanged.

## Full Vulkan SDK control falsified the simple provisioning hypothesis

The [identical-DLL full-SDK control run 48718647412](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48718647412) **also failed** on Windows at exactly the same early stage, with `C47_VEH_FIRST_CHANCE_AV code=0xC0000005 access=8 target=0`, caller `d3d9.dll+0x1E3FAE`, after window creation and before returning from `Direct3DCreate9`. This reused the SAME previously passing DXVK DLL, installed full Vulkan SDK with cache and Lavapipe, and emitted the same native fault signature. Therefore **runtime-only versus full SDK installation is not sufficient to explain the crash**. A loader/driver function pointer or test-process ABI issue remains a hypothesis, NOT a confirmed root cause. No Native batch or UID reached execution in failing runs. The pinned-release MSVC linker map is being generated separately to identify the exact caller symbol/indirect call.

## C47 Vulkan Loader path root-cause candidate and repair

The CI linker-map run [48718701574](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48718701574) places the original `d3d9.dll+0x1E3FAE` return address inside/adjacent to DXVK's `vk::LibraryFn::LibraryFn()` constructor (nearest map symbol RVA `0x1E3F70`, delta `0x3E`; the MSVC map alone does **not** prove exact instruction identity). A later standalone loader check in [48719473597](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48719473597) reported `C47_VK_LOADER_DLL_MISSING win32=126`: in the same Windows CI software-driver environment, **`LoadLibrary("vulkan-1.dll")` failed** before DXVK device creation.

These observations form a specific, source-consistent explanation for the null execution: pinned DXVK's Vulkan `LibraryLoader` probes `winevulkan.dll`/`vulkan-1.dll`, leaves its proc pointer null if neither is loadable, and `LibraryFn` initializes global function pointers via `sym()` before `DxvkInstance::initVulkanLoader()` can check `getLoaderProc()!=nullptr`. No Bridge Native command is involved. We treat that as a **root-cause candidate until a corrected live run passes**, not as proof that all CI crashes are resolved.

The public Vulkan installation action documents placing its Windows runtime loader in `${VULKAN_SDK}/runtime/x64` rather than automatically registering it in `System32`. Commit [04b7880](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/commit/04b78801cb0295f7f551bed8e8ba5bc89b912e25) updates `scripts/run_c47_real_device.ps1`: find the actual x64 runtime DLL, prepend its directory to *only the child test process's* PATH, then demand an independent Vulkan global-function preflight pass before `Direct3DCreate9`. No system DLL, stable DXVK or game DLL is modified.

Re-running C47/C48 with this process-local loader fix is the verification gate. Do not infer throughput improvements from restoring a missing runtime DLL.

## Verified C47 recovery — x64 Vulkan Loader path and strict UID rollover

With process-local `C:\VulkanSDK\1.4.328.1\runtime\x64` prepended to PATH, [C47 fast matched-DLL CI #48723872446](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48723872446) and [full-SDK control #48723872404](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48723872404) both **passed real DXVK device creation** and emitted `C47_REAL_DEVICE_STATE_PARITY_PASS uids=MAX-1,MAX,0,1 records=4` and `C47_REAL_DXVK_STATE_TEST_PASS`. The independent Vulkan preflight now confirms that `vulkan-1.dll` resolves from that x64 runtime directory, `vkGetInstanceProcAddr`, `vkEnumerateInstanceLayerProperties`, `vkEnumerateInstanceExtensionProperties` and `vkCreateInstance` pointers are non-null, and layer/extension enumerations return success.

This confirms that the previous reproducible null execution in `Direct3DCreate9` was attributable to the **test process failing to find the Vulkan Loader**. There was no Native packet/UID issue. The original C45 batch receiver does preserve state readback and complete UID/HRESULT mapping across an actual modulo-32-bit rollover.

The same-DLL synthetic repeat-state benchmark showed **direct COM 41 μs vs parsed batch 174 μs** in the fast run, and **direct COM 38 μs vs batch 107 μs** in the full-SDK run (both 1,600 four-command groups, 6,400 setter calls). These extremely short, one-shot samples are *not* gameplay FPS or reliable performance inference. In particular, these C47 devices lacked `D3DCREATE_MULTITHREADED`, so DXVK's conditional device locking was inactive. C48 has a distinct multithreaded-device control.

SwiftShader in [control run #48723872364](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48723872364) **did not pass**: Vulkan loader preflight passed but DXVK exited with `0xC0000409` before the D3D9 frontend was returned. Its root cause remains unknown, and this failure does not invalidate the two completed Lavapipe state-parity passes.

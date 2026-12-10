# Candidate 10 — first real rendering closure

Candidate 09 [CI 48495560990](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48495560990) passed Windows SDK and Linux mock contracts. Candidate 10 stops expanding mock API coverage and adds a minimal independent x86-to-x64 renderer.

Client does not load or link a D3D9 backend. Host explicitly selects system D3D9 or an existing absolute path to a user-provided x64 D3D9 implementation (e.g. stock DXVK). Uses the real frozen production Commands enum for eight typed operations and scene/FVF controls, with two explicitly fixture-only opcodes for lease upload and completion. No guessed numeric D3D9 opcodes. Client uploads transformed diffuse vertices and 16-bit indices into the original UploadPool; Host creates real D3D9 VB/IB, locks/copies/unlocks, resolves IDs in its local two-resource table and calls actual public D3D9 methods through D3D9Backend. DrawPrimitive draws red, DrawIndexedPrimitive draws green into 64x64 A8R8G8B8 target; clear is blue. Host readback must match three interior/background pixels before sending completion. Client independently verifies the reply and final block credit. This is real graphics execution when a backend runs successfully, not LDB game integration or FPS benchmarking. No actual production resource map, arbitrary resource creation, reset or concurrent reply handling yet.

Windows CI builds both executables and attempts native system D3D9. A runner lacking a display/HAL may report backend_unavailable; this is NOT a rendering pass. Any other render error fails CI. Artifacts contain binaries, script, source manifest and render-result.json. Local test from extracted artifact folder:

python run_pscs_render.py --client render-client32.exe --host render-host64.exe --backend "C:\absolute\path\to\x64\d3d9.dll" --out evidence

Or use --backend system. Do not use --allow-system-unavailable for local validation; DXVK mode requires actual rendered pixels. No copying into L4D2 installation, no injection, no game/Steam launch. Stock DXVK DLL not bundled. No additional software downloaded or changed by the runner. Logs, exact binary and optional backend SHA256 retained. CI result pending. Frozen production patch/main unchanged.

Next: isolate deadline overhead in paired performance test and connect real production resource/lifecycle adapters. This closure tests the graphics boundary before integration, not AV or throughput claims. New core cannot replace all of LDB until generic operations, shared resource lifetime and reply contracts are satisfied.

# Candidate 14: wrong-role Host root cause

Run [48511193492](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48511193492) failed in first x64 Host startup pair. Client PID 2912 found DeviceClient2Server producer owned by alleged Host64 PID 6872, with published=1. Host emitted `C32_BRIDGE_FAIL RPC wait`, a Client-only fixture branch. Build log reported `The input line is too long. The syntax of the command is incorrect.` while switching vcvars.

Evidence strongly indicates the third role (nominal Host64) was built with x86 Client flags: previous workflow repeatedly called test_ipc_full.ps1 in one PowerShell process, growing its PATH and breaking the final MSVC toolchain switch. The exact PE machine was not collected in the failed run, so this is an evidence-backed hypothesis pending verification.

This commit isolates each role compile in its own powershell.exe -NoProfile -File process, asserts PE machine and optional-header magic before every cross-process test, and retains original strict single-producer ownership, 32 startup process pairs, and unchanged 432-case Full IPC regression. A genuine runtime double-writer is not waived or retried. Main and frozen backup/v1.3.8-pscs-compat untouched.

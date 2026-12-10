# Candidate 16: reproducible first native game build

Goal: build a test-only matched x86 Client / x64 Host / x86 fallback Host from
the actual production Client D3D9 and Host renderer files with eight native
typed PSCS commands, preserving the proven standalone compatibility path.

Candidate 15 [48519260154](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48519260154)
passed all 468 Full IPC cross-process pairs and the 32 startup pairs, and
compiled real x86 and x64 Bridge. It does not demonstrate real-game stability or
performance. Candidate 16 repeats all protocol-sensitive gates with the final
per-build hash before packaging. The build identity hashes both transport files,
production Client call-site file and Host dispatcher, plus Bridge Command
infrastructure, UploadPool, and original bridge patch. The original compatibility
build `ldb-pscs-compat-dev+ae5a96a12bde2767` remains distinct.

The script generates a receipt and invokes the existing Release three-binary
packager. The package is an Actions artifact, not a GitHub Release or a
published v1.3.8 build; no modification to main or frozen backup branch. Real
game test and Draw/Shader performance measurements are prerequisites to any
release decision. Status: CI results pending.

# M81 actual game-facing Shader v5 opt-in (research only)

The prior M80 real x86 Client/x64 Host/DXVK Shader v5 route works in
independent nine-mode Vulkan testing, but relied on a process environment
variable. That is not robust for Steam launching two independent processes.

M81 adds `experimental.m80ShaderV5 = True` in the same
`bin/.l4d2bridge/bridge.conf` read independently by x86 Client and x64
Host. Absent key retains M80's environment fallback for old CI; explicit
False/0 disables, unknown values fail closed and do **not** fall back to
the environment. Cached once per process, no per-Draw config read.

Game field experiment **also requires** `experimental.m78Profile = C`,
because S1 v5 consumes the existing M74/v4 resource-capable Direct route
and the M78 C profile enables C51/v3, C63/v5 uploads and M74/v4 texture.
Profiles A/B/C remain unchanged. Neither option changes stable v1.3.7.

Real paired-process M81 test must deliberately set all underlying environment
toggles to 0 while using `bridge.conf` C plus M80 Shader v5 True.
Only an actual Host count of 16 constants/8 v5 Draws, eight full-frame
programmable shader parity readbacks, Reset before/after, and a Host
`M81_SHADER_CONFIG_SESSION source=bridge.conf enabled=1 invalid=0`
receipt is acceptable.

**Not yet a passed game real-world test.** Until evidence and a research
candidate are packaged, don't overwrite the installed M79/M78 DLL.

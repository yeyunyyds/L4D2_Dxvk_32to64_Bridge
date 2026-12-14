# M105 P0 — full original Host64 0xfffc switch case in REAL native FIFO

Previous M tests separated evidence: #127 and #131 compiled the original
production Host64 guarded one-way finalizer; #132 physically executed only
the production `m105ResetAccepted` expression in an original x86/x64
HostOwner fixture. Neither executed the entire original Reset switch body.

This experiment uses the exact prepared and SHA-receipted original
`server/main.cpp` and existing M #127 source-locked `canary.patch`.
It extracts **the complete original 0xfffc case** between the actual
`0xfffc` and `CreateDeviceEx` switch labels, without modifying the extracted
body, and injects it inside the existing original C53 Host64 native test.
The native x64 *test adapter* supplies only the external Host game loop
variables (`rpcHeader.pHandle`, `currentUID` from the actual original
Bridge reader, `DeviceBridge`, `ServerMessage` and `Logger`) and selects
the real `originalGameOwner<M105Device>()` singleton rather than a local
owner. **No second original ACK** is emitted by the adapter: the extracted
production case owns the sole true-UID original 72-byte reply. The existing
native test still verifies real S3/COM retirement, original Pool return,
official DXVK261 Reset backend and x86 Source Writer reopening.

CI builds and executes TWO genuine original C53 independent process pairs
(PE32 Client32 / PE32+ Host64), with nonzero / first-zero original FIFO
startup modes. The canary macro is compiled **only inside this offline native
test**, not in the regular game Host source. Default production Host remains
`m105ResetPositiveGateEnabled=false` and returns S_FALSE.

**Scope**: the literal original production 0xfffc case source runs in an
adapter-host process, but this **does NOT launch the entire original
`server/main.cpp` game Host program**. Header source-device value is
supplied by a checked test adapter, not obtained from the actual game parser.
This does not establish user game runtime, implicit SwapChain/Depth cleanup,
ResetEx, new linked game backbuffer, DWM moving pixels, or frozen menu repair.
No game ZIP or stable v1.3.8/M100 modifications. The full game Host build
has previously compiled separately under M #131.

If native C53 full-case execution fails, preserve draft and fix only genuine
source/adapter inconsistencies; do not remove canary STOP/Pool/S3 checks or
invent ACKs to gain green CI.

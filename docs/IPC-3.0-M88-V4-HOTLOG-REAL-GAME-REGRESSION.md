# M88 — source-level fix for catastrophic C-mode logging regression

User's first M86 real-game tests (2026-12-12) approximate on-screen FPS:
A: empty 200 / horde flashlight OFF 50 / ON 34.
C: empty 100 / horde flashlight OFF 10 / ON 5.
**This is a serious 50–85% regression, not a usable performance mode.**

C logs from one 183-second game session: actual matched M86 build
`ldb-pscs-c53-host+9d5167ec39e2df3b`, Config C and Shader v5 False,
real M75 3,554,235 Direct Draw / 9,099 GenericScalar / 0 NativeScalar,
0 duplicate UID / 1 Reset. C63 Buffer Upload v5 = zero batches.

**Confirmed instrumentation defect:** original
`scripts/prepare_pscs_m74_host.py` emits
`M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED` once per
matching successful v4 Draw on x64 Host. Real user log emitted
**1,115,489 identical lines, over 89 MB total** in only 183 seconds,
peaking at 14,714 per second. This high-frequency synchronous logging
is in the very path intended to bypass Host replay! It is a plausible
major performance burden but **not yet sufficient to explain all 5 FPS**.

M88 is a source-locked, fail-closed Host-only overlay installed *after*
M85 instrumentation and *before* binary-source freeze. It removes the
per-Draw M74 `Logger::info` block entirely. It retains real Direct
execution, original resource preflight, M75 bounded Draw/UID counters,
and M85 bounded post-execution v3/v4/v5 attribution. Does not alter
DXVK 2.6.1, x86 Client, IPC wire, Resource logic, or defaults.

New CI must rebuild matched Bridge and run genuine 3-mode A/C/v5
cross-process full-frame Reset/UID parity, with source rejection tests
for missing markers/duplicate markers/missing M85 counts, and assert
actual Host logs contain **zero M74 per-Draw markers**. Use the same
pinned S3 official 2.6.1 DXVK DLL and existing M85 typed counters.

**Never conflate M88 software-Vulkan correctness with user-game FPS
recovery.** Actual C game test, same map and load, is still necessary
before claiming performance improvement. M86 remains an immutable
unmodified baseline; its C profile is not suitable for repeat benchmark.

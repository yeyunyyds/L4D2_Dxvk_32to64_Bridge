# M105 P0 — genuine DXVK261 failed backend Reset, original x86 Writer stays sealed

2026-12-14 · **Research-only, default-OFF.** This complements M #127's
source-compiled original production Host64 `0xfffc` finalizer canary, not a
replacement for a production Host switch runtime integration test.

## Why this is a distinct test

Previous M #107 / #119 original Client32 ↔ Host64 physical FIFO tests
successfully execute an authenticated `0xfffd` HostOwner/S3 registration,
`0xfffc` original producer STOP / returned UploadPool loans, one-way
HostOwner S3/COM retirement, exact 72-byte original ACK and real official
DXVK261 backend Reset S_OK, then reopen the source Writer. That **positive**
does not establish that a *failed* backend Reset still blocks future commands.

An old Host epoch can already be irreversibly revoked before backend Reset.
If the backend then fails, reopening the original x86 Writer would allow
old-era Native / Typed / Direct commands to escape, or report success without
a valid host resource/SwapChain lifecycle.

## New implementation

- `scripts/prepare_m105_p0_backend_failure_fixture.py`: source-locks exact
  existing M full-HostOwner native C53 fixture. It changes **only the
  post-ACK test**: actual loaded official DXVK261 Device9 receives an invalid
  `Reset(&invalidResetParams)`, not a fabricated HRESULT; source requires an error
  return and sends that real HRESULT under original `backendUid` response.
  Host never waits for a fake resumed Native command.
- Client checks its genuine original FIFO `backendUid=resetUid+1` and failed
  reply. It requires that `m105CompleteOriginalBackendResetAfterReply(...,
  false, ...)` rejects reopening, does not execute source receipt disarm,
  keeps reset-frozen receipts, does not advance another UID and leaves the
  original barrier sealed/poisoned.
- `scripts/run_m105_p0_backend_failure_test.py` launches actual distinct
  Windows x86 Client32 and x64 Host64 processes with different source GUIDs
  and both supported FIFO first-UID orderings. It verifies separate role
  exit status, one old HostOwner/S3 revocation, actual backend failure, no
  resumed publisher and absence of inherited positive-reset labels.
- A dedicated Windows 2022 CI reuses the previously proven official DXVK261
  binary and software Vulkan stack; no second renderer rebuild. A portable
  source contract test guards the staging anchors and negative evidence.

### Explicit boundaries

This is an actual two-process original-FIFO negative in a **test-specific
handler**. It does **not** execute the original production Host
`server/main.cpp` Reset switch, and it does **not** test a valid-argument
Reset that fails naturally due to device loss. `Reset(&invalidResetParams)` deliberately
exercises an invalid request failure. At pinned DXVK261 source revision
`2b1a284f`, `ValidatePresentationParameters()` dereferences its pointer,
so `Reset(nullptr)` would test a potential AV, not the intended HRESULT.
Using a non-null copy of valid `D3DPRESENT_PARAMETERS` with
`SwapEffect=D3DSWAPEFFECT(0)` reaches its explicit `D3DERR_INVALIDCALL` case. If the real DXVK261 returns success or
crashes, CI must be RED and the test or backend investigated. Negative result
does not itself repair the frozen game.

The actual production Host switch's x64-only macro from #127 remains OFF in
normal builds. No new player ZIP, changed original IPC wire, M100 ABI,
stable v1.3.8, Mode0/1/2 or performance test. No gameplay/DWM pixel proof.

## Remaining M gates

1. Run actual original production Host64 `0xfffc` case with real source STOP,
   loan double-frontier and S3/COM retirement (not merely a lookalike test
   handler), and strict partial-commit failure behavior.
2. Verify correct backend `Reset` and `ResetEx` successful restoration,
   same-session new native UID, rebuilt implicit SwapChain/backbuffer
   references and changing real GPU-backed frames.
3. Validate stale ACK, outstanding Pool loan, S3 COM pin/Release busy,
   competing Client publication and independent S4 displayed-frame changes.
4. Only after native gates pass, package one default-OFF opt-in reset canary
   with source receipts, hashes and rollback, then request approval for
   one controlled menu-only Mode0 game run.

### Negative-proof truth labels

The earlier successful native test inherited two misleading printed flags from
its positive parent fixture (`backend_reset_real=1` and
`native_after_reset_uid=1`) despite genuine `D3DERR_INVALIDCALL` and no
postfailure command. The new negative fixture explicitly replaces both with
`0` and fails CI if either stale positive label survives. The actual
backend **call** still executes; `backend_reset_real=0` here means backend
Reset success was not achieved, not that the function was skipped.

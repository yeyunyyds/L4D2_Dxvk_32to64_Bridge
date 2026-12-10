# Candidate 20 — narrow Host RX spin and native hot-path convergence

Status: experimental-only, no v1.3.8/main promotion. This is a small follow-up to Candidate 19, not a new transport architecture or claim of faster gameplay.

## Observed baseline and hypothesis

- On the same 2026-12-10 field-test archive, C19/C32 recorded 36 mean FPS in the high-load flashlight scene versus 35 for C19/C8 and 31 for stable v1.3.7/C8. Empty-scene C19/C32 was 167 versus stable 208. Each condition has a single reset statistics window, so these are observations, not reliable confidence bounds.
- The isolated Host receiver-spin experiment showed material C32 wake benefit when raising Host spins 128 to 512; at C8 the effect was negligible. Increased spin consumes Host CPU and may worsen CPU contention.
- Hypothesis for this patch: avoid paying the C32 Host spin policy for lower batches, without sacrificing the C32 experiment. There is **no proven explanation** yet for the large empty-scene PSCS regression.

## Scope

1. Keep Client/reply receive spin at 128.
2. On the experimental Host MessageQueue receive path, use 512 only for batch `>= 32` and 128 otherwise (including C8/C16). No new config, worker, timer, protocol or mapping. This follows *configured* batch size, not a dynamically inferred per-scene switch.
3. Decode native opcode body-word count once in `validNative`, retaining exact nonzero word-length validation.
4. Keep the original Channel::data(Block&) access. A proposed const-block reference reuse was withdrawn after the first x86 Host compile failed; ownership lock, bounds validation, dispatch order, full-block credits and fault path remain unchanged.
5. Preserve all eight native API sites and the generic/lease/reply fallback. Maintain the matched x86 Client / x86+x64 Host build identity and three-binary packaging.

No change to `main`, frozen `backup/v1.3.8-pscs-compat`, DXVK, game files, render quality, VAC-risk assumptions or original evidence.

## Verification gate

- The push triggers the native full-IPC regression and matched three-binary package workflows. Require the original process-pair, startup, x86/x64 Release compile, packet/lease/reply, package hash and build-ID checks to succeed.
- This stage does **not** establish FPS gains or regression removal from synthetic CI alone.
- Next real-game A/B: at least three matched repetitions for stable v1.3.7 C8, previous C19 C8/C32 and new C20 C8/C32 across empty, crowd flashlight-off, and crowd flashlight-on, with freshly reset statistics, raw frame times and per-process CPU. Compare low frames and frame-time tails; the saved monitor history is not a fresh run.
- Preserve exact exception logs. Existing PSCS `0xc0000005` exit observations and shared `1x1 DXT1` allocation errors remain unresolved and are not silently reclassified as fixed.

Rollback: restore all three matched Candidate 19 binaries. Never mix different experimental build identities.

## Corrective build note

First C20 build [48538243770](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48538243770) failed the host32 C++ compile because a proposed reuse passed a const Block to an API requiring Block&. That microchange was reverted in the follow-up patch; no runtime results were obtained from that failed workflow. Do not infer performance from it. The next CI must qualify the corrected script before any user test.

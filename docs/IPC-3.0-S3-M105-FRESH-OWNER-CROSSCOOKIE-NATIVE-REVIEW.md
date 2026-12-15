# S3 M105 new 0xfffd fresh Owner — two independent real Registries, Pin cookie ABA and second-Reset frontiers

**Scope**: additional native S3 resource-lifetime regression for M #177/#180 second original C53 `0xfffd`, after M's source-level Host COMMIT and x86 reoffer were fully compiled, while M #181 is independently preparing one default-OFF original game ZIP. This intentionally does **not** reproduce M's costly dual-PE/official261/package build.

## Difference from existing #155 proof

S3 [#155](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/155) already proves true original Host Ledger + actual S3 Registry + Client Receipts cross-Reset token ABA and single COM Pin/loan frontier. **That fixture resets one Registry in place** and deliberately keeps its session nonce and hostDeviceId constant to make the deviceEpoch token field bear all identity separation.

M's current original second `0xfffd` Host code instead creates a **new** `OriginalD3D9S3Device` with its own **new** `VerifiedDeviceRegistry` and `M105VerifiedBinding`, and the new Host Key must have fresh sessionNonce and hostDeviceId. Each binding's numeric `nextCookie` starts from one, and each fresh Registry may also mint Slot=1, Generation=1. Thus the old and new owners can **legitimately have the same source handle, Slot/Generation and Pin cookie numbers**, without sharing authority. This additional test intentionally stresses that different physical-owner scenario.

## Native integration verification

`tests/ipc-3.0/direct-span/s3_m105_fresh_owner_cross_cookie_reset.cpp` compiles the actual current M `m102_registry.cpp` and actual `m102_m105_verified_adapter.h`, original `m105_host_source_lifecycle_receipts.h::Ledger`, and `m102_m105_original_host_loan_fence.h`. It uses COM-like AddRef/Release stand-ins (not D3D9 game COM). Test sequence:

1. Install old real Registry + old Ledger in epoch 1; original source ID `0xf0000001` produces Token Slot 1, Gen 1 and native additional COM AddRef.
2. An independent new Registry object exists, but no new HostSession/Client source is armed until old original Host closes its own `HostLoanFence`, returns true original credit in the test, and drains old S3 Pins. A genuine old Pin blocks the first one-way finalizer **before** old Ledger mutation; the second runs once after release.
3. Install new Ledger over the **second Registry**, with fresh sessionNonce, hostDeviceId, epoch 2 and the same `0xf0000001` original source. New Token has **the same Slot=1 and Generation=1**, but a new Epoch. The old API cannot register or Pin under new key; the new API cannot resolve an old token.
4. New Pin cookie is numerically 1, just like a saved stale old Pin cookie. Passing that old cookie into the new API fails on **Host DeviceId and native COM object address**; passing the live new Pin to the old API fails. Wrong-key calls also refuse. **Neither failure releases the new native COM owner nor consumes the new Pin.**
5. The new epoch's second original Host LoanFence/Reset must itself refuse new borrowing once closed, refuse finalizer until original credit returns, and **return Busy before any mutation** while its verified new Pin remains alive. Finally the actual new API releases its Pin, then the new Ledger retires its native COM owner exactly once and its S3 Registry advances to epoch 3. Both original COM stand-ins finish at their initial native refcounts.

**[Actual Windows MSVC x64 + Linux GCC x64 native CI #49486000806 — terminal 2/2 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49486000806)**. This is a distinct added test+workflow/doc only, no production changes, so it does not require a second full C53 original binary build.

## Important limits and handoff

- The fixture synthesizes authenticated Host UID/old Reset and new original Offer credentials. It **does not** execute genuine game Host `m105CommitOriginalNextEpochAtSameOffer`, Client Reset/ResetEx second sender, real DXVK261 S3 new V2 draw, or a live Release callback from the game. A newly constructed second Registry alone is *not* proof the Host global endpoint is installed.
- It tests **native S3 boundary correctness**, not game pixels, DWM, GPU completion, FPS/P99, source all-Draw denominator, or a game ZIP. The M #177/#180 original dual-PE source CI, the M #181 one-package build and the separate S4 actual pixel/PresentMon gates remain authoritative for their own layers.
- It does **not** assert a previously observed user bug. The proven boundary is protection against wrong-owner/ABA release and second-Reset Pin/Loan race under a proper authenticated new key.
- M owns whether to merge this additive P1 evidence and when to authorize an experimental game package. Stable v1.3.8/M100/original FIFO/Draw hotpath remain unchanged.

Suggested M acceptance: include this S3 test in the CI coverage inventory of the next original Host lab candidate; do not rerun old #155, #163 or Mode0 native/game tests. On a real Mode1/2 test only one original package and unified logs are needed; inspect actual S3 live new epoch counters separately from old retired owner.

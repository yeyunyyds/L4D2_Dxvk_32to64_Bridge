# S2 M105 — Client Reset/ResetEx reconstruction readiness regression

## Decision and tested scope

Central #29 instructs S2 to supply a minimal regression and repair recommendation, while M alone changes the production path. Original IPC1 remains suspended by #108; no algorithm or player package changes.

M current source at review start: `3dcfa07b0f45eded0c6a575168f94d3c96a2d124` (original C53 physical Reset header admission). Relevant source blobs are unchanged from the initial #140 audit: LDB patch `cdd599d95f3df9e01b5abf9aab7c8f413b3dfed9`, M create-device/Reset stage `207911aaa3b10fc3d2241b992b3e725f7b553839`. Upstream original Client translation unit blob `1abdf202102af7b252f46a4b96f5b3ed0ac091e2` at NVIDIA `9aa74f8dfad2188efbd0f717c64d9f8fa909787e`.

[CI #49440230448](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49440230448) **terminal SUCCESS**, tested `4841612e5b130ac6460a23c909231b668b77d076`. The script downloads only the pinned upstream Client file and applies the actual tracked LDB patch to that file, extracts the real Reset and ResetEx completion callback and real initImplicitObjects dispatcher text, and compiles both with controlled dependency test doubles. The M stage's insertion of authenticated writer completion before the callback is source-audited. This is not a full prepared C53 translation-unit compile or actual game DLL/Host execution.

## Results

| Each source variant | Healthy | Global Bridge unhealthy during implicit operation | Backend reject |
|---|---:|---:|---:|
| Actual callback + actual ClientState | 4 pass | 10 expected false-ready outcomes | 4 pass |
| Proposed in-memory result-bearing callback gate | 4 pass | 10 reject Ready, return DEVICELOST | 4 pass |

Both Reset/ResetEx, with and without auto depth stencil, are covered. The exact dispatcher calls SwapChain, RenderTarget/Backbuffer and conditional Depth in order. For each injected dependency fault the shared test Bridge becomes unhealthy, **without** invoking ClientState.failTransport. This is a distinct failure mode from initial #140's explicit failTransport injection. The old callback is void; complete publishes Ready and returns S_OK after the fault even when transportFailed remains false. The proposed callback tests actual health after reconstruction, marks transport failure, and returns false; candidate complete does not mark Ready or return S_OK. The healthy control confirms the writer is allowed to emit rebuild commands while Ready is false.

## M recommendation (not a committed production patch)

Keep the existing exact same-UID backend Reset S_OK writer permission transition; do not delay the writer reopen until after new Link messages, which require it. Separate writer permission from local Client readiness.

1. Treat implicit reconstruction as a result-bearing callback; reject if actual original DeviceBridge::healthy() is false after rebuild (the current real implementation checks gbBridgeRunning and both queue health states). Require appropriate new local object state and handle exceptions/partial reconstruction in actual production code. Avoid declaring success on a void callback alone.
2. In ClientState, failure during callback or a reported callback failure must keep Ready false and return D3DERR_DEVICELOST. A Ready query must not report true after a detected transport failure. Do not convert successful backend Reset into proof of completed Client reconstruction.
3. Preserve source-token quarantine and no resurrection. If reconstruction fails after writer reopening, do not reuse old-epoch objects or issue normal Present; choose the existing transport-failure recovery/teardown path. Do not introduce an unconditional retry or additional per-Link ACK in this proposal.
4. The illustrative in-memory candidate checks health at the end; it does not short-circuit every intermediate operation, validate actual wrapper allocations/COM ownership, or prove Host receipt of each Link. M must make those decisions and use the actual same-session new Link/Backbuffer/Depth/Present evidence with S1/S4. A subsequent asynchronous failure can still occur; this minimal regression is not a cross-thread atomicity or complete recovery proof.

No assertion that any injected failure happened in the frozen game. No actual full Client32/Host64 process, official DXVK pixels, FPS or player authorization. The first remaining gate is full original program rebuild and real Host consumption of new Link messages under the authenticated new epoch. No duplicate native extracted-case tests are requested.

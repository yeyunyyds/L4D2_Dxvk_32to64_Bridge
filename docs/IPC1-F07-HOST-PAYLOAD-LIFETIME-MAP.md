# IPC1 F07.7 — Host payload lifetime map

**Branch:** `research/ipc1-f07-monotonic-credit-lab`  
**Purpose:** static admission review of the F06 Host adapter against F07's separate ring/lease model. This is not a runtime proof or an integration patch.

## Reviewed source

The Host-side behavior below was reviewed in the F06 source-convergence patch at `research/ipc1-full-port-surface-parity:patches/l4d2-bridge.patch`, specifically the hunks under `ProcessDeviceCommandQueue()` for VB/IB Unlock, Query GetData, volume/surface transfer, and the F03 reserved-data pin helpers. This patch is a diff against the pinned DXVK source, so the hunk context names the relevant upstream function and command. Before coding an adapter, re-check these paths against the exact prepared source tree and immutable source identity.

## Lifetime matrix

| Path | Payload origin | Host/backend action | CPU source lifetime established by reviewed code | What remains unproved |
|---|---|---|---|---|
| VB/IB Unlock, ordinary blob | IPC data queue, obtained by Host `get_data(&data)` | Host validates pointer span, calls backend `Lock`, copies bytes into returned `pbData`, calls `Unlock`; command processing then advances | The input payload is read during `copyBuffer`; it is not passed to D3D as the IPC pointer. | Whether backend Lock memory is direct GPU memory or staging; whether Unlock queues later work; GPU completion/fence and device-loss behavior. |
| VB/IB Unlock, reserved SharedHeap span | SharedHeap allocation + validated offset/length; Host pins via `pinRead` | Same Lock → copy → Unlock sequence; `unpinRead` follows Unlock, including error paths | The source allocation stays pinned through the CPU copy. The pin does not extend to GPU completion. | Same backend/GPU questions; pin bookkeeping correctness across crash/reset needs runtime tests. |
| Query GetData response | Host-local aligned scratch populated by backend `pQuery->GetData` | Response carries HRESULT; blob is created only for `hresult == S_OK` and copied from scratch before scope exits | Scratch lifetime covers the response blob copy. For `S_FALSE` or failures, no result blob is sent. | Query backend semantics under actual D3D9 runtime, result-type/size coverage, device loss and cross-process response lifecycle. |
| Surface/volume upload or readback | Serialized client blob / Host backend lock region, depending on direction | Patch shows row-aware copies for surfaces/volume and ATI pitch handling; backend Lock/Unlock surrounds the copy | Where code copies row-by-row before Unlock, CPU IPC source is consumed before that handler proceeds. | Exact per-command direction and pitches must be revalidated against prepared source. Backend ownership after Unlock and GPU completion are unknown. |
| Other blob-bearing calls | Varies by command | No blanket inference is safe from the VB/IB and Query examples. | Unknown until each command is traced from message decode to final read/copy. | Full opcode coverage, failure paths, retries, pin release and backend retention. |

## F07 integration consequences

1. A transport lease must remain valid until the Host has completed its final CPU read from the ring. For the two VB/IB source paths above, that boundary is the end of the copy into backend-locked memory, not merely command dequeue and not GPU completion.
2. Do not keep a ring borrow alive until GPU completion unless the backend actually retains the ring pointer. The reviewed VB/IB path copies into `pbData`, so the ring lease can end after the copy. Backend ownership of `pbData` is a separate D3D contract.
3. Query output is an independent direction: backend writes Host scratch, then Host copies scratch into the response transport. A request-side lease says nothing about response-side storage lifetime.
4. A ring's CPU lease test proves only that the modeled consumer does not overwrite bytes while a modeled borrow is active. It does not prove the production Host uses the same boundary, nor D3D/DXVK staging, asynchronous GPU ownership, or fence completion.
5. Unknown payload paths block a blanket claim that F07's lease design is ready to replace IPC1. The integration gate is per-opcode source tracing plus a real x86-client/x64-host fixture that exercises queue wrap, delayed copy, shutdown, backend errors, and response publication.

## Admission gate

Before a real adapter is considered:

- enumerate every blob/reserved-span opcode and identify its last CPU read;
- document pin/borrow acquire and release on all success, failure, timeout, and peer-exit paths;
- establish whether any pointer escapes the Host handler or survives a backend call;
- for any escaped backend pointer, cite the relevant DXVK/D3D implementation contract and test fence/device-loss behavior;
- verify response payloads independently from requests, including Query `S_OK` with data and `S_FALSE` without data;
- keep the original IPC1 transport untouched and the F07 variant under a distinct versioned profile.

## Status

Static review only. F07.6's five CI jobs validate the standalone CPU ring/lifetime laboratory, mixed-bitness process interaction, lifecycle cases, and source isolation. They do not run DXVK, D3D9, the Bridge adapters, or a game. No GPU lifetime or gameplay claim is made.

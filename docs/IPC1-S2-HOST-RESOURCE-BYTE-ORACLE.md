# S2 IPC1 physical Host resource-byte oracle — research-only

## Verified native milestones

- **118-byte real Host source-parity acceptance: GREEN.** Windows [CI #49259969959](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49259969959), tested Git SHA `259b5c68c8c7b8483801197d1065740e8b58c9dc`, terminal **SUCCESS**. All three independent exact checksums match (48 B VB, 6 B IB, 64 B Surface) and three original Host UID observations strictly increase. Native SHA matching was preserved while backing up and restoring the pristine Host EXE. Artifacts: matched original, **NOT-PLAYER-READY** Client32/Host64 ID `16737626615`; trace/receipts ID `16736633643`.
- **Original full compiled Device + reply proof:** same run confirms actual same-GUID original NVIDIA Client32↔Host64 handshake, Host D3D9 device creation, original resource calls and final Host create HRESULT fence (also verified by prior CI #49242343350).
- **Reduced-ring genuine full Client DLL ↔ Host EXE stress: GREEN.** [Windows CI #49260692898](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49260692898), tested SHA `3e0c488b5a68413f030b8259c79f61a6e8e1005f`, terminal SUCCESS. Lab config `clientChannelMemSize=1048576` and `useSharedHeap=False`; **12 real VB uploads × 256 KiB**, each followed by a real original Host create HRESULT reply. Original Host reader cursor observed **3 actual wraps**. All **3,145,846 logical source bytes** matched (12 large VB uploads plus 118 B initial samples); all 15 observed Host resource UIDs increase. Original NVIDIA seven IPC files unchanged and pristine Host EXE hash restored after optional source-only observer. Matched ORIGINAL lab binary artifact ID `16736858950` (NOT PLAYER READY); diagnostic artifact ID `16736469559`. Marker `IPC1_S2_REAL_ORIGINAL_CLIENT32_HOST64_DATA_RING_WRAP_PASS`.

## Purpose and provenance

This experiment checks **actual consumed data** in the genuine compiled NVIDIA-original IPC1 x86 Client32 DLL → x64 Host64 EXE path. It does not change seven upstream NVIDIA IPC transport source files, the original queues, semaphore, Command ctor/dtor or UID wire representation.

Run two **separate** trials, never mix their evidence:

1. **Pristine lab pair**: exact upstream seven-file transport; original LDB outer non-transport adapter, no resource logging observer. Confirm same session GUID, original SYN/ACK/CONTINUE, Host D3D9 CreateDevice, three resource upload calls and real Host Create reply. Original compiled Host binary SHA is recorded by the paired-binary receipt.
2. **Observational lab Host**: after pristine build+proof, add read-only calls in nontransport staged `bridge/src/server/main.cpp` at exact original VB/IB memcpy and LDB Surface success paths, then recompile x64 ONLY. The pristine x64 EXE is backed up and restored byte-for-byte afterward. Actual test fixture x86 Client DLL remains unchanged. This trace binary is **not** a player-ready drop-in and **not** an identical binary to the pristine Host.

Source staging: `scripts/ipc1_s2_stage_host_resource_trace.py`. Fixture: `tests/ipc1_s2_real_d3d9_resource.cpp`. Oracle: `scripts/ipc1_s2_real_d3d9_resource.py --trace-host <test-only-exe>`. The workflow must prove pristine Host SHA was restored, all seven source Git blobs remained exact and each test uses a fresh random-GUID sandbox and matching Client/Host logs.

## Independent expected data, derived from x86 fixture source

`fillBytes(ptr, n, seed)` defines each byte as `(seed + 17 * byte_index) & 255`. For Surface rows, each of the four logical 16-byte rows has independent seed `0x31 + row`, ignoring pitch padding. Python derives these three FNV-1a 64-bit checksums independently from test data, not from Host logs.

| Host consumer | Exact payload | Seed | Original handling |
|---|---:|---|---|
| `IDirect3DVertexBuffer9_Unlock` | 48 bytes | `0x21` | original NVIDIA `DeviceBridge::get_data`/shared heap → Host `memcpy` |
| `IDirect3DIndexBuffer9_Unlock` | 6 bytes | `0x52` | original NVIDIA `DeviceBridge::get_data`/shared heap → Host `memcpy` |
| `IDirect3DSurface9_UnlockRect` | 64 logical bytes, four rows | `0x31 + row` | unchanged original IPC source, with *LDB outer Host* validated `l4d2_upload::copyRows` and backend UnlockResult |

The trace MUST show exactly one VB, one IB and one Surface payload in this order, all 118 expected bytes, correct sizes, and strictly increasing **Host-observed original command UIDs**. Extra/missing events, wrong checksums, stale/duplicate/decreasing UID, different GUID, missing original Host CreateDevice and absent final Client fence must fail. The negative selftests deliberately corrupt each class before native execution.

## What this does not prove

- Host data **source** parity does not prove GPU VRAM storage or visible pixels after backend copies. In particular, Surface `l4d2_upload::copyRows` retains its own success semantics, and is an LDB application-layer confound.
- Strictly increasing Host-side UIDs do not yet independently correlate all x86-command emission UIDs or validate reverse replies except the real Create/HRESULT fence already checked.
- Single 118-byte fixture does not force the original 96 MiB client data queue to wrap. No reader-credit behavior or long-duration high-pressure safety is established by the resource sample.
- S3 independent source-exact original no-reader failure already demonstrates an **expected** finite-timeout fail-open overwrite risk. This control is not silently repaired inside the NVIDIA original algorithm: blocking real stress evidence is required to bound any safe trial.
- There is no game install authorization, actual pixel/FPS claim, M105 screen-freeze conclusion or release. Keep all such experiments outside stable v1.3.8 and M105.

## Original NVIDIA default parameters versus deliberately adverse tests

The pinned NVIDIA original `bridge/src/util/config/global_options.h` declares
`clientChannelMemSize=96<<20` bytes (96 MiB **total channel**, not
96 MiB usable data ring after command-queue overhead),
`clientCmdQueueSize=3072`, `clientDataQueueSize=3072`,
`commandTimeout=1000` ms, `commandRetries=300`,
`infiniteRetries=False`, `disableTimeouts=True`, and
`useSharedHeap=False`. These are **original source defaults**, not measured
game runtime values. The original `GlobalOptions::getSemaphoreTimeout()`
returns the raw `commandTimeout` value, and original
`NamedSemaphore::wait()` uses that timeout even though
`getCommandTimeout()` returns zero if `disableTimeouts` is enabled.
Therefore the specific original `syncDataQueue` reader-credit wait loop
remains retry-bounded in its normal finite-retry configuration; one must
not infer safety from the default `disableTimeouts` flag.

A separate **test-only** x64 Host deliberately stalls 1500 ms just before
reading the first 256 KiB original VB Unlock payload while the original
x86 Client issues 12 unpaced uploads. The adverse profile explicitly sets
`clientChannelMemSize=1048576` (1 MiB), `useSharedHeap=False`,
`disableTimeouts=False`, `commandTimeout=25` ms,
`commandRetries=2`, and `infiniteRetries=False`. It has a bounded
external watchdog. This is **not** the default game configuration.
Expected-negative acceptance requires an authentic same-GUID Host stall
AND original Client source logs showing overwrite warning, exhausted
reader-credit retries and the original misleading post-exhaustion
"resolved" continuation; a plain hang/crash is not sufficient evidence.
The result must be reported separately from normal wrap success and
does not authorize gameplay.

## Next acceptance gate after healthy real wrap success

Healthy-reader wrap and its byte parity now have full native evidence. Next: force a bounded stalled/non-reading actual Host and test whether the **unchanged original writer** times out and fails open, recording exact logs and per-command UID/response behavior. S3 source-exact independent negative already demonstrates old unread blob overwrite under timeout; a reproduced full-DLL/EXE negative must be classified as unsafe original behavior, not green safety. Also check malformed resource rejection and reverse UID reply under failure; no user game or FPS claim.
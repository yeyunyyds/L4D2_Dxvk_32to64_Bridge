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

## Verified original 96 MiB native Client32 ↔ Host64 default-pressure results (2026-12-14)

**[Windows CI #49267025379 TERMINAL SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49267025379)** at tested source SHA `9831bbdce8ce8ea64a859c50e18c4d7fd4011486`, original NVIDIA seven transport Git blobs unchanged, pristine x64 Host SHA restored before artifacts. Both scenarios run the original x86 Client D3D9 DLL and separate actual x64 Host executable under a matching newly generated GUID and original `SYN/ACK/CONTINUE` session. Exact staged source defaults and config non-overrides are verified by `assert_original_default_profile`, including 96MiB Client total channel, 1000ms `commandTimeout`, 300 retries, `disableTimeouts=True`, `infiniteRetries=False` and `useSharedHeap=False`.

- **No Host delay (default-profile positive):** genuine 27 × 8MiB VB Lock/Unlock uploads, every one followed by a real Host Create HRESULT/UID reply. Independent test-only **nontransport** Host consumer byte hashes match 226,492,534 logical bytes (all 27 large VB uploads plus the original 118-byte VB/IB/Surface sample). Original Host actual data-reader cursor **physically wraps 2 times**; Host resource UIDs strictly increase. `IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_NATIVE_RING_PASS`.
- **Host short delay + recovery (separate default-profile positive):** separately built lab Host pauses 1500ms before the first actual 8MiB original VB data consume; unique begin/end markers required. On resumption, the real Client32 exits0, completes all 27 original Create HRESULT replies, records **2 actual Host reader wraps**, and all **226,492,534 bytes** again match independent expected values and ordered UIDs. `IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_DELAYED_HOST_RECOVERY_PASS`.
- **Source-exact original fail-open (separate LAB expected negative):** the real x86 Client ↔ x64 paused Host reproduces source overwrite warning → exhausted retries → original “resolved” continuation, with a **different** deliberately reduced 1MiB / 25ms ×2 short-retry profile. `IPC1_S2_REAL_ORIGINAL_DLL_HOST_STALL_FAIL_OPEN_EXPECTED_NEGATIVE`. It is NOT a default-profile safety failure claim.
- **S4 independently auditable raw data:** native evidence artifact `ipc1-s2-original-native-evidence-49267025379` ID **16741900253** now includes actual `real-host-stall-*/**/*.log`, the default-pressure and recovery raw session logs, and per-session SHA receipts. Matched original Client32/Host64 binaries artifact ID **16740489902**, **NOT PLAYER READY**. S4 #110 will separately attest log hashes.

**Scope:** These are CPU-side original IPC resource bytes and source-defined Host replies, **not rendered pixels/FPS**, not an unpaced default-channel simultaneous producer/consumer stress guarantee, and not a prolonged or permanently non-reading default Host safety result. The user/game test and DXVK 2.6.1 paired package remain blocked pending rejection of malformed Host replies and default indefinite-stall outcome.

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

## Source-default wrong-UID reply rejection and TRUE unpaced backlog gate

**Verified wrong-UID native response refusal:** [Windows CI #49268118860 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49268118860), tested `709e876dd46bf9a32aa96a9c25dbd56006bde8bd`. Same original physical Client32 DLL / Host64 EXE, 96 MiB original source-default queue and wait configuration. Separate test-only Host changes only the first 48B CreateVertexBuffer application-level reply's UID to `currentUID + 1`, keeping original NVIDIA transport/response Command intact. The original strict `Bridge_Response` waiter on x86 **rejects** the UID; the native fixture returns exit code 9 at the exact CreateVertexBuffer call and real client logs absence of a matching response. The original Host x64 binary is restored by SHA. This is **successful detection of a forged reply, not positive rendering**. All previous default 96MiB 226,492,534-byte healthy and 1500ms pause/resume tests remain green; 1MiB finite retry fail-open is a separately retained expected-negative. Physical S4 audit raw logs and receipts: artifact ID **16740119516**; matched pristine original PE32/PE64 binaries ID **16741687753**, strictly NOT PLAYER READY.

**Native source-default UNPACED full DLL↔Host proof: VERIFIED GREEN.** [Windows CI #49269347993 TERMINAL SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49269347993), tested commit `a28dde1bcc07721407ae403c61038ba69033d0ce`. The real PE32 Client32 executed 27×8MiB D3D9 VB Lock/Unlock submissions with **no per-upload Host reply**, only the final original Host Create HRESULT ACK; full original 96MiB source-default data channel, 1000ms timeout, 300 retries and no shared heap. Physical PE32+ Host consumed **226,492,534 exact bytes**, **2 original Host data-reader wraps**, 30 ordered Host consumer UIDs, Client exit0, **no reader-credit retry exhaustion**. Original seven NVIDIA IPC source blobs unchanged, original x64 Host SHA restored after optional test-only byte observer. CI marker `IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_UNPACED_NATIVE_PASS`. Matched original **NOT PLAYER READY** DLL/EXE research artifact ID **16742895462**; auditable source and OS logs evidence artifact ID **16741887864**. This outcome is for an *actively reading* Host and cannot be extrapolated to a delayed or stuck Host.

**Next combined risk gate IN PROGRESS:** repeat the exact same 27×8MiB unpaced Client sends, but independently test-only pause the real x64 Host **1500ms just before first 8MiB data consume**, verify unique Host pause/resume markers, final original Host reply, all 226,492,534 bytes, 30 monotonic original Host UIDs, and at least two physical reader cursor wraps. The original 96MiB channel and all real NVIDIA transport/wait parameters remain source default. The separate `--delayed-host` trial has an external 105-second watchdog; if it stops progressing, report bounded watchdog loss of progress and retain raw evidence, never call that permanent deadlock or actual overwritten bytes without proof. Do not release player packages or claim FPS from this testing.

**Baseline UNPACED default-channel trial design (now validated GREEN as above):** `tests/ipc1_s2_real_d3d9_resource.cpp --default-unpaced` publishes 27×8MiB original x86 D3D9 VB Lock/Unlock uploads on the true 96MiB source-default channel. Unlike the existing positive test, it performs **no per-upload Host Create HRESULT fence**: only one original final Host Create reply after all 27 data sends. The strict `scripts/ipc1_s2_default_unpaced.py` gate demands a fresh same-GUID real session, all 27 original Client Unlock markers in order, final authentic original Host Create reply and Client exit0, exactly 30 Host consumer hash records with independent 226,492,534-byte content/UID proof, and at least two actual original Host reader cursor wraps. It rejects an original Client reader-credit retry exhaustion. The external bounded watchdog records the x86 process and progress/log SHA evidence and returns a **failed gate** upon timeout; watchdog timeout alone must **not** be called a permanent deadlock or actual transport data corruption. This trial is distinct from the paced success and from the deliberately reduced 1MiB finite-retry negative. The workflow `.github/workflows/ipc1-s2-nvidia-original.yml` runs it under Windows with all original seven transport Git blobs pinned and only test-only Host source byte observations; raw OS logs and JSON receipt are in evidence artifacts only. **Treat its result as pending until the exact latest CI run is terminal.**

## Remaining acceptance before any player candidate

The source-exact small-ring fail-open native original failure is proven and retained. Full default 96MiB **healthy and 1500ms delayed reader** recovery, physical byte parity/UID, and strict wrong-UID rejection are also proven. The unresolved admission is unpaced default-channel simultaneous producer/consumer pressure and prolonged no-reader liveness/failure propagation, followed by actual GPU output validation and S4 independent artifact SHA verification. If native default unpaced stalls, distinguish bounded watchdog lack of progress, actual finite retry exhaustion and physical data corruption; do not publish a player DXVK2.6.1 package or claim FPS safety solely from paced success.

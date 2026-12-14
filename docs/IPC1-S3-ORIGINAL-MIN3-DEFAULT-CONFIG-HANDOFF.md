# S3 IPC1 — smallest verified ORIGINAL NVIDIA circular wait and default-config mapping

**Evidence:** [actual Windows x86/x64 native CI #49266679225 (TERMINAL SUCCESS)](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49266679225), and [upstream source-locked layout/default mapping CI #49267156848 (TERMINAL SUCCESS)](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49267156848). Latest three-Command workflow additionally clarifies that **no blob corruption was observed in this particular minimal sequence**. Parent [S3 PR #112](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/112). S3's earlier 1200-command source-exact exercise [#49261331881](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49261331881) found the same circular wait at ordinal 30 under a faster original Writer and slow Host; this handoff **replaces that large reproduction with only three real NVIDIA original Commands**.

## Source and executable scope

- NVIDIA upstream **exact** `NVIDIAGameWorks/dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e`, original seven transport blobs plus six original deps verified and left untouched. Compiler uses the original `IpcChannel`, mapped NVIDIA shared memory, original 12B Header command queue, `DataQueue`, `NamedSemaphore`, exact NVIDIA `Bridge::Command` ctor/dtor/inline upload, `syncDataQueue`, `Bridge::get_data` and original NVIDIA Host `server/main.cpp` post-command credit-release block. Test private class binding and finite `GlobalOptions` timeouts are **not part of the game DLL**.
- Real separate Win32 **PE32 x86 writer** and PE32+ **x64 Host** native OS processes; entire command byte content/UID/data end-cursor checked by the x64 original Host. Original bytes and algorithm never patched. Two variants differ in only the Host's **C1 read timing**, not source or data.
- Scope excludes actual linked S2 x86 game `d3d9.dll`, actual x64 game Host `L4D2Bridge64.exe`, D3D9 VB/IB/Texture creation, real displayed pixels, GPU output and performance. No player install/build or FPS claim.

## Minimal reproducer: 3 original Commands, 168 uint32 data words

**Original S3 native fixture config:** `WriterChannel(name, memSize=1024, cmdQueueSize=8, dataQueueSize=0)`. Original atomic command ring reserves `12×8 + 256 = 352` bytes; original DataQueue receives `1024 - 352 = 672` bytes = **168 32-bit words**.

| Original Command | Blob bytes | Exact end-of-command DataQueue cursor | Why it matters |
|---|---:|---:|---|
| C0 | **4** | **3** | Real Host consumes UID + size + blob and publishes `serverDataPos=3`, replacing initial **-1** sentinel. |
| C1 | **604** | **156** | UID + size + 151 blob words; leaves only 12 words before ring end. |
| C2 | **124** | **31** after wrap | UID + size plus 31 blob words: original `syncDataQueue` wants to wrap before C2 destructor can publish its Header. |

**Why a 2-Command attempt was rejected:** The original Channel initializes `serverDataPos=-1`. A would-be first wrap with no prior successfully consumed command has a **negative sentinel** and differs from the genuine C0-consumed `serverDataPos=3` condition; the initial two-Command native attempt **failed its expected negative assertions**, not the production original transport. The invalid two-Command source/workflow have been **removed** from S3. Do not claim two Commands suffice; three are **the smallest independently validated physical reproducer**, not a universal mathematical minimality proof for arbitrary payloads.

**Paced GREEN** (actual x86 Writer + actual x64 Host): C0 published → Host consumes C0, advancing real reader pos3 → C1 published → Host consumes C1 advancing pos156 → C2 original `syncDataQueue` sees protected future wrapped cursor31 and already-consumed `serverDataPos=156`, proceeds without waiting → original destructor publishes Header C2 → Host consumes C2 and its original reader cursor wraps to pos31. **Real Client32/Host64 exit0; all exact bytes, 12B Header cursors and original UID sequence 0,1,2 match.** Native marker `IPC1_S3_ORIGINAL_NVIDIA_MIN3_PACED_SOURCE_EXACT_TWO_PID_PASS`.

**Late-reader original conditional RED**: C0 published and **Host really consumes C0**, publishing real `serverDataPos=3`. C1 published but Host temporarily holds off C1. Writer starts C2; original source `syncDataQueue` computes wrapped future position31 with original batch start156 and still-observed server pos3, enters `handleOverwriteCondition` and writes original protected `clientDataExpectedPos=155` and `serverResetPosRequired=true` **before** C2 destructor/12B Header publication. Host observes that actual marker, then reads/byte-checks C1 and advances its real original shared reader cursor to 156; however it **has not crossed its own read wrap**, so `serverResetPosRequired=true` remains. The **verbatim original NVIDIA Host post-command code refuses semaphore release** even though `serverDataPos=156 > clientDataExpectedPos=155`, because the reset flag is still set. Host needs C2 to be published to cross the wrap and clear the flag. Writer cannot publish C2 until original waiting code receives release. That is an **actual original source circular wait**. The test-only `getCommandRetries=2` and semaphore timeout 70ms cause original waiting to give up after ~234ms; the original source returns without a hard failure and then C2 is published/consumed correctly. Real separate OS processes both exit0 as an **expected-negative observation**, not proof of safe asynchronous throughput. Native markers `IPC1_S3_ORIGINAL_MIN3_X86_CIRCULAR_WAIT_EXPECTED_NEGATIVE`, `IPC1_S3_ORIGINAL_MIN3_HOST64_CIRCULAR_WAIT_ATTESTED`, `IPC1_S3_ORIGINAL_NVIDIA_MIN3_CIRCULAR_WAIT_SOURCE_EXACT_EXPECTED_NEGATIVE`. This 3-Command case **did not observe blob corruption**; the earlier independent no-reader fail-open negative [#49229529621](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49229529621) did separately show old-blob overwrite in a *different* withheld-read sequence.

## Exact source-authority default and laboratory mapping

`scripts/ipc1_s3_minimal_default_config_mapping.py` locks **eight original upstream source/config Git blobs**, including `bridge.conf`, original `config/global_options.h`, `util_ipcchannel.h`, original atomic queue's 256B extra requirement, and original shared `DataQueue<uint32_t>` layout. It emits strict machine-readable JSON for S3's tiny test, S2's **1 MiB laboratory override**, and original NVIDIA default. The three-Command **position mapping** obeys the original source, but only the **168-word small-ring** profile above was **executed as real Win32/Win64 MIN3 RED/GREEN**.

Original NVIDIA Channel data capacity, with no invented second ring:

```text
command_bytes = 12 * clientCmdQueueSize + 256
data_ring_words = (clientChannelMemSize - command_bytes) / 4

C0:  4B   -> reader and writer cursor 3
C1:  4 * (data_ring_words - 17) bytes
     -> writer cursor (data_ring_words - 12)
C2: 124B  -> expected reader cursor 31 after wrap
C2 batch start = data_ring_words - 12
clientDataExpectedPos = data_ring_words - 13
```

| Profile | Channel memory | Command slots | Data ring words | Theoretical C1 blob size |
|---|---:|---:|---:|---:|
| Proven S3 native small case | 1,024 B | 8 | **168** | **604 B** |
| S2 LAB-only case | 1 MiB | 3,072 | **252,864** | **1,011,388 B** |
| NVIDIA original source defaults | 96 MiB | 3,072 | **25,156,544** | **100,626,108 B** |

**Important**: last two C1 sizes are **math-only source layout mappings, not successful D3D9 allocations, not real-game repro**. A ~96MiB D3D9 VB may fail resource validation or GPU memory pressure; do not allocate it just because it appears in this table. S2 has **already proven** a true original DLL/EXE healthy-reader **1 MiB lab** using **12 × 256 KiB VB uploads**, 3 actual ring wraps, full **3,145,846 logical bytes** verified in [#49260692898](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49260692898) — that run has a full original Host Create HRESULT barrier each upload and **does not** exercise the unsignalled C2 circular-wait situation.

**Default timeout caveat**: NVIDIA original `getCommandTimeout()` is modified by `disableTimeouts` (default True), but the real original `getSemaphoreTimeout()` returns the underlying **`commandTimeout` directly**, and `NamedSemaphore::wait()` uses `getSemaphoreTimeout()`, not `getCommandTimeout()`. The original default `commandTimeout=1000ms`, `commandRetries=300`, `infiniteRetries=false`, and `useSharedHeap=false` can be changed in `bridge.conf` or dynamically by runtime state. Do **not** infer that `disableTimeouts=True` alone makes this original semaphore wait infinite. The MIN3 source-observed 234ms finite test-only retry expiration is **not** the production original wait duration.

## S2 actual DLL/Host acceptance instructions (do not duplicate an entire sidecar)

1. **Use S2's real compiled x86 Client DLL and actual x64 Host EXE**, source/PE identity manifests, same GUID `Bridge_Syn→Bridge_Ack→Bridge_Continue`, actual Host resource memcpy byte observer and resource Create-reply fence. Preserve unmodified original seven transport sources and their Git hashes.
2. Record the **effective** configuration used by each independent native process: `clientChannelMemSize`, `clientCmdQueueSize`, `clientDataQueueSize`, `commandTimeout`, `commandRetries`, `disableTimeouts`, `infiniteRetries`, `useSharedHeap`. Do not confuse the 1 MiB **LAB override** with the 96 MiB **original defaults**, or default `getCommandTimeout` with original semaphore timeout.
3. Start from **already green S2 12×256KiB, with per-round real Host Create fence**. For S2's specific unpaced slow-reader extension, advance the original reader to a **real non-sentinel** position before starting the stress; then buffer several outstanding commands and log actual pre-wrap state: original `serverDataPos`, `clientDataExpectedPos`, `serverResetPosRequired`, writer `s_curBatchStartPos`, pending command Header ordinal, whether real Host cursor can wrap and whether original semaphore was released. Keep physical stage wait bounded externally; never alter the NVIDIA algorithm to make the test green.
4. Discriminate: **(a)** sustained correct forward progress with independent Host byte/UID/order evidence; **(b)** explicit timeout/failure signaled to caller with no silent writes; **(c)** original producer/consumer circular wait before Header publication; or **(d)** unauthorized write after retry exhaustion / wrong Host bytes or UID. Negative/corruption must be an explicit failure gate that blocks a player package, **not an FPS candidate**. Do not treat a Host Create HRESULT after a delay as evidence of all prior data unless the concrete original Host memory bytes/UID have been attested.
5. If default 96 MiB practical stress is expensive, use **bounded real D3D9 resource chunks**, not a theoretical near-96MiB single blob. Gate any default-setting claim on the exact original data-ring cursor and legal D3D9 semantics actually observed. If S2 has no real OS slow-reader synchronization / matched telemetry, report that as **UNPROVEN** instead of assuming the theoretical mapping behaves like a real game.

**Ownership:** S2 builds the **one** actual user-installable candidate after full linked-native acceptance and later physical game frame smoke; S4 independently audits source+artifacts+negative gating; M separately owns M105 frozen-frame P0 and production integration. S3 supplies this minimal executable reproducer and source map only. No stable v1.3.8 changes, no M105 changes, no player game test at this S3 stage.

## Late coordination: S2 already observed the original fail-open warning in a true linked native Client/Host session

**Do not ask S2 to repeat its completed test:** [S2 genuine PE32 Client DLL ↔ PE32+ Host EXE CI #49265753955 (EXPECTED NEGATIVE source test succeeded)](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49265753955) already physically observed real x86 D3D9 burst of 12×256KiB VB updates, test-only x64 Host stalled 1500ms, original warning → finite retry exhausted → **original source prints resolved and proceeds**. That case had **1 MiB laboratory ring, commandTimeout=25ms, commandRetries=2, disableTimeouts=False**, not default NVIDIA/game settings; and did **not** independently attest an old-blob byte mismatch. Its proof is genuine full linked DLL+Host rather than S3's source-exact standalone fixture. S3 MIN3 contributes something different: a **three-real-Command minimal original source credit circular wait**, with raw Host progress marker 155, flag still set and **Header C2 not yet published**, plus a clear Host-consumed paced pass. S2's actual configured default 96MiB recovery (27×8MiB, etc.) and independent evidence remain the next real gate.

**Independent S4 evidence rule:** S4 [reported](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/108#issuecomment-7695795704) that the earlier S2 lab negative's **raw per-session stall logs were absent** from the archived diagnostic artifact although its strict receipt passed; the S2 branch has started adding those exact logs. Until the actual SHA-matched Client32/Host64 stall log bytes are present in a new terminal run, S4 rightly treats the *raw-evidence audit* as blocked (not original NVIDIA source test failure). S3's own native MIN3 raw process receipts are in the terminal Windows CI artifact. All three cases must remain separate in any player approval: **S3 isolated circular wait; S2 linked 1MiB source fail-open; S2 not-yet-proven default 96MiB safe recovery.**

# IPC 3.0 C63–C64 — Real Host batching of dynamic VB/IB Unlock packets

**Branch:** `experimental/ipc-3.0-pscs`. Experimental-only; `main`/release unchanged. The existing Bridge x86 IPC wire format and v3/v4 DXVK exports are preserved. **Runtime default OFF**, explicitly enabled only by `LDB_C63_BUFFER_UPLOAD_V5=1` and only if the matching DXVK x64 DLL advertises the independently negotiated `LdbDxvkQueryBufferUploadsV5` ABI.

## Why C62 alone was not sufficient

C62 already passed actual modified DXVK execution with 19 ordered dynamic VB/IB updates, four full pixel-equivalent cycles, `D3DCREATE_MULTITHREADED` and a single internal device lock. But C62 exercised **only** the x64 DXVK receiver and an x64 local test—not the actual x86 Client's Lock/Unlock packets. C63 adds the missing real Host ingress.

## Real source-locked Host implementation (C63)

`scripts/prepare_pscs_c63_host.py` is applied to a **prepared, disposable and pinned public Bridge checkout after C53**, and before the normal matched-release source freeze. It does not rewrite upstream code in this GitHub repository. It carefully inserts a new conditional branch **after the real LDB Host** has validated its original resource identity and type, reserved-data references, SharedHeap allocation bounds, and readable payload pointers. It preserves `DeviceBridge::pinRead/unpinRead`, `l4d2_upload::pointerSpan`, structured fault handling and the existing scalar `Lock→copyBuffer→Unlock` code, rather than reverting those safeguards to an older public Bridge sample.

The Host processes every original x86 Unlock as follows:

1. Existing Client payload decoding validates and resolves borrowed or shared data. All source pointers remain valid until the original read completes.
2. If v5 opt-in is present, and the buffer is a real dynamic `D3DPOOL_DEFAULT` VB or IB, with supported flags/offset/length, enqueue an owned **copy** of the bytes, original resource ID, kind, offset, flags and UID. No x86 or PSCS pointer survives the reader's block-credit return.
3. A single growable Host byte arena holds all updates; vector capacity persists between flushes. This eliminates a separate heap allocation per tiny Unlock in the batching logic.
4. The ordinary Host-side Buffer `Lock` packet is only a no-op. It is explicitly allowed between Unlocks. Any other command—including Native Draw, Create/Destroy, GetDesc, SetStreamSource, resource readback, or Reset—is a hard barrier: all earlier pending uploads flush first.
5. Do not hold a batch across a Client idle period: at the **end of the current already-published PSCS block**, flush before waiting for another message. Under bounded count/byte limits, flush as soon as capacity is reached.
6. At flush, resolve fresh resource IDs from the actual x64 Host's `gpD3DResources` map. Read the first resource's D3D9 device identity and pass owned typed refs and stable payload bytes to the actual DXVK v5 receiver synchronously. v5 QI/GetDevice, bounds, flags and strong COM retention preflight all incoming updates before writing anything.
7. Once a packet has been consumed, **no fallback replay** if the Native submit fails or partially applies data. The Host stops with an explicit fault rather than duplicating writes. Any unsupported packet can use the original safe scalar handler **after flushing prior pending work**.

No speculative IPC reordering, pointer pass-through, or GPU memory direct sharing is implied. C63 **does not yet eliminate DXVK's per-update staging/copy logic**, only repeated public D3D9 Lock/Unlock dispatches and per-update device lock acquisition within the v5 batches.

## Verified C63 source gates

[Standalone Windows x64 queue CI #48763766795](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48763766795) passed: owned IPC byte lifetime even after source overwrite, interleaved VB/IB order, mandatory barrier flush, invalid flags/bounds, stale map, capacity limits and partial-execution no-replay.

[Actual x86/x64 Bridge Release CI #48763579880](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48763579880) passed after changing the Host overlay to retain LDB's existing protected Unlock path. Matched Host x64, Client x86 and Host x86 all compiled successfully. **This confirms the Host integration compiles; it does NOT yet prove the v5 path ran in a cross-process session.**

## C64: strict actual paired-Bridge A/B correctness gate

`test_c64_real_bridge_dynamic_upload.cpp` runs as an authentic 32-bit synthetic D3D9 application using the matched x86 Bridge DLL, which launches the matched x64 Host. Every cycle creates fresh dynamic DEFAULT-pool VB and IB, then sends exactly 19 ordered updates: two DISCARD writes and 17 one/two-byte NOOVERWRITE updates. After the writes, it issues ordinary D3D9 indexed/non-indexed triangle Draw and reads back the full 128×128 surface; an actual Reset occurs between cycles 3 and 4.

`run_c64_real_bridge_dynamic_upload.py` invokes two separate actual process roots on the same custom x64 DXVK v5 binary: ordinary Host scalar Unlock and C63 v5 opt-in. It enforces the exact target-process config; an actual x64 Host log and `session-info.txt` with `role=host-x64 bits=64`; correct modified x64 backend load; **eight** full-frame pixel count/hash matches; a genuinely successful Reset in both; and opt-in-only Host receipts **before and after Reset** from a batch of **more than one** Unlock in the same DXVK v5 submission.

Evidence required for success is the terminal `C64_REAL_BRIDGE_V5_DYNAMIC_VB_IB_UNLOCK_RESET_PARITY_PASS` and both `C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS` and `C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS` in the x64 Host log. If the Client/Host replays every upload individually or the experiment silently runs system D3D9, it must fail.

[Actual C64 end-to-end CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48763838987) is the decisive gate. Until it finishes green with the receipts, **real cross-process v5 aggregation and performance improvement are not proven.** Even a passing C64 would prove synthetic pixel correctness, not L4D2 in-game FPS or an optimized GPU data transfer count.

## Next high-payoff work after correctness

Instrument average updates/batch, bytes/batch, aggregate staging bytes, v5 submit CPU time and IPC block-copy cost. Run original vs v5 same-scene in-game pressure A/B and compare low FPS. Only then decide whether adding a merged dirty-range DXVK upload protocol is worthwhile. Preserve DISCARD epoch boundaries, NOOVERWRITE promises, and all resource visibility barriers—never merge across a Draw.

## First C64 A/B attempt — **FAIL, correctly rejected false positive**

[Actual paired-process CI #48763838987](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48763838987) completed **failure** on the strict live v5-host receipt gate. Both modes launched the verified real x64 Host and custom DXVK, completed normal Reset, emitted all eight full-frame readbacks (`4753` colored pixels and identical `10b4dc659320d365` frame hash), and exited with code zero. However, the opt-in Host did **NOT** emit either `C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS` or its post-Reset counterpart. This is not a v5 success; the test appropriately rejected it.

The precise source-level cause is now identified in the original reader's already-frozen implementation: every call to `MessageQueue::finishRead()` clears `m_current=false` after consuming **one** record, even if the same published block still contains additional records. The initial C63 `c63HasPublishedTail()` incorrectly tested `m_current && m_recordsRead<block.records`. As a result, the Host treated each Unlock as end-of-block and flushed any buffered single update immediately, defeating C62 batching. This is an ownership/cursor interpretation bug, not a DXVK buffer upload or pixel parity bug. Corrected experimental commit `96581334` tests `m_recordsRead!=0 && m_recordsRead < block.records` instead; the original reader resets `m_recordsRead=0` at the exact end of the block.

The corrected real A/B must still pass and log **multi-Update v5 execution before and after Reset** before declaring C64 complete. The first run also shows the importance of strict, separate Host-side proof: pixels alone would have given a false optimization claim.

## Host-side aggregate performance instrumentation

The C63 opt-in Host now emits one `C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY` at the end of the real device command queue: `batches`, `updates`, `bytes`, `multi` (batches with two or more Unlocks), `singleton`, `max_batch`, and `native_submit_ms` (QPC-measured synchronous Host-side v5 upload processing). All counters are per true x64 Host session and record **completed v5** uploads only. This read-only diagnostic is not a claim of GPU upload reduction or FPS improvement. The extra per-batch clock calls occur only with the explicit v5 opt-in, not in the existing default-off Host path.

## Second C64 publish-boundary cause and exact Client opt-in fix

A separate check of the pinned public fork's `ipc_full/message_queue.h` found that `MessageQueue::pushExternal` unconditionally calls `commit(true)` with a comment explaining that all blob/pointer commands *force* IPC publication. Original VB/IB `Unlock` sends a blob/pointer payload through this path. Therefore, even with the correct Host reader cursor, **every Unlock could be individually published**, preventing any multi-record Host batch, even though the x86 Client log reports `ipcBatchSize=32`.

C63 now source-locks and changes this **only in its explicit experimental overlay and only in the x86 Client compiled with `REMIX_BRIDGE_CLIENT`**. If `LDB_C63_BUFFER_UPLOAD_V5=1`, and the configured batch size is above one, an external `IDirect3DVertexBuffer9_Unlock` or `IDirect3DIndexBuffer9_Unlock` uses the normal `commit(false)` scheduling, obeying the existing bounded `m_batch` and 1ms deadline logic. Every other external record still uses original immediate `commit(true)` publication; ABI, record layout, source data and Host v5 strict opt-in remain unchanged. Opt-in disabled retains the original behavior byte-for-byte.

This introduces a separate **cross-process lifetime and latency** gate. The Client must keep upload descriptors/leases alive across deferred publication, Host must respect prior ordering and prevent indefinite idle, and real C64 must show both v5 multi-record Host receipts plus full frame parity before any improvement is claimed. The [follow-up run](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48766789802) is the integration proof.

## Third Client publication gate discovered in real C64 failure

[Actual C64 run #48767135724](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48767135724) completed the true x86→x64 Host→DXVK v5 experiment, but **correctly failed its multi-Unlock proof**. Its downloaded real x64 Host log (`bridge-host-x64.log`) recorded `C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=152 updates=152 bytes=736 multi=0 singleton=152 max_batch=1 native_submit_ms=0.148500`. Eight real frame hashes and Reset were otherwise identical to ordinary Host mode. This directly proves that *v5 executes in the real Host, but no interprocess coalescing occurred*.

The second client-side opt-in patch to MessageQueue and StreamWriter by itself does **not** resolve a third, higher-level publisher: the pinned real LDB `DeviceBridge::Command::finish()` computes
`force = !ldb_c32::asynchronous(m_command) && !canDeferInlineShaderConstants(m_command)`.
Original VB/IB Unlock is not in the asynchronous allowlist and is not a shader-constant setter. Therefore it *unconditionally sent* `force=true` to MessageQueue, negating the prior deferral. This is now fixed by source-locked overlay `scripts/prepare_pscs_c63_host.py` on the original `src/util/util_bridgecommand.cpp`: with explicit C63 opt-in, configured queue batching, and **no per-command server-response requirement**, dynamic VB/IB Unlock may set `force=false`. All other commands retain their old force-publication status. The original Client source hash is added to the matched build and overlay manifest so the change is auditable.

No claim of a successful *multi-record* C64 path is made until a corrected run logs both pre- and post-Reset v5 multi-Unlock receipts and an aggregate `max_batch>1`. In this feature branch C63 is opt-in, all other paths default to their original schedule.

## C64 DONE — authentic paired x86/x64 DXVK v5 upload aggregation and Reset parity

[Windows paired-process CI #48870130400](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48870130400) finished **SUCCESS** and its uploaded `c64-ACTUAL-X86-X64-HOST-V5-UNLOCK-RESET-48870130400` artifact includes the original two x64 Host logs, matched-session info and `c64-results.json`. Verified actual Host receipts in experimental mode: `C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS` and `C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS`; the ordinary Host has neither. Both modes completed genuine Reset and all eight 128×128 full frames match `10b4dc659320d365` with 4753 colored pixels.

Original x64 Host aggregate: `C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=8 updates=152 bytes=736 multi=8 singleton=0 max_batch=19 native_submit_ms=0.052100`. This confirms **152 logical Unlock writes were still executed, but in eight batches of 19** with a single DXVK device lock per batch. These values are session-specific: the measured `native_submit_ms` is the sum of synchronous Host calls on software Vulkan and cannot be interpreted as an FPS gain.

The third missing Client publication barrier was `DeviceBridge::Command::finish()` treating VB/IB Unlock as synchronous by default; a separate explicit C63 opt-in allowlist fixed it. The original Client command source is now fingerprinted in the matched build. Fast real x64 Host/x86 Client Release CI #48870130425 passed. **C64 correctness and true aggregation are now complete; C65's 19-to-2 byte merge remains separate and is not yet active in the real Host.**

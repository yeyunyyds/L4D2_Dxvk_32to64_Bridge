# IPC 3.0 C66 — real Host 19→2 dynamic VB/IB DXVK upload merge

**Experimental branch:** `experimental/ipc-3.0-pscs`. This is a **separate, opt-in** evolution of the actual green C63/C64 cross-process upload pipeline. No changes to release `main` and no automatic enablement in L4D2.

## Ground truth and why C66 exists

[Authentic C64 paired Windows CI #48870130400](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48870130400) passed and its two x64 Host logs prove: ordinary D3D9 replay vs custom DXVK v5 upload batching, 8 matching Reset-spanning frame hashes `10b4dc659320d365`, 4753 colored pixels each. The actual Host v5 aggregate was `batches=8 updates=152 bytes=736 multi=8 singleton=0 max_batch=19 native_submit_ms=0.052100`. The device still executed all 152 individual dynamic Lock→copy→Unlock operations; C63 saved repeated public D3D9 calls and device-lock acquisition.

[C65 original real DXVK test](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48767135724) independently proved that, *for a restricted sequence*, the same nineteen ordered buffer updates can be reduced to two DISCARD initialization writes with exact pixel parity. That was local x64 DXVK only.

## Host integration: C66

`scripts/prepare_pscs_c66_host.py` runs **after** C63, before the matched source freeze. It copies `c65_discard_patch_coalescer.h` into the same disposable public Bridge Host build. The new code is gated by **both** `LDB_C63_BUFFER_UPLOAD_V5=1` and `LDB_C66_MERGE_UPLOAD_V5=1`; without both, the previously validated C63 v5 dispatch is unchanged.

At each already-owned, already-resolved C63 batch, C66's conservative CPU coalescer accepts only sequences in which each touched buffer starts with a `D3DLOCK_DISCARD` write defining the full initialized interval subsequently modified; each later write must be a same-ID/same-type `D3DLOCK_NOOVERWRITE` patch wholly inside that initialized interval. There must be no Draw, readback, resource mutation or other observable command boundary between them—C63 flushes the upload batch before every such operation. Any repeated DISCARD, unknown flags, partial or out-of-bounds update, missing resource map, etc., rejects compaction and executes the original C63 ordered v5 batch instead. All original Host COM pointer checks and DXVK v5 preflight remain in place. No Client IPC pointer survives until merging.

If merging succeeds, C66 creates Host-local v5 descriptors with the exact final bytes and original typed x64 Host COM objects; its original 19 logical records can become two actual DXVK updates. The DXVK receiver reports **actual** processed writes, which C66 verifies before acknowledging all 19 original logical commands to C63; any failure after partial execution **stops without scalar replay**. The Host records actual vs original write counts, merged and fallback batches, and distinct pre/post-Reset real 19→2 receipts.

## Strict actual end-to-end proof (not yet declared)

`scripts/run_c66_real_bridge_merge.py` launches **three independent real** x86 synthetic D3D9 clients against the matched x64 Host and custom DXVK: ordinary replay, C63 batches, and C66 merged batches. Each performs 8 cycles around an actual Reset with 19 interleaved dynamic DEFAULT-pool VB/IB writes per cycle and full-frame readback. The run **fails** unless all modes have identical full-frame hashes; the latter two modes each show 8×19 Host-level batching; and the merged-only Host log shows original 152 writes → actual 16 v5 DXVK writes, eight 19→2 batches, no ineligible fallback, and pre/post-Reset receipts. No artificial proof based solely on a pixel match is accepted.

[Real C66 integration CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48874556743) and independent fast Host Release build [#48874740393](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48874740393) are the experimental verification gates.

**Limitations:** The synthetic nineteen-write sequence is deliberately constructed to satisfy the strict DISCARD/NOOVERWRITE pattern. Real L4D2 may not have the same proportions, and C66 does not claim a real-game GPU upload improvement or FPS increase until a measured, same-scene L4D2 A/B run quantifies how many unlocks qualify for this merging rule. Lock→Unlock semantics, DISCARD epochs, content visibility, partial failures, and GPU transfer counts need continuing scrutiny before any release integration.

## C66 actual end-to-end PASS (2026-12-11)

[Windows actual DXVK CI #48875647602](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48875647602) **SUCCESS** with separately verifiable uploaded `c66-ACTUAL-152-TO-16-VB-IB-DXVK-RESET-48875647602` evidence. The three true 32-bit Client→64-bit Host→DXVK modes—`ordinary-host`, `upload-v5`, `merged-v5`—all completed 8 original D3D9 readbacks around a successful Reset with identical full-frame hash `10b4dc659320d365` and 4753 colored pixels per frame. C63 and C66 modes each proved true Host-native multi-Unlock receipts before and after Reset. Normal mode has none. C66 additionally proved true `C66_REAL_HOST_PRE_RESET_19_TO_2_V5_PASS` and `C66_REAL_HOST_POST_RESET_19_TO_2_V5_PASS`.

The **original real x64 Host log** from C66 mode records:
`C66_REAL_HOST_MERGED_UPLOAD_SUMMARY original_writes=152 actual_writes=16 merged_batches=8 fallback_batches=0`.
Thus in this strictly eligible synthetic workload, C63's eight batches of nineteen physical DXVK Lock/Unlock updates were reduced to eight batches of two updates, a measured **89.47% reduction in actual DXVK update operation count** (distinct from an FPS measurement). The original 152 logical x86 Unlocks are still transported and validated; C66 only reduces post-Host DXVK operations. The unmerged C63 comparator recorded `batches=8 updates=152 bytes=736 multi=8 singleton=0 max_batch=19`.

**Important negative performance finding:** In that same C66 three-way CI, the Host's aggregate time spent inside the full synchronous C63 batch flush callback was `native_submit_ms=0.043600` for C63 unmerged vs `native_submit_ms=1.217200` for C66 merged, despite fewer actual DXVK buffer writes. These are very short software Vulkan runs with potential variance and not definitive timing distributions, but **the original C66 CPU path is not established as an optimization** and may be substantially slower. Do not enable it in production or claim FPS improvement.

Follow-up C66 diagnostics introduce separate actual Host QPC measurements for `merge_cpu_ms` and `dxvk_submit_ms` plus original vs physically uploaded bytes. These measurements are opt-in only, and will determine whether CPU coalescing overhead, DXVK DISCARD allocation/staging or another synchronization path is responsible. Minimize extra memory allocations only after evidence; retain default-off and C63 as the proven fallback.

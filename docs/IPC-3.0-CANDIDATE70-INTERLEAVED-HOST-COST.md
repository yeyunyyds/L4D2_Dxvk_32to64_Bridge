# C70: Validate whether C68 saves Host CPU time, not only DXVK writes

Branch: `experimental/ipc-3.0-pscs`. **Not a gameplay/FPS claim.**

## Proven before C70

- C66 and C68 both executed 152 logical VB/IB updates as **16 actual
  modified-DXVK v5 writes**, 736 source bytes to 528 submitted bytes,
  with eight exact full-frame hashes across Reset, including actual x86
  Client and x64 Host process receipts.
- A successful actual C68 four-mode paired-process run:
  [Actions #48889245842](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48889245842).
- In that one run, the **narrow** Host CPU merge timing was 0.0234 ms
  for C66's copying coalescer and 0.0178 ms for C68's in-place coalescer.
  These QPC spans are small, scheduling-sensitive, and not an FPS result.

## Key anomaly

The very same run produced complete C63 Host-flush aggregates:
- C63 batch-only: 0.0829 ms over 9 Host batches;
- C66 copy-merge: 2242.0487 ms over 8 Host batches;
- C68 in-place: 4.5309 ms over 8 Host batches.

The latter two totals are many orders of magnitude larger than their
measured inner coalescer + DXVK v5 durations (~0.05 ms) and are therefore
**not sufficient evidence of intrinsic algorithmic cost**. The measurements
also contain different batch counts, process startup orders, GPU compiler
warmup and Windows scheduling exposure. Never declare C68 FPS improvement
or C66 regression from these values alone.

## C70 repeated, order-interleaved cross-process experiment

The CI reuses the *same built x86 Client, x64 Host and real modified DXVK*.
Run three independent copies of the entire 8-cycle Reset workload:

1. ordinary → C63 → C66 → C68;
2. C68 → C66 → C63 → ordinary;
3. ordinary → C63 → C66 → C68.

Each invocation checks all real Host receipts, Reset/full-pixel parity,
the C67 inner timing splits, write and byte counts and the C69 complete
Host-flush QPC durations. Comparisons use canonical mode names regardless
of execution order. The comparator emits a JSON artifact recording each
round's timings, batch counts, range, median, and matched-batch ratios.
A 'conclusive' signal additionally requires at least two same-batch-count
rounds, bounded run-to-run variability and C68 consistently beating C63
by a meaningful margin; otherwise it explicitly reports inconclusive.

This test improves confidence in a synthetic CPU microbenchmark. It does
**not** measure total game frames, flashlights, high-polygon rendering,
Vulkan GPU performance or the full Bridge cost.

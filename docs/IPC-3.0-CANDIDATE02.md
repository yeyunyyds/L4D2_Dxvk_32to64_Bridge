# Candidate 02 — bounded Host upload preparation

P0 frozen production fixture CI [48488600962](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48488600962) succeeded (96 cross-process pairs including warmup). C8 median Client/Host thread cycles per command: stream 740/646, mixed 1110/1553, small Surface generic 1012/1007, small Surface declared 1009/1003. Stream/mixed wall timing includes intentional Sleep/RPC; do not divide these values by Candidate 01 timings. A clean, matched production/candidate benchmark remains outstanding.

## Hypothesis and prototype

The production UploadPool is already separate from inline command storage. Its allocate path scans outstanding leases and page ownership, and external descriptors force immediate publication. Rather than create a second upload pool, extract the exact production pool and IPC core headers from the frozen patch, verify Git blob identities, and use them in a standalone paired process fixture.

Compare direct consumption (no extra copy), serial staging+full validation, and bounded 2/4-worker staging+full validation. Host alone owns lease acquisition and release; workers read published bytes only, finish before ordered release; no D3D9 or DXVK calls. The Host can group independent upload preparations and use existing credits. Drain partial groups before blocking for more commands to avoid a pool-full deadlock. Every payload is validated, sequence checked and leases retired in order before completion. No added shared mapping for workers, only a bounded x64-local staging buffer. Fixture uses a single producer, no multi-caller guarantee.

512 B / 64 KiB / 512 KiB uploads, 2/16 MiB pool, 8/32 descriptor window, immediate publication vs hypothetical C8 descriptor publication. The latter is not production-equivalent; not a proposed default. Explicitly record total Host process CPU (including workers), client allocation wait, completed wall time, mean group size, mapping budget and extra staging bytes. Windows x86-to-x64, Linux x64-to-x64. No production command replay, no actual backend upload or FPS/AV claims.

The worker experiment can lose to direct consumption: an extra copy and worker wakeups are not free. A parallel win over serial staging is insufficient unless it also solves a measured real mandatory preparation cost. If it loses, retain direct lease use and move toward allocation/reclamation redesign or clean hot-path command comparison. Production paths and default settings are unchanged. This is a source candidate pending CI, not a completed P3/P4 gate.

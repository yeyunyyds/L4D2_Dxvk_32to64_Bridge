# S4 M105 original runtime hit / fallback ledger — preregistered

2026-12-13. S4, research only. MUP1 PUBLIC V2 game path takes priority over MUP2 / S1 private DXVK / S3 checked experiments. No game binary or main/production path changes.

## Why this exists
M105 original Bridge typed x86→x64 fixture CI demonstrates actual original-source queue wiring, but does not prove that game's D3D9 callsites automatically choose the new route, still preserve legacy Query/Present/Reset, and complete each FIFO lease once. A quiet log or source compilation cannot establish runtime hit rate, UID provenance, replay absence or fallback correctness.

The executable `scripts/s4_m105_runtime_ledger.py` accepts a bounded, explicitly marked *supplied* JSON `ldb.s4.m105.original-queue-ledger.v1` containing:
- `mode`: MUP1-public-v2, legacy-A or legacy-v5; `origin`: fixture or actual_game; source/loaded PE hashes and original input/pixel/reply-state digests; `session`, `original_queue_source`.
- Ordered `calls`: stable id, original_order (0..N-1), original writer UID, original_uid_source true, original D3D9 kind, decision fast/legacy/legacy-before-publish.
- Ordered original `queue`: queue_seq beginning at 0, native or MUP1 entries, exact source call ids; MUP1 has original nonzero lease, metadata_version MUP1, original UID receipt, record count, Host zero body scans/snapshot/scalar replay, DXVK once-only decode, receiver status and Pin/Release.
- Per queue entry `host_receipts`: queue_seq, original lease and exactly one completion / rejection / fault.

The reviewer checks all queued IDs flatten to the exact original call order (no dropped/duplicated/reordered work), original UID uniqueness while permitting gaps, native/legacy control boundaries, no MUP2 mixing, receiver validity and one-to-one original ACK/lease. A rejected block must have zero resource Pin and zero public setters; a faulted-after-publication block cannot scalar replay. A successful block must balance scoped CPU Pin/Release. This is a queue correctness ledger, not an FPS, GPU-fence, or end-to-end performance monitor.

**Critical evidence limitation:** all input fields and hashes are claimed by the supplying source; the script does not independently verify original game process, binary loading, ETW loss or physically displayed frames. It intentionally never sets `real_game_path_proven=true`, even with `origin=actual_game`. Independent raw source-locked game traces and physical-display capture remain required for M105/M106 promotion. No executable external sampler is installed here and no separate S4 game test is requested.

## Run / regression tests
`python scripts/s4_m105_runtime_ledger.py --input ORIGINAL-PSCS-LEDGER.json --out S4-M105-LEDGER-REVIEW.json`

`python -m unittest discover -s tests -p test_s4_m105_runtime_ledger.py -v`

The 13 mutation/positive cases cover first FIFO seq0, UID gaps and forgeries, duplicate/omitted ACK, reordered source calls, control barrier bypass, Pin lifetime, MUP2 mix, double DXVK decode, rejected-block side effects and unsafe post-publication replay. Windows/Linux workflow `ipc-3-s4-m105-runtime-ledger.yml` is isolated from M-owned runtime and stable releases.

## M-owned next integration handoff
Once M #76 has real source registration/retirement ACK and the original game callsite/Host V2 dispatch installed, M should emit one original-source event stream / receipt, including both fast and fallback cases. S4 then performs raw-log PE/source provenance checks, original FIFO and UID ledger, scene batch histogram, physically displayed frame and ETW missing-sample checks, and full A/C+v5/M105 PUBLIC CPU comparisons. S1 private and S3 checked must each be re-enabled as separate single-variable branches only if isolated evidence warrants it. MUP2 remains separate and default OFF. No M106 package before original game behavior, lifecycle and display evidence.

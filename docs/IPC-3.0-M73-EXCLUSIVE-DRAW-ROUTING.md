# M73 — exclusive real Host Draw-route accounting

**Status: ACCEPTED for true paired-process synthetic Draw route exclusivity**, [M73 full CI #48899688558](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48899688558) GREEN at source commit `53317c41248d9a318ab1c8bf94661a13152e5d5b`. **Not yet a game FPS, VA or release result.** Route audit includes both the original Native scalar callback and generic Host Draw switch.

M71 is already **real x86 Client → x64 Host → modified DXVK v3+v5 jointly green** in [CI #48892994517](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48892994517).
M72's more adversarial color and index reconstruction passed all five paired modes in [CI #48893961861](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893961861), including all eight *different* per-cycle 128×128 hashes, real Reset, C68's 152→16 aggregate, and C71's allocation-free descriptor staging.

## What M71/M72 did NOT prove

An identical image does not show whether the original per-command Host COM Draw handler was also entered. The previous M71 receiver markers proved **at least** eight resource-bound v3 receiver submissions, but lacked a negative route audit across all five modes.

## M73 new proof

A source-locked, opt-in `prepare_pscs_m73_host.py` applies **after C53 and before C63** in the disposable pinned x64 Host. It observes:

- Successful **complete** DXVK v3 receiver batch with a resource-bound Draw, never preflight rejected or partial: `M73_DIRECT_ROUTE_{PRE|POST}_RESET_RESOURCE_DRAW_ACCEPTED`.
- Entry into **either** actual Host COM execution route: the Native **scalar** callback (`DeviceBridge::drainNativeScalar`, for Draw/DrawIndexed) **or** the generic Host command switch (Draw/DrawIndexed/DrawUP). Both emit `M73_SCALAR_ROUTE_{PRE|POST}_RESET_*`, under an x64-only guard. The log records entry/attempted execution, not presumed success.
- The Reset half is derived from the existing **successful real Host Reset** bit (same as the C55 check).
- The audit is disabled by default; only `LDB_M73_ROUTE_PROOF=1` emits these events. The original Native packet format, Host COM execution, DXVK ABI and fallback semantics remain unchanged.

`scripts/audit_m73_routes.py` enforces an **exclusive** source-level route in the actual running x64 Host log, not in a mocked opcode table. Across each half of the eight-Draw fixture:

| Mode | Scalar Draw entries | Direct v3 receiver Draws |
|---|---:|---:|
| ordinary-host | exactly 4 | 0 |
| upload-v5 | exactly 4 | 0 |
| merged-v5 | exactly 4 | 0 |
| inplace-v5 | exactly 4 | 0 |
| direct-draw-upload-v5 | **0** | **exactly 4** |

The baseline's scalar opcode split must be exactly two nonindexed + two indexed each side of Reset; neither user-pointer DrawUP variant is allowed. M73 additionally cross-checks v3 receiver counts against **independent M71 markers**, and keeps the M72 per-cycle distinct pixels and Reset comparison.

## Failure investigation

The first real M73 run (#48895541396) surfaced a shared x86/x64 compile error because Host-only audit globals had been referenced in the common source. Commit `a54f95b` guarded Host-only instrumentation. The next real run (#48897108044) compiled and launched the authentic x86 Client/x64 Host but correctly failed the original *incomplete* audit: the ordinary mode's Draws executed via the bridge's existing Native scalar callback rather than the generic switch. The four scalar Draws were not missing; the scanner had missed one of two real execution paths. Commit `53317c4` instrumented both, without changing Draw execution or weakened expectations. The corrected real x86 Client→x64 Host→custom DXVK validation [#48899688558](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48899688558) is **GREEN**: ordinary/v5/merged/inplace modes each produce `pre_direct=0 pre_scalar=4 post_direct=0 post_scalar=4`, while the combined direct-v3/v5 mode produces `pre_direct=4 pre_scalar=0 post_direct=4 post_scalar=0`. All eight different full-frame hashes match across modes before and after Reset, with 4,753 painted pixels and real VB/IB Unlocks. The synthetic eight-Draw scope remains unchanged.

## Interpretation

A green test demonstrates that **the synthetic eight-Draw route bypasses BOTH the Native scalar callback and generic Host command Draw switch in the combined mode**, rather than silently replaying both paths. It does *not* estimate general L4D2 game Draw coverage, prove zero-copy Client→Host transport, remove all Host scalar state replay, or predict FPS. Those remain explicit downstream measurements/engineering goals. This trace deliberately uses eight bounded events, not unbounded per-frame gameplay logging.

No private/decompiled L4D2 engine source is copied into this repository.

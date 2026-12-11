# M73 — exclusive real Host Draw-route accounting

**Status:** implementation and cross-process CI gate added on the experimental IPC3 integration branch; not claimed green before the matching CI run completes.

M71 is already **real x86 Client → x64 Host → modified DXVK v3+v5 jointly green** in [CI #48892994517](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48892994517).
M72's more adversarial color and index reconstruction passed all five paired modes in [CI #48893961861](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893961861), including all eight *different* per-cycle 128×128 hashes, real Reset, C68's 152→16 aggregate, and C71's allocation-free descriptor staging.

## What M71/M72 did NOT prove

An identical image does not show whether the original per-command Host COM Draw handler was also entered. The previous M71 receiver markers proved **at least** eight resource-bound v3 receiver submissions, but lacked a negative route audit across all five modes.

## M73 new proof

A source-locked, opt-in `prepare_pscs_m73_host.py` applies **after C53 and before C63** in the disposable pinned x64 Host. It observes:

- Successful **complete** DXVK v3 receiver batch with a resource-bound Draw, never preflight rejected or partial: `M73_DIRECT_ROUTE_{PRE|POST}_RESET_RESOURCE_DRAW_ACCEPTED`.
- Entry into original scalar `DrawPrimitive`, `DrawIndexedPrimitive`, `DrawPrimitiveUP`, or `DrawIndexedPrimitiveUP` Host handlers: `M73_SCALAR_ROUTE_{PRE|POST}_RESET_*`.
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

## Interpretation

A green test demonstrates that **the synthetic eight-Draw route bypasses the scalar Host Draw switch fully in the combined mode**, rather than silently replaying both paths. It does *not* estimate general L4D2 game Draw coverage, prove zero-copy Client→Host transport, remove all Host scalar state replay, or predict FPS. Those remain explicit downstream measurements/engineering goals. This trace deliberately uses eight bounded events, not unbounded per-frame gameplay logging.

No private/decompiled L4D2 engine source is copied into this repository.

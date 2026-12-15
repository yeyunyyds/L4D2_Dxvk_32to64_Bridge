# IPC1 full-port independent node — source closure, admission boundary and F07

> Research branch: `research/ipc1-full-port-surface-parity`. This file is a
> handoff and guard specification, not a player install guide.
> Preserve stable, M105, the pristine S2 #109, and the original seven NVIDIA
> transport files. Do not turn compile success into runtime admission.

## Proven to date

| Stage | Source adaptation | Actual evidence | Scope limit |
|---|---|---|---|
| F01 | NVIDIA original seven transport objects, verbatim Host credit | S2 original #49399438839 + offline #49434693028 | 96MiB UID30 301937ms Unlock failure; **reject liveness** |
| F02 | Client Surface sender + Host readback, ATI pitch, residency and hashes | [#49451674141](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49451674141) | compile only |
| F03 | VB/IB Lock/Unlock, retained mapped shadow, source and handle checks | [#49459796163](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49459796163) | compile only; no reserved-data lease proof |
| F04 | Query S_OK-only blob semantics, state and Shader serialization | [#49461663597](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49461663597) | compile only; dedup disabled |
| F05 | mandatory Reset reply deadline, Present HRESULT, Host window path | [#49475314753](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49475314753) | compile only; no pixels, Steam/ReShade runtime |
| F06 | selected newer API scan, exact source hashes, unique matched versions, no destructive recovery | [#49485462202](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49485462202) | x86 DLL/x64 EXE built; no combined runtime fixture |
| F06 guard | fail-closed source mutation & PE role regression | `scripts/check_ipc1_full_port_contract.py` | CI must be green for this new check |

## Design constraints

1. Source is prepared from exact NVIDIA revision
   `9aa74f8dfad2188efbd0f717c64d9f8fa909787e` and LDB v1.3.8 patch.
   Seven original transport Git object IDs are checked before and after every
   stage. The Host reader-credit block must equal
   `aa28b2128e224257bc87c62f8437a276954486a38b16d08d2331aea352ad2f94`.
2. IPC1 transports command fields and blobs with original scalar writes,
   original lifetime/destructor publication, and original source error
   behavior. Do not use C19 `bridge_data::fields/payload`, `get_packet`,
   `finish/abort`, IPC2 pin/lease, or later PSCS health APIs.
3. Both roles must bear the same immutable
   `ipc1-full-port-<source-commit>` build identity. Do not use plain
   v1.3.8 or a generic nightly version for this distinct incompatible
   experiment.
4. Force PageBlock Keep and disabled retention DB/explicit destructive GC.
   Disable state dedup. These are **intentional feature deficits**: the
   original IPC1 command destructor/boolean running flag does not prove every
   data payload reached the Host and is not a substitute for an admitted
   recovery/eviction acknowledgement protocol.
5. F05/F06 outer bounded response waits do not repair the original transport
   `syncDataQueue` hang. They only prevent a separate per-call/per-attempt
   timeout mismatch or wrong-UID reply consumption.
6. CI retains receipts and compiler logs, not a player package.

## Exact inherited F07 rejection

S2 measured original default 96MiB, no paced ACK, Host delayed by 1500ms,
x86 Client32 DLL and x64 Host64 EXE. Original `UID30` opcode 319,
12th VB Unlock is blocked at `BEFORE_BLOB` (writer word cursor
23068858) *before its command Header is published*. Last consumed Host
header is UID29. Host has
`serverDataPos=23068854`, `clientDataExpectedPos=23068853`,
`serverResetPosRequired=1`. The original reader-credit predicate is
`serverDataPos > clientDataExpectedPos && !serverResetPosRequired`:
the first conjunct is true, the second false. Host needs the next reader
wrap/UID30 data to clear the flag, while Client waits for credit before it
can publish UID30. At 301937ms its native retry budget expires; original
code logs and continues. Independent CPU source bytes happen to match after
recovery; this does **not** turn the roughly 302-second blocking episode into
an acceptable result.

[S2 native verdict](IPC1-S2-DEFAULT-96MIB-ORIGINAL-CREDIT-EXHAUSTION-VERDICT.md).
Central #108 instructs: preserve that rejection, do not repeat the stress
matrix or publish original IPC1 as an installable alternative.

## F07 proposals — NOT implemented and NOT approved

**A. Fail closed on data-credit retry exhaustion** could remove silent
post-timeout continuation (a safety improvement) but does not fix the
blocked reader/writer dependency, cannot be confused with a liveness pass,
and would change NVIDIA's original transport behavior.

**B. Generation-tagged, monotonic consumed-data credit independent of an
unpublished next Header** is the principal candidate for a new protocol.
It needs explicit proof that every credit denotes already-consumed payload,
a no-overwrite bound across wraps, release/acquire ordering, shutdown
cancellation, and a fresh incompatible version identity. Clearing
`serverResetPosRequired` or ignoring its predicate alone is **not** a
safe fix: ring-offset ABA can produce a false credit.

**C. Pre-reserved command/data transaction** could break the
publication-before-credit cycle if resources/ownership are tracked as one
transaction, but changes on-wire ordering, error handling and queue
semantics. It is a new transport design rather than an original IPC1 port.

No F07 variant may silently replace the pristine original, or be submitted
as a player build without explicit central authorization. A separately
named design/branch and safety/liveness gate would be required.

## F06 remaining runtime scope

When the central hold permits new laboratory verification, use the *same*
source revision's x86 Client DLL and x64 Host EXE and compare with S2's
**non-stress** original handshake + CreateDevice + VB/IB/4x4 texture fixture,
including UID, HRESULT, Host source bytes and matching GUID. Then verify
Reset/ResetEx, surface readback, Query S_FALSE/S_OK, Present and device-loss
recovery, plus actual pixels/Steam/ReShade separately. Do not reuse an S2
runtime receipt to claim this full-port's code has run. Do not publish FPS
numbers or a game test package before F07 has passed.

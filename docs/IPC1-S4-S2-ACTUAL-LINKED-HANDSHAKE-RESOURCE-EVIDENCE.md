# IPC1 S4 — independent evidence join for actual compiled original S2 Client32↔Host64 session and D3D9 calls

## Pinned real S2 input

[S2 native Windows run #49242343350](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49242343350), verified commit `72738a9aed97aaf226756e2045fb26b3122528b6`, compiled actual NVIDIA IPC1-sourced Win32 `d3d9.dll` and Win64 `L4D2Bridge64.exe` with all seven unmodified NVIDIA `dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e` transport Git blobs. Real S2 Actions source artifacts are **compile-only, NOT PLAYER READY**:

- Native pair artifact `ipc1-s2-NOT-PLAYER-READY-native-pair-49242343350`, ID `16728584649`.
- Original compile/runtime evidence `ipc1-s2-original-native-evidence-49242343350`, ID `16730435527`.

S2's actual original x86 Client DLL `Direct3DCreate9` plus real x64 Host now perform same GUID `Bridge_Syn` → `Bridge_Ack` → `Bridge_Continue`; a **separate** actual D3D9 Client32 `CreateDevice` + original Host64 Device with VB/IB/managed Texture Lock/Unlock, SetStreamSource/Indices/Texture, final CreateVertexBuffer Host response FIFO barrier also passed. This supersedes previous historical claims that S2 had compiled-only or DLL smoke-only.

## New S4 independently inspected exact uploaded bytes

[CI #49259227592 Windows + Ubuntu **2/2 TERMINAL SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49259227592). S4 script `scripts/s4_ipc1_s2_true_linked_session_evidence_gate.py` downloads **both real original S2 artifacts**, not fabricated fixture logs, and on both platforms:

1. Reads two actual uploaded binaries, validates true PE32 `0x14c/0x10b` / PE32+ `0x8664/0x20b` and recalculates SHA256 against S2's original paired manifest.
2. Checks the original NVIDIA seven Git objects, outer adapter C19=0, and binds **both** original handshake and original D3D9 device/resource receipts to **those same uploaded Client32 and Host64 binary SHA256 values**.
3. Independently finds original source Client and Host log pairs from *the separate uploaded native evidence artifact*, computes every log SHA256, refuses missing/duplicated log SHA or receipts, and parses real original same-GUID + ordered SYN/Ack/Continue on both independent sessions. Their GUID hashes must differ (separate trials); do not join one trial's D3D9 data with another's command session.
4. Checks Host actually logged original `Server side D3D9 Device created successfully!` and S2 resource receipt confirms zero Client native process exit code, original x86 Device and resource calls.
5. Actively refuses self-promoted false claims: Host GPU VB/IB/texture bytes equal, full per-command Host UID trace, same linked S2 process data-ring wrap/slow reader safety, real game pixels, FPS/P99 and player-ready **all FALSE**.

S4 **12 independent adversarial tests** check wrong binary, stale receipt SHA, mismatched GUID/chronology, missing real Host device, missing resource calls, duplicate/replayed logs and false game/pixel claims. This is an independently verifiable **original S2 linked real session and original D3D9 API-path** pass, stronger than separate original sidecars, but has explicit limits.

## Next acceptance boundary (do not repeat old work)

- The actual S2 resource roundtrip currently proves source D3D9 CreateDevice and VB/IB/Texture API calls + Host Create result/barrier, NOT true Host GPU byte equality. Next useful independent evidence is Host-side readback or buffer identity/hash from the **same resource session**, matching original Client upload bytes, and per-command original UID/HRESULT accounting.
- The actual S2 linked original `BridgeCommand` needs data ring wrap/true Host source credit while stalled, and failure propagation. S3 [real source-exact original two-PID positive + negative](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49229529621) proves reader credit can work, but also original finite timeout can return void and **overwrite still-live old Blob**. S3 [real original response UID](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49238171682) demonstrates specific-command UID matching vs conditional `Bridge_Any` UID bypass; S4 separately verified current prepared Client response waits use specific `Bridge_Response,...,true,UID`.
- Only after same-linked-S2 corrected behavior, real display movement and loss-free correctness may S4 A/B review be activated. Source provenance and compile artifacts alone cannot prove IPC1 is faster. The control v1.3.8 must account for disabled Native fastpath and omitted C19/ATI/dedup outer features; do not compare mismatched paths.
- M105 original game's frozen main menu P0 remains independent, no automatic user test or gameplay install; Stable v1.3.8/M100 unchanged. This S4 report does not propose changes to original seven NVIDIA files or any production client/host runtime.

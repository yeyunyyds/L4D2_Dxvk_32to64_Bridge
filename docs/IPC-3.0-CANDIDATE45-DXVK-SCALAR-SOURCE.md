# C45A — custom DXVK x64 scalar receiver, source preparation

Status: **experimental source implementation; not yet built, loaded or wired to the Host.** No FPS or stability claim. Main, the official DXVK binary, PSCS wire, defaults and releases remain unchanged.

## Implemented now

- A DXVK v2.6.1 D3D9 frontend extension that adds a C45 opt-in export, a private COM device-identity marker and a Meson source-file entry. Source is prepared only in a disposable official DXVK checkout; an unexpected source anchor, duplicate patch or existing target fails closed before writing.
- Versioned ReceiverV2 ABI with struct-size check, source-seam fingerprint negotiation and synchronous batch consumption. Exact existing Native record headers and payload bytes are read; no packet repacking or retained shared-memory pointer.
- Initial supported opcodes are **SetRenderState** (two 32-bit fields) and **SetSamplerState** (three). Opcode values come from a matching Host and are not guessed or baked into the external DXVK source. No object/resource pointers cross IPC.
- All record bounds, widths, Native lane, device-handle consistency and supported opcodes are preflighted **before any setter**. Only a marked DXVK D3D9 device is accepted. Successful execution returns an ordered (UID, HRESULT) array and an explicit completed count.
- The implementation deliberately invokes the existing D3D9 setters. It is a semantic integration seam, not yet a performance optimization or private DXVK state-batching path.

## Strict limits and next steps

1. The new Python unit tests and source-preflight CI prove only controlled source preparation; they do not prove that a custom DXVK DLL builds, loads, renders or improves FPS.
2. Next build the custom x64 DLL from pinned official DXVK v2.6.1 and verify the export and handshake with actual loaded-DLL tests. The unmodified official DLL must lack the export; fingerprint mismatch and foreign device must fail.
3. After those gates, add an **opt-in** Host loader using the already-loaded x64 DXVK module, and preserve shared-block lease ownership and Generic/Upload/Control ordering. A partly executed batch must never be replayed through the old Host path. Retain ordered optional UID/HRESULT responses.
4. Compare matched synthetic command sequences end-to-end (Host + DXVK). If this merely moves identical state method calls to another location without lowering CPU cost, stop rather than broadening the fork.

The current fingerprint covers two checked PSCS source-seam files, **not** an independently verified compiled Host binary identity. Production package integration is therefore explicitly blocked.

## C45B export diagnosis

The initial full x64 DXVK compilation succeeded, but the export inspection gate failed. The upstream D3D9 frontend uses an explicit Windows `d3d9.def` export list; only inserting `DLLEXPORT` into `d3d9_main.cpp` was insufficient for the verified exported ABI. The follow-up source preparation adds the opt-in symbol to the copied experimental `d3d9.def` and verifies it in source CI. Rebuilt PE export checks must pass before the DLL is considered load-testable.

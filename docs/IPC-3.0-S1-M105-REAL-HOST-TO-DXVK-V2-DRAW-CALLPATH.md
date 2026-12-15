# S1 M105 — actual pinned C53 Host → official DXVK 2.6.1 V2 Draw execution path

## What can be certified from real implementation

This is a **source-exact, fail-closed analysis of the actual C53+M105 and official261 V2 source** at M's first real Mode0 game milestone. It does **not** turn earlier synthetic Draw fixtures into a statement that Mode1/2 Draw was observed in the user game. Re-run if any Git blob of the six pinned sources changes; the output is strictly read-only and never mutates the game or loads a DXVK DLL.

| Stage | Actual current code | Can be eliminated by V2 today? |
|---|---|---|
| Client32 | `originalIndexedDraw` only for eligible `DrawIndexedPrimitive`; Mode0 legacy, Mode1 one attempted typed record, Mode2 repeated eligibility. `m105SubmitOriginalTyped(...,&call,1,...)` creates **one typed record per block**. | Current V2 does not cover nonindexed Draw, DrawUP, all state or arbitrary shader operations. |
| Original PSCS UploadPool | Original Writer mutex/UID/lease, original FIFO reader, one 80-byte M100 header copied/checked. | **No**: transport publishing, shared-memory credit and record enqueue are still real work. No x86→x64 zero-copy guarantee from borrowed *Host-local* DXVK pointer alone. |
| Host64 original 0xfffe route | `m105OriginalHeadReady` → `m105ReadOriginalDirect` → `submitOriginalBorrowedToRealDxvkV2` → `HostDxvkV2::consume`; one original borrowed span with S3 resource callbacks. | **Yes on accepted block**: Host does not iterate/repack Draw payload or re-execute generic D3D9 Draw switch. Failed/partial V2 cannot replay scalar commands. |
| Host64→custom official261 | Original Host D3D9 device + same module `GetProcAddress("LdbDxvkM105QueryDirectSpanReceiverV2")` + `submit`. Host has accepted-block/executed-record counters, **not a Draw-specific DXVK completed count**. | Host callback costs, per-batch results and resource pin/Release persist. |
| Official261 V2 `m103_dxvk_receiver.cpp` | `envelope`, **one** `decodeOnce` pass, compare original UID/ordinal, pre-pin all tokens, COM type `QueryInterface`, `GetDevice`+IUnknown device identity, then per-record `switch`. | **No**: V2 still decodes, validates, maps and dispatches each record inside DXVK. |
| Official261 drawing | For `DrawIndexed`, calls **public** `IDirect3DDevice9::DrawIndexedPrimitive`; for binding, calls public `SetStreamSource/SetIndices/SetTexture`, and public shader constant SetF. | **No**: actual current receiver does **not** call an unlocked internal DXVK Draw directly. DXVK's normal D3D9 state/CS preparation still executes. The older C50 unlocked internal Draw experiment is a different path and not evidence this official261 M105 V2 uses it. |

Consequences: **“Direct V2 accepted block” ≠ “Draw reached DXVK” ≠ “Draw returned S_OK” ≠ “frame changed”**. A correct Mode1 gate needs client actual published UID and Host accepted block, then a matched DXVK V2 Draw receipt, plus a subsequent independent original Host Present and S4 human/displayed-pixel proof. No future speedup estimate is warranted from bypassing only the Host scalar path.

## Reset boundary

Current M105 Client `originalBackendResetFinishSource` sets old `enabled=false`, clears identity and forces `drawMode=0` after the prior epoch. An actual **Mode0** Reset S_OK, new original Client `LinkSwapchain` and human moving frames do **not** demonstrate that a new V2 session negotiated and its Draw succeeded after Reset. Mode1/2 tests must explicitly record re-arm/new source epoch if a Reset takes place; otherwise report legacy-after-Reset, never an unobserved Direct V2 success.

## Reproducible evidence

```sh
python3 scripts/s1_m105_real_dxvk_draw_consumption_source_audit.py --out path-source-audit.json
python3 -m unittest discover -s tests -p 'test_s1_m105_real_dxvk_draw_consumption_source_audit.py' -v
```

The source audit pins the canonical Git blobs of the M100 original wire, exact actual Client32 Draw route, original Host UploadPool V2 head, Host module adapter, Host Endpoint, and official261 V2 exported receiver. Tests intentionally mutate each meaningful source seam and must refuse to certify the old interpretation. JSON contains **only source paths and known Git hashes**, no game paths, UID/PID/COM pointers, raw logs, or environment secrets.

The next S1 engineering step for the central-approved one package is a **DXVK-side, opt-in, bounded per-session executed Draw receipt** captured only on the actual V2 accepted `DrawIndexedPrimitive` return path and correlated with original Host accepted-block count; Host accepted M100 block alone cannot certify that receipt. Avoid per-Draw logging, locks or GPU synchronous readbacks; retain S4 moving-frame validation independently.

Stable v1.3.8 and M100 wire untouched. No game package produced by this analysis.

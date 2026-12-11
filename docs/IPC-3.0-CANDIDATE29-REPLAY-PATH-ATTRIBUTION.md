# Candidate 29 — why is native DXVK faster under load? First source-level replay-cost attribution

**Status:** Analysis and offline analyzer only. **No** Client/Host runtime changes, new instrumentation in the shipping binary, generated game package, release, default change or main/fallback modification.

## Question and critical distinction

The user supplied native 32-bit DXVK x86 screenshots: empty 257 FPS, many infected/flashlight off 70 FPS, many infected/flashlight on 54 FPS (different run/environment). An earlier archived LDB v1.3.7/C8 set recorded 208/46/31 FPS. These are **unmatched historical screenshots**, not controlled A/B. There is a material apparent high-load gap worth explaining, but no causal FPS attribution or known high-load IPC CPU breakdown.

Actual execution:

- Native x86: L4D2 D3D9 API → DXVK D3D9 frontend → Vulkan/GPU.
- LDB: L4D2 D3D9 API → x86 Client COM proxy/Command or Native encoder → IPC → x64 Host decode, resource lookup and original D3D9 API dispatch → DXVK frontend → Vulkan/GPU.

**There are two layers of CPU-side command handling, but not two GPU draws.** Host's DrawIndexedPrimitive handler forwards the command to the backend exactly once under ordinary successful semantics. Client/Host do not each execute a complete DXVK renderer. For VB/IB Unlock, Client maintains shadow/buffer state and serializes or references uploaded bytes. Host decodes, validates, calls backend Lock, copies into the returned buffer, then calls backend Unlock. This does introduce CPU-side data handling beyond native DXVK, but no measured proof of duplicate GPU rendering.

## Existing log evidence (same long foreground idle session)

Input zip SHA-256:
`1c248c3c764cb821d4307cf0f28ef1c8c756e62b5dc98a269c9a102dec70a554`

Client log SHA-256:
`2b195a9185c966979482e9caae0433dc55c181fe7b87959940e72f248f3b90de`

Host log SHA-256:
`4a5afc093d6c7efec23b26f486b395c2ed4d9b9c4b55a587bd769fd835d46e27`

Build identity `ldb-pscs-native-dev+d70291d9db94a2b4`; Client PID 19920, x64 Host PID 7160. API-wait schema 2 was **enabled on both processes**, sampling cumulative snapshots every ~1 s.

Using complete cumulative snapshots closest to 14:30 and 14:35, the Client window is **14:29:59.753–14:34:59.916 (300.163 s)** and the Host window is **14:29:59.694–14:35:00.363 (300.669 s)**. The small unequal boundaries explain minor nonmatching process counts. There was **no logged focus loss** in this window.

### Host classified handler costs

| Host class | Calls in ~5 min | Completed calls/s | Host API summed wall, s | Host backend_call scoped wall, s | Host unattributed wall, s | Unattributed share | Per-call Host total / backend / unattributed, µs |
|---|---:|---:|---:|---:|---:|---:|---:|
| DrawIndexedPrimitive | 21,458,468 | 71,369 | 5.764 | 3.886 | 1.877 | 32.6% | 0.269 / 0.181 / 0.087 |
| VertexUnlock | 18,956,526 | 63,047 | 6.658 | 1.271 | 5.387 | **80.9%** | 0.351 / 0.067 / 0.284 |
| IndexUnlock | 19,363,818 | 64,402 | 6.788 | 1.157 | 5.631 | **83.0%** | 0.351 / 0.060 / 0.291 |
| SwapChainPresent | 58,183 | 193.5 | 0.771 | 0.481 | 0.290 | 37.6% | 13.26 / 8.27 / 4.99 |
| RenderTargetBinding | 19,607,993 | 65,214 | 2.008 | **not separately measured** | 2.008 | n/a | 0.102 / unknown / 0.102 |
| TextureBinding | 16,265,421 | 54,097 | 3.366 | **not separately measured** | 3.366 | n/a | 0.207 / unknown / 0.207 |
| ShaderConstant | 15,328,417 | 50,981 | 1.259 | **not separately measured** | 1.259 | n/a | 0.082 / unknown / 0.082 |
| QueryGetData | 524,330 | 1,744 | 3.826 | 2.445 | 0.326 | 8.5% | 7.30 / 4.66 / 0.62 |

**Important:** RenderTargetBinding, TextureBinding and ShaderConstant have no recorded Host `backend_call` scopes in this log. `backend_call=0` does **NOT** establish zero D3D9/DXVK work. Their 100% `unattributed` share is a diagnostic-coverage limitation, not a nonbackend CPU finding. QueryGetData API minus backend minus unattributed includes other measured nested phases, so do not treat unattributed as a complete partition of all nonbackend work.

Host VB/IB Unlock's DXVK backend scopes bracket the Lock and Unlock calls; the **unattributed 80–83% includes** packet handling, resource lookup/type checks, shared source resolution, span validation, `copyBuffer` memcpy, logging or uninstrumented work, and scheduler effects. **There is no separate copyBuffer timer** in these captures. The source-level memcpy exists, but its CPU cost cannot be assigned from the current data. `backend_call` measures a D3D9 entry-point wall duration, not GPU work or Vulkan GPU completion. Also, these sums are across completed calls and can overlap across threads.

### Client side of same first 300 s

| Client API | Calls | Top-level completed API wall s | Nested IPC submit exclusive wall s | Client response-wait wall s |
|---|---:|---:|---:|---:|
| VertexUnlock | 18,924,565 | 13.776 | 9.609 | 0 |
| IndexUnlock | 19,331,151 | 11.957 | 8.318 | 0 |
| QueryGetData | 523,439 | 9.010 | 0.818 | 7.838 |

These *Client* phase totals cannot be added to *Host* totals as serial latency, and nested submit must not be added to its containing API wall duration.

The 14:35–14:40 and 14:40–14:45 windows show very similar Host per-API proportions and counts. That validates stable **idle-scene** behavior; there is **no corresponding high-load API-wait recording**. The heavy FPS gap of ~7.45 ms (off) / ~13.74 ms (on), derived from unmatched historical screenshots, must not be attributed to this 0.3-µs-per-Host-call measurement or used to claim a memcpy bottleneck.

## Source check and hypothesis ranking

1. **Host buffer-update overhead (supported as a measurable residual):** Host VB/IB Unlock is mostly outside wrapped D3D9 Lock/Unlock. We need an opt-in timer around `copyBuffer` and a separate source lookup/validation timer before deciding whether an upload optimization has meaningful cost. A source-level count of copies is not a measurement of bytes or cycles.
2. **Cross-process command handling (architecturally unavoidable under current division):** Client's encoding and Host's decoding/dispatch add work relative to native DXVK. But the existing empty-scene Host DrawIndexedPrimitive total is only 0.269 µs per call. It is not evidence of a huge hidden per-draw GPU replay.
3. **Synchronous reply/queue fences:** Client QueryGetData response-wait is 7.838 cumulative s in ~300 s, distinct from command submit; other waits are available in the existing log. A wait-path measurement need not mean the thread slept. In heavy loads this could change nonlinearly, but none of those heavy logs have been captured yet.
4. **Real backend/GPU differences:** Comparing x86 native DXVK vs x64 backend requires matching version, shader cache, selected adapter, game resources, presentation mode and actually rendered work; no proof exists that any of them were identical in the screenshots. An extra layer of draw CPU work can matter, but a GPU-bound scene could diminish its effect.

## Candidate 29 offline tool and next gate

`scripts/analyze_bridge_replay_costs.py` reads the **existing** complete-snapshot analyzer reports and groups per-API Client IPC submit / response waits and Host handler / measured backend / unattributed wall times. It never subtracts across processes, never labels missing backend instrumentation as zero D3D9 work, and warns about dropped diagnostic threads and window alignment. Run:

```powershell
python scripts/analyze_bridge_replay_costs.py --client api-wait-client.log --host api-wait-host-x64.log --begin-tick-ms <observed-begin> --end-tick-ms <observed-end> > bridge-replay-costs.json
```

Arguments in brackets are placeholders. A real follow-up need **only one** matching high-load scene's opt-in Client/Host API-wait log pair if the user chooses to investigate further; do not require a complex benchmark or claim data is already available. Meanwhile the existing empty-scene evidence is sufficient to narrow the next probe.

**Next useful instrumentation, if authorized:** default-OFF Host buffer copy and lookup/validation spans, including byte histogram and short per-API counts for VB/IB, plus split Host draw backend vs dispatch time. No new command, IPC field, upload lease, replay rule, resource copy, shadow allocation or GPU query. Validate the diagnostic-disabled path against current binaries and account for diagnostic perturbation. Do not preemptively modify native or stable versions.

Main / frozen fallback untouched. No proprietary game code has been imported or copied into this report.

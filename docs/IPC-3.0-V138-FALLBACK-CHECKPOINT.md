# v1.3.8 fallback — PSCS compatibility checkpoint

Recorded 2026-12-10 at the user's explicit direction. This is an independent backup line, not a release or an assertion of performance improvement. Preserve the tested source; do not merge speculative lifecycle changes into this branch. Continue radical PSCS work separately on experimental/ipc-3.0-pscs.

## Exact checkpoint

- Tested source commit: `a02e85162a845b7bb5269ab03e9a97d5ba9307d5`
- Base: frozen v1.3.7 `70bb218ddc62d4ec70d26ee6470884627195e7a5`
- Build: `ldb-pscs-compat-dev+ae5a96a12bde2767`
- Candidate 13 native regression and paired performance: [48501318643](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48501318643)
- Matched Release build and repeated full regression: [48503382287](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48503382287), successful, verified package receipt.
- Package: `l4d2-bridge-pscs-compat-dev-ae5a96a12bde2767.zip`
- Package SHA256: `63107decccce4ddcf2506a44b6b821ab9940a3e3f610cfe8fa80d342d7eac6cb`
- Actions artifact [16382006225](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48503382287/artifacts/16382006225), outer artifact SHA256 `119893bcb01347b2711e986fbd690662c945c2cafa28d7777a27d4dea23b9e23`; current expiry 2027-03-10 08:18:34 UTC. Preserve source and rebuild workflow; artifact is not permanent binary storage. Rebuild with IPC 3.0 first matched PSCS experimental build workflow on this backup branch. Original exact source commit remains the authoritative reference; rebuilding need not reproduce the same ZIP hash.

## Scope and evidence

New PSCS compact record format and writer; old Bridge Command lifetime, per-call locking, per-record Host handlers, existing UploadPool, resource ownership and DXVK retained. No additional shared mappings by design. Native regression passed 432 process pairs and 120 matched scalar performance samples. Paired speedup C1/C8/C32 state: 0.893/0.929/1.013; mixed: 0.846/1.105/1.038. No sustained throughput improvement demonstrated.

First user gameplay smoke test: normal operation; high-pressure model scene plus flashlight attempted; perceptible improvement uncertain. User-uploaded log archive SHA256 `b225e7be6836a1c9c0a50f6ddf8c87c13fb521a310a5cd0116f8328dfa4615b5`; raw logs not published. Both process startup records match the build identity; x86 client and x64 host, standard non-RTX DXVK, 1920x1200, client C8 and Host C1, Device inline shader batching enabled. CreateDevice and Reset returned S_OK. About 185 seconds from startup to Host shutdown. API wait, data and PageBlock diagnostics disabled; no quantitative FPS, IPC, AV or long-run stability conclusion.

Open observations: matching Client/Host 1x1 DXT1 CreateTexture failure HRESULT 0x8876086c (UID 1118315, resource 62097), not attributed to PSCS. At shutdown Host reported unexpected module loop exit followed by successful cleanup; Client reported successful cleanup then execute access violation 0xc0000005 at 0x104b0, necola.dll frames +0x1512d1/+0x1513b3, no active Bridge command on faulting thread. Do not classify shutdown as fully validated or presume third-party cause; reproduce and compare against v1.3.7. Raw paths and personal environment data intentionally excluded.

## Promotion policy

If the aggressive lifecycle replacement fails, stalls or regresses, this is the starting point for a possible v1.3.8 fallback development line, not an automatic upgrade. Restrict changes to compatibility/correctness, regression fixes and measured low-risk improvements. Confirm launch/map transitions/exit, long-session stability, matched high-pressure FPS and p95/p99 frame times, minimum available x86 VA and largest free region, resource/mod compatibility, and no new material regressions against v1.3.7. If there is no defensible benefit, retain v1.3.7 rather than ship merely because this checkpoint exists. Keep the separate experimental protocol identity and matched binary set; no mixed versions. No VAC safety claim. Main, VERSION, tags and releases remain unchanged until explicit approval.

The radical branch retains its original objective: replace hot-command submission lifecycle and Host whole-block dispatch, reduce IPC bottleneck under high-pressure real rendering while preserving x86 AV relief and original x64 DXVK.

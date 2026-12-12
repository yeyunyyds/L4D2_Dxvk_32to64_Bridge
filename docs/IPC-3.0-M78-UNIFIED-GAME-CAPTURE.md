# M78 field suite — first integrated host-route + original-display capture stage

This is a **capture harness, not a new rendering feature**. It wraps one immutable genuine M77 candidate and requires the actual Host `M75_ROUTE_SESSION` receipt plus raw original PresentMon display metric. Tests and examples use synthetic fixtures only. No L4D2 gameplay result or FPS improvement exists yet.

## What is present

- One identical source-verified x86 Client/x64 Host/modified DXVK candidate. A = scalar-v5, B = direct-v3-v5, C = texture-v4-v5; Direct and texture v4 opt-in; Shader constant v5 (S1 **different from VB/IB v5**) is not integrated.
- S4 strict original PresentMon displayed metric importer (screen residency or actual display changes, **never Present API interval**), Host executed-route/UID/Reset parser, unique session and raw SHA.
- S2 genuine FR3 Client raw/skip/queued counters and S3 DXVK stage timing are **not in the M77 binaries**. The harness marks both *missing*, not zero. Supplying unrelated logs cannot certify that those branches executed inside the same game session.

## CLI (after installing identical M77 bin/ in a disposable test installation)

```powershell
py -3 scripts/m78_field_suite.py prepare --candidate m77-verified-game-candidate.zip --out M78-field
py -3 scripts/m78_field_suite.py launch --suite M78-field --run-id A1 --mode A --game-exe "D:\Steam\steamapps\common\Left 4 Dead 2\left4dead2.exe"
```

`launch` sets the exact shared profile environment in the **spawned game process**, waits for exit, and saves the requested env and PID. Steam may delegate to an already running process; if this happens, **the environment is not proven**, and an alternate PID is rejected by `ingest`. There is no automatic scene switching, PresentMon installation, anti-cheat test, or silent deletion/replacement of files. Record real game PID/swapchain and explicit original capture-clock section markers.

```powershell
py -3 scripts/m78_field_suite.py ingest --suite M78-field --run-id A1 --mode A --host-log "L4D2BridgeLogs\actual-host.log" --presentmon-csv "PresentMon-original.csv" --boundaries scene-boundaries.json --game-pid 12345
py -3 scripts/m78_field_suite.py archive --suite M78-field --out M78-original-evidence.zip
```

Replace all example paths and PID with actual observations. Markers must reflect true same-clock `empty_start_s`, `off_start_s`, `on_start_s`, `end_s` with each section at least 70 s, including the 10 s warmup. **Never fabricate markers from frame numbers or assume the first CSV timestamp is zero.** For an A/B test, run new sessions with distinct IDs and alternate B/A order; one run is initial path screening, not proof of gain.

Run the S4 M75 independent reviewer on a completed manifest if present; this first-stage harness does not create missing monitor metadata, install a PresentMon CLI, claim that the exact game image matched, or infer FPS from Host command counts.

## Gate / next integration

The first combined CI must pass original displayed-frame S4 tests, Host attestation, candidate identity and tamper/invalid-profile controls. Before telling users this is a fully integrated S1–S4 instrumented test, integrate **opt-in real Client FR3** (S2) and bounded DXVK wait/descriptor attribution (S3) into one genuine x86→x64 build and rerun same-session route+pixel CI. Missing original gameplay frame data is reported as unknown. Stable `main` unaffected.

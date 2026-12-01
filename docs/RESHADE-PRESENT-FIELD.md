# ReShade Present field diagnostic — v1.3.5-dev.1

For the ReShade 6.0.1 / DXVK Present stall only. Not a production release, not a fix.

1. Close L4D2 and every L4D2Bridge Host. Back up the three original Bridge binaries.
2. Copy the package's bin directory into the game root, replacing all three matched Bridge binaries. Do not replace bridge.conf, ReShade files, DXVK, or L4N/Evo.
3. Keep the exact failing configuration. Launch once. No extra diagnostic switches are required.
4. If the game is still stalled, allow the watchdog to capture at 2, 15 and 60 seconds if possible. Default UID response hard deadline in this field build is 300 seconds; explicit deadlines remain unchanged. If the game has not recovered after five minutes, close it. If it crashes before this, preserve the logs.
5. Send the latest whole L4D2BridgeLogs session, including api-wait-client.log, api-wait-host-x64.log, present-hang-*.dmp and *.status.txt if present, plus ReShade.log and ReShade.ini from the active ReShade instance. Do not publicly upload memory dumps: even minimal dumps can contain private process data.
6. Restore all three original binaries after testing.

The watchdog uses a separate Host worker and dynamically loads system DbgHelp. It requests at most three standard thread/module minidumps per Host lifetime (not full-memory dumps), and records the outcome in a sidecar file. In-process capture is best effort and may fail or stall; if missing, an external ProcDump capture of L4D2Bridge64.exe remains the fallback. The 1 s API snapshots run on the existing independent diagnostic writer. First 16 SwapChain Present calls record route and backend boundaries; completed slow calls record elapsed time and HRESULT. No protocol layout, resource policy, or backend changes. No stable publication.

If startup succeeds, report whether the previous stall eventually returns. Keep other variables unchanged for the first run.

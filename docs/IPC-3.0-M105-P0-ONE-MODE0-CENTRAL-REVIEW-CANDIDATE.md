# M105 P0 — one default-OFF Mode0 central-review candidate (NO GAME)

## Mainline boundary

Central #29 requests ONE reviewable original-game package, not more
test-host Reset/FIFO adapters. M #146 already built the complete real
original NVIDIA C53 x86 Client32 DLL and x64 Host64 EXE together using
one prepared source tree containing S1 old/new implicit COM, M/S3 real
owner0 map/reset gates and S2 real Reset/ResetEx post-rebuild Ready.

This workflow builds the true x86 Client32, x64 Host64, plus same-source
legacy x86 Host32 (M105 OFF), and imports the official DXVK 2.6.1 x64
V2 receiver binary from GitHub Actions run 49190113773. It validates
that run's success, immutable source-run commit, artifact name and
artifact archive SHA256
90e1c260f5109b58b3a7d02466063880b1d6522d3b11aa684e4064e961276a35.
The pinned backend upstream source commit is
2b1a284f8453baa2bd193709b67e5183074c74ba.

## Critical Reset truth

DEFAULT is client.m105OriginalGameSession = False and
client.m105OriginalDrawMode = 0. The opt-in configuration is included
separately, NEVER installed by the workflow.

Unlike old M105 builds where production positive Reset was always
compiled out, this quarantined experimental Host64 is compiled with
LDB_M105_P0_RESET_HOST_FINALIZER_CANARY=1. After the user consciously
opts into the **separate experimental M105 game session**, it MAY
attempt one-way Reset ONLY when actual original FIFO head, STOP, fully
returned UploadPool loans, S3 COM/Pin preflight and old real implicit
COM reference release/map emptiness all independently pass. Each
failure still denies. One-way HostOwner finalizer rechecks its
frontier before retirement. This is a LAB CANARY, NOT a declaration
of actual game Reset success. Default-off legacy game session does
not activate it.

## Exact integrity checks

The packager fails closed unless actual signed-format PE32/PE64 machine
roles, official261 exported receiver, real M/S1/S2 compiled log markers,
the Client/Host SHA256 of the **same-run** full-program build receipt,
original S1-Host-trace → M one-way canary → actual old COM veto receipt
chain and real ClientLink→HostLink provenance match. A single false
or inconsistent source SHA, backend artifact digest, default-off setting
or missing opt-in separation prevents output. The ZIP embeds the
source receipts, all four binary SHA256s, log analysers, a separate
opt-in config and an explicitly unverified/no-game status.

The archive is for CENTRAL REVIEW only. The workflow never installs,
runs a game, changes stable v1.3.8, turns on Mode1/2 or asserts
physical displayed pixels / FPS / gameplay compatibility.

## One approved real-game session after central review only

1. Before any trial, backup BOTH the complete game's
   bin/.l4d2bridge directory and bin/dxvk_d3d9.dll, preserving
   the prior config and binary checksums. Treat the Client32,
   Host64, Host32, official backend and config as ONE set.
2. Central must authorize the ONE explicit Mode0 lab session
   before anyone uses the separate opt-in configuration.
3. In the same cold-start game session capture old Host COM
   Link/release/map-zero → full running Host original 0xfffc
   source-stop/loan/S3 → actual DXVK backend Reset or ResetEx
   → Client32 original matched UID72 ACK → original Writer
   reopen → new implicit LinkSwapchain/Backbuffer/optional Depth
   → actual Host Present.
4. S4 must independently establish physically CHANGING
   displayed frames. Host Present S_OK, first MUP1, FPS counters
   and sound/input activity alone are not success.
5. If screen freezes, authentication is ambiguous, a newer
   Link remains unverified or backend Reset fails, STOP;
   restore both original backed up file groups and fully
   restart both game and Host. Do not test more old packages
   or change Mode1/2 to compensate.

This review package is NOT a release and NOT approved for players.
The first remaining proof is full production original-game
Client/Host runtime recovery and moving screen pixels, not build CI.

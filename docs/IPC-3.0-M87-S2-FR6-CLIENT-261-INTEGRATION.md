# M87 (M node): S2 FR6 x86-only read-only Client counters in unified 2.6.1

This integration consumes S2's prevalidated FR6 hook and parser from
`research/ipc3-s2-fr6-m79-ready-field` (S2 successful CI #48947183673).
**Only source-only x86 Client observation changes** are incorporated; the
S2 ZIP's old 3.2.1 DXVK/Host binaries are NEVER imported. The M Host
remains the true source-locked M85 DXVK261 v3/v4/v5 route/Reset/S3
collector. Original M86 real-game research bundle remains immutable and
green; this newer experimental branch must independently pass.

S2 FR6 runtime toggle `client.s2Fr6Counters = True` in the same
`bin/.l4d2bridge/bridge.conf`, fully restarted game/Host. Default
False. It captures original seven Shader/Texture API-entry counters,
pre-existing VSFloat skip, queued Generic record counts, and actual
PSCS physical blocks/bytes. It is *read only*, logged after existing
Device writer mutex release. Checkpoints are queued Present/Reset/Destroy
(not displayed frame, not finished Reset), sparse snapshots, not per Draw.

The M87 paired test runs fourth identical profile-A process with FR6 ON
in addition to original A/C/C+shader v5. A+FR6 must preserve all eight
frame hashes exactly against original A OFF; Host M75 Draw/UID and Reset
must remain identical, and S2 true Client log must have a positive
checkpoint with all required field/schema/monotonicity invariants.
All four sessions must retain one official DXVK2.6.1 SHA and same
x86/x64 Bridge compile receipt. M87 does NOT add new renderer features
or claim game FPS/P99. Output must be a separate tested research kit;
never splice its Client into M86 or S2's 3.2.1 package.

M85 v3/v4/v5 and S3 V8/V9 remain independently checked. S4 remains
responsible for actual presented-frame and observer-cost admissibility.

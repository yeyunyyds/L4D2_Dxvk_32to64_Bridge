# v1.3.6-dev.1 — extended reply wait

Replace all three matched Bridge binaries; preserve existing backend and config. Add `client.extendedReplyWait = True` to `bin/.l4d2bridge/bridge.conf` (one value per key) and fully restart. Enabled ordinary verified replies use a 60-second hard deadline, independent of normal retry exhaustion. Explicit deadlines, peer exit, cancellation and protocol checks remain unchanged. Missing/False preserves v1.3.5 behavior. No forced diagnostics, minidumps or network interception changes. Field validation pending.

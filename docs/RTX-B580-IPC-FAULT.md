# Arc B580 / Remix IPC fault diagnostic

This branch is an isolated diagnostic build based on LDB v1.3.5. It is not a replacement for the normal release.

When a Bridge command aborts, the Client logs `IPC_FAULT_DETAIL` before marking the IPC session faulty. The line names the command operation and the queue failure stage. For a vertex-buffer Lock failure, the Client pauses for 10 seconds so an external collector can save x86 game and x64 Host thread dumps while both processes are alive. The original error path then resumes.

The matching build artifact contains all three Bridge binaries. Install them as one set. The General Framework B580 test harness verifies their hashes, watches for the first fault detail, saves both dumps, and records the active test settings. The diagnostic pause changes timing and is only suitable for fault localization.

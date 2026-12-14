# S3 source-audited S2 actual 96 MiB unpaced native gate — success and default retry/watchdog boundary

**Status: S2 actual unpaced 96 MiB native test GREEN** in [S2 Windows CI #49269347993, TERMINAL SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49269347993), tested S2 commit `a28dde1bcc07721407ae403c61038ba69033d0ce`. **Independent S3 source guard GREEN** in [S3 Ubuntu CI #49270285039, TERMINAL SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49270285039); original upstream 3 source Git blobs + actual S2 unpaced runner + workflow Git blob pinned and 10 tampering/adversarial checks pass. These are *two distinct kinds of proof*: actual S2 linked-native full Client/Host on the one hand; S3 static source-interpretation check on the other.

## Proven by S2 real OS processes (not by S3 static source checker)

In the **true original NVIDIA Client32 DLL ↔ Host64 EXE** same-session NVIDIA original 96 MiB channel, 27 × 8 MiB D3D9 VB Lock/Unlock uploads with **NO per-upload Host HRESULT response fence** were submitted; only one final original Host Create/UID reply after all 27. This is different from previous round-ACK-fenced healthy run.

S2 Windows CI printed actual `IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_UNPACED_NATIVE_PASS real_client32=1 real_host64=1 same_guid=1 unpaced_uploads=27 only_final_original_Host_ACK=1 host_real_reader_wraps=2 bytes_exact=226492534 Host_UID_monotonic=1 reader_retry_exhausted=0 no_player_game=1 fps_claim=0`. The exact Host observed CPU source upload total **226,492,534 logical bytes** includes original base VB/IB/Surface and 27 repeated 8 MiB VB payloads; real original Host reader cursor **wrapped twice**, original Host upload UID strictly monotonic, original Client retry exhaustion log absent, final original Host response received. Original NVIDIA seven primary transport sources were not modified. This proves **one default-size uninterrupted 27-update healthy-reader schedule**. It does NOT prove universal asynchronous progress, stopped-reader safety, GPU byte readback, or a visible game frame.

S2 [actual native unpaced full CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49269347993) uploaded:
- Native original **NOT-PLAYER-READY** matched binary pair artifact **ID 16742895462**.
- Source/native/session log/receipt evidence artifact **ID 16741887864**; importantly, its workflow collects `work/ipc1-native/real-resource-*/**/*.log` covering the true fresh `real-resource-unpaced-<UUID>` session, and `work/ipc1-native/real-original-default-96MiB-unpaced-receipt.json`.
- S4 remains responsible for downloading the actual artifacts, SHA-binding the PE32/PE32+ binaries and raw same-GUID x86 Client/x64 Host session logs, and independently verifying host-observed bytes/reply integrity. Presence of an artifact name is not an S4 audit pass.

## Independent S3 exact source/runner audit — deadline warning

S3 [CI #49270285039](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49270285039) compiled **no game code** and made **no performance claim**. It source-locked exactly original NVIDIA `dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e`: original `config/global_options.h` Git object `9433265557a6ccad87d9ea31a7ead27756cda9c2`, `util_semaphore.cpp` `bf0ea563d90d4e6f1d016905a339fd2817f54364`, `util_bridgecommand.cpp` `a3bed63a88cbff78b5db8b7213b4373ea50bc8ec`, plus the **actual original S2 default unpaced runner** `scripts/ipc1_s2_default_unpaced.py` Git blob `49e9d131162d5a0537ec0bb92972ebe1676cae0c`, and S2 Windows workflow `.github/workflows/ipc1-s2-nvidia-original.yml` Git blob `75a3e564b8179464942df9867e96f75d6ad82b33`. Although source guard pinned the S2 snapshot `be685765...`, both S2 file Git blobs **also exactly match** the actual successful tested S2 source at `a28dde1bcc07721407ae403c61038ba69033d0ce`, so the guard covers this run's unchanged runner and workflow, not a later untested script mutation.

The source-specific result:

```text
NVIDIA original clientChannelMemSize       96 MiB
NVIDIA original getSemaphoreTimeout()     RAW commandTimeout = 1000 ms
NVIDIA original getCommandRetries()       commandRetries = 300
NVIDIA original disableTimeouts           True (but not for raw getSemaphoreTimeout)
S2 actual 96MiB unpaced CI watchdog       105 seconds
Nominal finite retry budget               approximately 300 seconds
```

The original named semaphore's `wait()` explicitly uses `GlobalOptions::getSemaphoreTimeout()`, which returns **raw** `commandTimeout` independently of disableTimeouts-adjusted `getCommandTimeout()`. The original `Bridge::syncDataQueue` loop retries and, after exhaustion, **still clears** the protected expected position and reset flag and resumes the Command caller, leading to the separately proven fail-open safety risk under continued withholding. The nominal 1000ms×300 budget is not an exact OS time bound: scheduling, races, number of loop evaluations, and runtime toggles can alter it.

**Consequently, an external watchdog kill at 105 seconds is not itself evidence that NVIDIA original 300×1000ms retry budget has expired, that the original source entered its fail-open continuation, or that a permanent deadlock exists.** It can only establish that sufficient progress was not achieved during that observation window, unless independent original x86 Client logs explicitly record the original retries exhausted marker and subsequent behavior. S3's source-locked guard rejects ten alternative corrupted timeout assumptions, including conflating `getSemaphoreTimeout` with `getCommandTimeout`, reducing retries, and extending S2's watchdog without updating the proof.

S3 source checker `scripts/ipc1_s3_s2_default_unpaced_timeout_guard.py` emits fail-closed JSON with `release_approved=false`, `actual_96MiB_unpaced_result_known_from_this_static_audit=false`, `game_pixels=false`, and `fps=false`. This prevents source-only success receipts from being misrepresented as the S2 actual native result.

## Original negative control and remaining release gate

The actual S2 complete Client32/Host64 reduced-ring [CI #49265753955](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49265753955) previously observed **original source fail-open after explicitly shortened 1 MiB / 25ms×2 finite retry** with a 1500 ms stalled x64 Host. It is an **EXPECTED NEGATIVE**, not an original default 96 MiB game failure. Separately, S3's source-exact x86/Host64 three-Command minimal [CI #49267267368](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49267267368) attested a true pre-Header circular wait but did **not** observe blob corruption in that minimal case. These original negative risks are not logically disproven by the S2 healthy-reader unpaced 27×8MiB pass.

Next accept/reject needs independent S4 byte/SHA review of the new `#49269347993` archived real matched session and a separate, bounded **actual original default 96MiB Host stop/late-recovery** trial where the original named semaphore reader-credit and x86 writer's actual pending/protected cursors are observable. Classify **healthy sustained progress**, **bounded watchdog no-progress**, **verified original source retry exhaustion/fail-open**, **explicit native caller failure**, and **Host byte/UID corruption** separately. The single player candidate ZIP and actual DXVK 2.6.1 minimum visible-frame game smoke are **S2/M central decisions**, not S3 source checker success. No stable v1.3.8, M105, original NVIDIA transport or production binaries changed by S3.

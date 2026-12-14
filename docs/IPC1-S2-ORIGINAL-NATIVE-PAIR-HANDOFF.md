# IPC1 S2 — original NVIDIA native pair handoff (compile-only)

## Evidence and scope

- Experimental branch: `research/ipc1-s2-pristine-nvidia-native`, Draft PR #109, based on `experimental/v1.3.8-ipc1`.
- Original NVIDIA `NVIDIAGameWorks/dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e`. The seven original IPC source Git blob hashes are checked before AND after every adaptation; no version of PR #6, C19 packet implementation, PSCS, or M105 is substituted into those files.
- Windows 2022 original x86 Client32 and x64 Host64 **both compiled successfully in native CI #49220373108** at source commit `0d78489dfbb6c42b0d06c2e5b0a9892d0d28ab72`: `IPC1_S2_NATIVE_COMPILE_PASS role=x86`, `IPC1_S2_NATIVE_COMPILE_PASS role=x64`, concrete `d3d9.dll` and `L4D2Bridge64.exe` file existence verified.
- A newer attestation CI additionally validates actual PE machine and optional-header magic: Client32 0x014c/0x10b, Host64 0x8664/0x20b, both actual SHA256, source-patch SHA256 and the original seven IPC Git object IDs. Its output `work/ipc1-native/paired-binary-receipt.json` **passed in terminal green native CI #49220747226** at source commit `4fbfdbd3523ac06784e64516de62e08c91fa4055`, with log marker `IPC1_S2_NATIVE_PAIR_PE_PROVENANCE_PASS client32_machine=0x014c host64_machine=0x8664 exact_upstream_blobs=7 actual_bridge_two_pid=0 game_pixels=0 player_ready=0`. This attests PE identity and hashes only, not game behavior.
- Dedicated Actions artifact **`ipc1-s2-NOT-PLAYER-READY-native-pair-49220747226`** (GitHub Actions artifact ID `16719739557`, 993221 compressed bytes) contains compiled binary pair and source receipts, strictly for M's isolated laboratory integration. Separate evidence artifact ID `16719804436` retains per-role compile logs. The files can be obtained from the CI run page; they are **not** a tested game package. It is **NOT** a drop-in player installation or benchmark package.

## Native source adaptation evidence

`scripts/prepare_ipc1_nvidia_original.py` fetches exact NVIDIA upstream, preserves the seven original transport source files and applies only original LDB nontransport patch hunks. `scripts/stage_ipc1_s2_outer_abi.py` restores the original on-wire protocol across original Client ShaderConstant/Stream/Indices/Query and VB/IB Unlock, paired with upstream Host handlers for Stream/Indices/VB/IB, the original Host readback response helper, and original Client Surface Unlock. It adapts LDB's outer `Command` lifetime to genuine original destructor-publish semantics, original Boolean running flag and original wait signature. C19 Client packet constructors are rejected after stage, and each transplanted method carries SHA256 proof.

**Not a pure one-variable performance A/B:** restoring original application-layer command handlers/serializers disables later LDB state-dedup, some ATI pitch/color/readback instrumentation, and introduces a non-game tested Volume preflight/fatal fail-closed branch. This delta must be accounted for by S4 rather than attributed solely to IPC algorithm.

## Blocking safety acceptance before gameplay

M must demonstrate actual `d3d9.dll` x86 Client ↔ `L4D2Bridge64.exe` x64 Host two PID publication, UID/reply matching, command and data-ring wrap, and failure propagation **with the actual BridgeCommand and syncDataQueue code**, not S3's independent sidecar. Apply S3 #112 real original `IpcChannel` event oracle and 11 deterministic Lock/Unlock, Upload, overflow, scene-epoch vectors. Test original Host/Client mismatched hashes, timeout/exit and incomplete uploads; reject silent loss. Gate actual visible rendering and GPU performance behind correctness; S4 #110 compares identical games, DXVK 2.6.1, mods and scenes, ABBA/BAAB repeated capture, visible-frame sample and frozen-screen exclusion.

Do not perform an uninstructed game installation, publish a release, or report FPS improvement from this compile-only pair. Stable v1.3.8 and M105 frozen-screen mainline are unchanged.

# S1 · latest S3 VerifiedDeviceRegistry callback reentry against real M105 DXVK261

**Parent already GREEN:** [S1 #80 native official261 CI #49061946937 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49061946937) proved actual x64 module-originated D3D9, M original Public UID-V2, x86 M101 304B, real pixels, original-vs-checked S3, and SAME-device Reset on the parent M-owned **older verified-wrapper** source.

## New change: exactly one S3 core source module

Newer S3 [PR #67](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/67) changed `m102_verified_device.h` from M previous blob `9aadc56acbeee98ce13ccd72ef4687b2df973cef` to `53cdd0b4aa50f525fbd14db0700412fb4b5e9cf8`, ensuring static COM `QueryInterface/GetDevice`, reentrant dynamic checks, original Registry acquire/retire COM operations and final release do **not** run with `VerifiedDeviceRegistry::mutex_` held. An `activeOperations_` counter and `resetting_` fence refuse Reset until the underlying native callback/counted operation returns. Original lower `m102_registry.cpp` code (blob `8c6e72cf990e777768e2060178774aee404d41a6`) retains `pendingDrops/lossEvents` and final COM-release-before-Pin-drain semantics.

This PR uses the exact S3 published new file on top of the same **already-GREEN parent** S1 real-DXVK native fixture, changes no game Host/Client/Writer, and updates only the exact source-lock JSON script for the new blob and barrier invariants. Compare every previous successful official261 golden pixel, actual D3D9 Device HMODULE, wrong-module negative, original UID-fail-closed, original vs checked registry, in-flight Pin Busy Reset, epoch/generation replacement, real VS/PS constant state and full legacy C62/M79.

**Real CI:** [#49064047771](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064047771), pending until terminal; no new success claimed yet. It is not a new intra-game test, original PSCS production CreateDevice and first frame still M-owned.

## Source-version caveat: new M Host control-fence argument

M #76 independently added one more Host Session creation flag after S1 parent: exact new M `m105_original_s3_device_binding.h` blob `893d9b0cbe64c785ef3a59dd1e635e82a9e1435b`, adding an optional `observedCompletedOriginalControlFence=false` to `installRealS3OriginalSession` and forwarding it to M's handshake. Parent source blob `833491d0d5bbaa19cd8da6265546bbca8fc5132e` differs **only in this handshake API**, not the Host `actualDxvkModuleOwnsHostDevice` validator or native S3 COM device ownership. This child intentionally holds the original M Host API constant so that **the verified S3 wrapper is the only variant under native DXVK261 test**. This proof therefore does **not** qualify the newer original-game control fence / session handshake; M's original Native+C53 and authenticated Reply tests own that change.

Even if CI is green, M still must update its `prepare_m105_original_s3_verified_host.py` exact locked S3 source and recompile actual game x64 Host with new verified S3, exercise source control fence/Client arm, and verify actual game loaded DLL and first frame. Checked S3 local cost remains NO-GO and option default OFF; v1.3.8/M90/M99 and M100 untouched.

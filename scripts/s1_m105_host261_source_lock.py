#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 3.0.1 M-owned actual Host261 + new S3 COM Release race source lock.

DOES NOT arm the original PSCS, install into a game, or claim in-game pixels.
Runs before real official DXVK261 build. Stop on S3/M105 drift, rather than
silently mislabel an old (already green) S1 fixture as the new release fix.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

M100_SHA="1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff"
UPSTREAM_DXVK="2b1a284f8453baa2bd193709b67e5183074c74ba"
EXPECTED_BLOBS={
 "m102_registry.cpp":"b28e6c0443dbd2af2f6ebf3da824535336d51cff",
 "m102_registry.h":"29bf2853bbdc6b390b2131d4b6a6c36c8ececcb5",
 "m102_verified_device.h":"2f6fd0c0b7fcfd9612f306780064f6e518baefd4",
 "m102_d3d9_attestation.h":"6764731dc1c0487854be05a2e31b80b07eed2dab",
 "m102_m105_verified_adapter.h":"6191aac946b32e1373ab39f7301ebf0620ed5146",
 "m105_original_s3_device_binding.h":"e66a0be61944ede4fd5f07baa2b1bc91b9eef4ef",
 "m105_host_dxvk_v2_adapter.h":"3035410ffc7bc9eb1a3af585f354fe21c44cbc37",
 "m105_dxvk_uid_v2.h":"8850152d9d58937ee188d0da14c9ab0c0a8483bf",
}
def git_blob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    root=args.repo.resolve()
    dxvk=args.dxvk.resolve()
    revision=subprocess.check_output(
        ["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if revision!=UPSTREAM_DXVK:
        raise RuntimeError("M105 S1 requires exact official DXVK261 upstream SHA")
    source=root/"experiments"/"ipc-3.0"/"direct-span"
    header=(source/"m100_contract.h").read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(header).hexdigest()!=M100_SHA:
        raise RuntimeError("M100 original immutable v1 wire SHA drift")
    recorded={}
    for file,expected in EXPECTED_BLOBS.items():
        data=(source/file).read_bytes().replace(b"\r\n",b"\n")
        actual=git_blob(data)
        if actual!=expected:
            raise RuntimeError(f"Refuse older/different S3 race or M Host: {file}: {actual}")
        recorded[file]={"git_blob":actual,"sha256":hashlib.sha256(data).hexdigest()}
    # Explicit fail-closed invariants: no relaxation of original release barrier
    # and no fake Host-device COM/module validation.
    core=(source/"m102_registry.cpp").read_text(encoding="utf-8")
    host=(source/"m105_original_s3_device_binding.h").read_text(encoding="utf-8")
    for needle in ("pendingDrops","resetting","lossEvents"):
        if needle not in core:
            raise RuntimeError("S3 ordered COM Release/Reset race fix missing")
    # Do not mislabel ordinary renderer reset as an old-session drain.
    # Pin both the S3 strict API and production M Host owner callsite.
    if "resetAfterRetirement" not in (source/"m102_verified_device.h").read_text(encoding="utf-8") or "preflightOriginalHostRevocation" not in (source/"m102_verified_device.h").read_text(encoding="utf-8") or "releasingPins==0" not in (source/"m102_m105_verified_adapter.h").read_text(encoding="utf-8") or "verified_.resetAfterRetirement(identity_,next)" not in host:
        raise RuntimeError("M original Host strict COM Release/old-slot drain barrier missing")
    for needle in ("actualDxvkModuleOwnsHostDevice",
                   "GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS",
                   "proveOldEpochDrained","installRealS3OriginalSession",
                   "canBeginOriginalHostEpochRevocation",
                   "verified_.preflightOriginalHostRevocation(identity_)"):
        if needle not in host:
            raise RuntimeError("M original actual Host module/session gate missing")
    output={
      "schema":"ldb.s1.m105.host261.official-module-s3-release-race-proof.v1",
      "source":"M-owned M105 integration + latest S3 outside-lock reentry guard, exact git blob verified",
      "official_dxvk261_git_sha":revision,
      "original_m100_header_sha256":M100_SHA,
      "native_host_verified_s3_sources":recorded,
      "original_s3_release_com_pending_barrier":True,
      "original_host_actual_dxvk_vtable_module_gate":True,
      "actual_game_client_armed":False,
      "original_pscs_game_hit":False,
      "original_game_first_frame":None,
      "game_present_p99_ms":None,
      "scope":"real Windows official261 native-Vulkan fixture only"
    }
    args.out.write_text(json.dumps(output,indent=2)+"\n",encoding="utf-8")
    print("S1_M105_HOST261_ORIGINAL_RACE_SOURCE_PIN_PASS")
if __name__=="__main__":
    main()

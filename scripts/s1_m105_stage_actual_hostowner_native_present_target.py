#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 optional native evidence added ONLY to generated M #107 test TU.

The original C53 source, real Owner, Client/Host, S3 Registry, Reset, M100
and DXVK261 are untouched. This is not a game Present or pixel witness.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT
import prepare_m105_original_physical_full_hostowner_fixture as m

OUT=m.OUT
GENERATED=m.OUTPUT
MANIFEST=OUT/"m105-original-production-fixture.json"
SRC=ROOT/"experiments/ipc-3.0/direct-span"
TARGET=OUT/"ipc_full"
FILES=("m105_p0_present_surface_probe.h",
       "m105_p0_owner_present_attestation.h")
EXPECTED={
    "m105_p0_present_surface_probe.h":
        "330effa40fb195cc88ded299d21d8fe7ad2f6914",
    "m105_p0_owner_present_attestation.h":
        "24509af8bc6ef2d4f8360744b6aa48adf2739469",
}
OUT_MANIFEST=OUT/"s1-m105-hostowner-live-target-probe.json"

def sha(data):
    return hashlib.sha256(data).hexdigest()
def gitblob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def patch(c):
    # A second staged invocation must FAIL CLOSED. The original M include
    # and installed-Owner marker legitimately survive the first injection.
    # Without this explicit guard a second pass would add another COM
    # probe and a second positive log marker into one physical FIFO run.
    if ("S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS" in c or
        'm105_p0_owner_present_attestation.h' in c):
        raise ValueError("duplicate S1 actual HostOwner Presenter overlay")
    # Only add a native Windows x64 test at the REAL 0xfffd HostOwner's
    # positive post-install point, before CreateVB and original 0xfffc STOP.
    inc='#include "ipc_full/m105_original_create_device_host.h"'
    if c.count(inc)!=1:raise ValueError("M source include drift")
    c=c.replace(inc,inc+"\n#if defined(_WIN64)\n"
                '#include "ipc_full/m105_p0_owner_present_attestation.h"\n'
                "#endif",1)
    anchor='    std::puts("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS"\n'
    if c.count(anchor)!=1:raise ValueError("M #107 authentic Owner marker drift")
    # The claim is created from M's already accepted original Owner DeviceKey
    # and its true local DXVK261 COM Device9. This does not prove the
    # production optional reader gate; #101 source-native tests own that gate.
    extra=r'''#if defined(_WIN64)
     ldb_m105_p0_owner_present::BorrowedOriginalPresentClaim s1Claim{};
     s1Claim.expected=actualDevice;
     s1Claim.key=ownerHostKey;
     const auto s1DeviceSnapshot=
       ldb_m105_p0_owner_present::deviceOnBackend(
           s1Claim,actualDevice,nullptr);
     m105Check(owner.installed() &&
       s1DeviceSnapshot.presentBelongsToAuthenticatedSession &&
       s1DeviceSnapshot.chainResolved &&
       s1DeviceSnapshot.chainBelongsToDevice &&
       s1DeviceSnapshot.backbufferRead &&
       s1DeviceSnapshot.backbufferValidDimensions &&
       s1DeviceSnapshot.presentParametersRead &&
       s1DeviceSnapshot.presentWindowAlive &&
       s1DeviceSnapshot.swapchainTag!=0 &&
       s1DeviceSnapshot.windowTag!=0 &&
       s1DeviceSnapshot.sessionTag!=0 &&
       s1DeviceSnapshot.streamId==ownerHostKey.streamId &&
       s1DeviceSnapshot.deviceEpoch==ownerHostKey.deviceEpoch,
       "S1 actual M HostOwner official261 Device9/SwapChain/HWND non-pixel provenance");
     const ldb_m105_p0_owner_present::BorrowedOriginalPresentClaim noOwner{};
     const auto s1Unknown=
       ldb_m105_p0_owner_present::deviceOnBackend(
           noOwner,actualDevice,nullptr);
     const auto s1Foreign=
       ldb_m105_p0_owner_present::deviceOnBackend(
           s1Claim,reinterpret_cast<IDirect3DDevice9*>(
             static_cast<uintptr_t>(0x1234)),nullptr);
     m105Check(!s1Unknown.deviceSupplied &&
        !s1Unknown.presentBelongsToAuthenticatedSession &&
        !s1Foreign.deviceSupplied &&
        !s1Foreign.presentBelongsToAuthenticatedSession,
        "S1 missing Owner or foreign COM receiver denies BEFORE extra getters");
     std::puts("S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS"
       " original_fffd=1 s3_owner_installed=1 real_device9=1"
       " chain_owner=1 native_backbuffer=1 hwnd_alive=1"
       " owner_epoch=1 absent_foreign_fail_closed=1"
       " present_issued=0 moving_pixels=0 game_reset=0");
#endif
'''
    return c.replace(anchor,extra+anchor,1)

def main():
    data=json.loads(MANIFEST.read_text(encoding="utf-8"))
    current=GENERATED.read_bytes().replace(b"\r\n",b"\n")
    if data.get("schema")!="ldb.ipc3.m105.physical-real-full-hostowner.v1":
        raise RuntimeError("not the true original M #107 HostOwner fixture")
    if sha(current)!=data.get("native_fixture_sha256"):
        raise RuntimeError("source hash does not match M generated test manifest")
    # Require M's test gate to remain production-game OFF.
    if data.get("real_game_reset") is not False or \
       data.get("gameplay_tested") is not False or \
       data.get("game_session_reset_positive_enabled") is not False:
        raise RuntimeError("refuse S1 probe on game-enabled source")
    copies={}
    for name in FILES:
        original=(SRC/name).read_bytes().replace(b"\r\n",b"\n")
        if gitblob(original)!=EXPECTED[name]:
            raise RuntimeError("S1 proven original Presenter source changed "+name)
        target=TARGET/name
        if target.exists():
            raise RuntimeError("S1 probe native header already staged")
        target.write_bytes(original)
        copies[name]=sha(original)
    patched=patch(current.decode("utf-8")).encode("utf-8")
    GENERATED.write_bytes(patched)
    data["native_fixture_sha256"]=sha(patched)
    data["s1_present_probe_test_only"]=True
    data["s1_present_probe_issued_present"]=False
    data["real_game_pixels"]=False
    MANIFEST.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    OUT_MANIFEST.write_text(json.dumps({
       "schema":"ldb.s1.m105.actual-hostowner-native-present-target-only.v1",
       "original_m_hostowner_fixture_before_sha256":sha(current),
       "test_only_fixture_after_sha256":sha(patched),
       "copy_source_sha256":copies,
       "changed_original_m_sources":False,
       "real_hostowner_s3_registration_still_required":True,
       "extra_backend_dispatch":False,
       "real_present_issued":False,
       "moving_game_pixels_proven":False,
       "game_reset_proven":False,
    },sort_keys=True,indent=2)+"\n")
    print("S1_M105_ACTUAL_HOSTOWNER_NATIVE_PRESENTER_TARGET_STAGED_PASS"
       " original_m_source_unchanged=1 native_real_device9=1"
       " s3_owner_stays_original=1 off_by_default=1 no_extra_present=1")

if __name__=="__main__":
    main()

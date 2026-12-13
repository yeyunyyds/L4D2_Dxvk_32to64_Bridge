#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-static verification, NOT runtime CPU or hardware call telemetry.

Audit the actually staged, pinned official DXVK261 device implementation.
Counts public D3D9 wrapper *syntactic call sites* inside the isolated M103
private state/Draw body, and prevents passing mere renamed wrappers as DXVK
internal execution. Leave M105 public-setter receiver untouched.
"""
import argparse
import json
import re
from pathlib import Path

BEGIN="  ldb_m100::Delivery D3D9DeviceEx::M103ApplyPrivateDecoded("
END="  void D3D9DeviceEx::C61ApplyNativeTextureDrawBatch("
PRIVATE=("C51SetStreamSourceUnlocked","C51SetIndicesUnlocked",
         "C61SetStateTextureUnlocked","SetShaderConstants<",
         "C50DrawIndexedPrimitiveUnlocked")
PUBLIC=("SetStreamSource","SetIndices","SetTexture",
        "SetVertexShaderConstantF","SetPixelShaderConstantF",
        "DrawIndexedPrimitive","SetVertexShader","SetPixelShader")

def audit(root:Path):
    parent=root/"src/d3d9"
    cpp=(parent/"d3d9_device.cpp").read_text(encoding="utf-8")
    hdr=(parent/"d3d9_device.h").read_text(encoding="utf-8")
    rc=(parent/"m103_dxvk_receiver.cpp").read_text(encoding="utf-8")
    if cpp.count(BEGIN)!=1 or cpp.count(END)!=1:
        raise ValueError("M103 original DXVK private implementation marker drift")
    begin=cpp.index(BEGIN)
    end=cpp.index(END,begin+1)
    body=cpp[begin:end]
    sites={name:len(re.findall(r"(?<![A-Za-z0-9_])"+re.escape(name)+r"\s*\(",body))
           for name in PUBLIC}
    inner={name:body.count(name) for name in PRIVATE}
    if any(sites.values()):
        raise ValueError("M103 private body calls public D3D9 wrapper: "+str(sites))
    expected_inner={name:(2 if name=="SetShaderConstants<" else 1)
                    for name in PRIVATE}
    if inner!=expected_inner:
        raise ValueError("M103 private body not using all exact original inner bodies")
    if body.count("LockDevice()")!=1:
        raise ValueError("M103 private must acquire exactly one device lock per span")
    if "M103ApplyPrivateDecoded(" not in hdr:
        raise ValueError("M103 real DXVK device declaration missing")
    checks=("decodeOnce(borrowed,bytes,*trusted,decoded)",
            "if(requireOriginalUid)",
            "ScopedPins pins(provider)",
            "g_m103PrivateMode.load",
            "concrete->M103ApplyPrivateDecoded(decoded")
    positions=[rc.find(x) for x in checks]
    if -1 in positions or positions!=sorted(positions):
        raise ValueError("M103 UID v2 / Pin / internal apply order is not verified")
    if "std::atomic<uint32_t> g_m103PrivateMode{0}" not in rc:
        raise ValueError("M103 private route default OFF not source-proven")
    if "return submitImpl(device,borrowed,bytes,trusted,grantedCapacity," not in rc:
        raise ValueError("M103 original public v2 baseline altered")
    return {
       "schema":"ldb.s1.m103.dxvk261.private-source-call-audit.v1",
       "scope":"static calls in real staged DXVK261 TU; not runtime trace",
       "public_wrapper_call_sites_in_private_body":sites,
       "total_public_wrapper_call_sites_in_private_body":sum(sites.values()),
       "existing_original_internal_call_sites":inner,
       "lock_device_call_sites":1,
       "original_uid_v2_before_pin":True,
       "original_M100_decodeOnce":True,
       "default_public_route":True,
       "actual_game_cpu_fps_p99":None}
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--dxvk",required=True,type=Path)
    a.add_argument("--out",required=True,type=Path)
    o=a.parse_args()
    receipt=audit(o.dxvk.resolve())
    o.out.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("S1_M103_PRIVATE_STAGED_DXVK261_PUBLIC_WRAPPER_CALL_SITES_ZERO_SOURCE_PASS")

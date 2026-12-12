#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Only compose M100 S1 M103 on official261 + already verified S1 v5/C62/M79.
The ABI file is copied verbatim, source-locked to M100 unique header SHA256.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

PIN="2b1a284f8453baa2bd193709b67e5183074c74ba"
M100="1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff"

SEAM={
    "m105_integration_seam.h":"1b9f5b076ff465a8b5cb1852fd7d1c244b14f043c7f88a5654d109705e0822a0",
    "m100_host_handoff.h":"f12d8245c5217cca1e3c6514e7d5dbca4ebf5af1afff97e1aa53c2460c828959",
}

def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument("--dxvk",required=True,type=Path)
    arg.add_argument("--module",required=True,type=Path)
    arg.add_argument("--manifest",required=True,type=Path)
    o=arg.parse_args()
    dxvk=o.dxvk.resolve()
    src=o.module.resolve()
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,
           text=True).strip()
    if rev!=PIN:raise RuntimeError("M103 refuses non-official DXVK261")
    raw_header=(src/"m100_contract.h").read_bytes()
    # Git-for-Windows checkout can make a text header CRLF while the
    # authoritative GitHub raw blob (and M100's SHA) is canonical LF.
    # Accept ONLY this one deterministic newline normalization; no edits.
    canonical_header=raw_header.replace(b"\r\n",b"\n")
    checkout_sha=hashlib.sha256(raw_header).hexdigest()
    actual_sha=hashlib.sha256(canonical_header).hexdigest()
    if actual_sha!=M100:
        raise RuntimeError("M103 requires unique M-approved M100 wire header SHA; "
                           "raw="+checkout_sha+" canonical="+actual_sha)
    dest=dxvk/"src/d3d9"
    if not (dest/"s1_v5_shader_receiver.cpp").is_file() or not (
              dest/"c62_dxvk_buffer_upload_receiver.cpp").is_file():
        raise RuntimeError("M103 requires S1 verified original v5+C62 overlay")
    if (dest/"m103_dxvk_receiver.cpp").exists():
        raise RuntimeError("M103 duplicate overlay not allowed")
    meson=dest/"meson.build"
    original=meson.read_text(encoding="utf-8")
    anchor="  's1_v5_shader_receiver.cpp',"
    if original.count(anchor)!=1:
        raise RuntimeError("M103 DXVK261 S1 Meson source drift")
    after=original.replace(anchor,anchor+"\n  'm103_dxvk_receiver.cpp',",1)
    changed={}
    for name,pin in SEAM.items():
        data=(src/name).read_bytes().replace(b"\r\n",b"\n")
        if hashlib.sha256(data).hexdigest()!=pin:
            raise RuntimeError("M105 header drift: "+name)
        (dest/name).write_bytes(data)
        changed[name]=pin
    for name in ("m100_contract.h","m103_dxvk_receiver.h",
                 "m103_m105_consume.h","m103_dxvk_receiver.cpp"):
        path=src/name
        if not path.is_file():raise RuntimeError("M103 required source absent "+name)
        if name=="m100_contract.h":
            (dest/name).write_bytes(canonical_header)
        else:
            shutil.copyfile(path,dest/name)
        changed[name]=sha(dest/name)
    meson.write_text(after,encoding="utf-8",newline="\n")
    changed["meson.build"]=sha(meson)
    receipt={"schema":"ldb.s1.m103.source-lock.v1",
             "official_dxvk":PIN,"m100_header_sha256":M100,
             "m100_windows_checkout_sha256":checkout_sha,
             "runtime_default_enabled":False,
             "new_wire_opcode_count":0,"m100_abi_modified":False,
             "host_client_modified":False,
             "real_dxvk_build_and_pixel_required":True,"files":changed}
    o.manifest.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("S1_M103_OFFICIAL261_M100_PINNED_SOURCE_OVERLAY_PASS")

if __name__=="__main__":
    main()

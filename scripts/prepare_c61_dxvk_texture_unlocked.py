#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C61 source-locked research-only SetTexture DXVK frontend-lock extraction.

Requires the exact pinned permissively licensed public DXVK source. This
overlay is NOT part of active C51/C59 build scripts and does NOT enable v4.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
from prepare_c48_dxvk_single_lock import PIN, once


def extract(dxvk: Path):
    current = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=dxvk,
        text=True).strip()
    if current != PIN:
        raise RuntimeError("C61 refuses unpinned DXVK revision: " + current)
    root = dxvk / "src/d3d9"
    cpp_path, header_path = root / "d3d9_device.cpp",root / "d3d9_device.h"
    cpp, header = cpp_path.read_text(encoding="utf-8"),header_path.read_text(encoding="utf-8")
    cpp_start = """  HRESULT D3D9DeviceEx::SetStateTexture(DWORD StateSampler, IDirect3DBaseTexture9* pTexture) {
    D3D9DeviceLock lock = LockDevice();

"""
    cpp_replace = """  HRESULT D3D9DeviceEx::SetStateTexture(DWORD StateSampler, IDirect3DBaseTexture9* pTexture) {
    D3D9DeviceLock lock = LockDevice();
    return C61SetStateTextureUnlocked(StateSampler,pTexture);
  }

  // C61 internal backend for a FUTURE separately negotiated native v4 batch.
  // Caller already owns EXACTLY ONE D3D9DeviceLock, and retains the same
  // typed same-device COM texture reference until synchronous return.
  HRESULT D3D9DeviceEx::C61SetStateTextureUnlocked(
          DWORD StateSampler,IDirect3DBaseTexture9* pTexture) {
"""
    header_from = "    HRESULT SetStateTexture(DWORD StateSampler, IDirect3DBaseTexture9* pTexture);"
    header_to = header_from + """
    // Experimental internal v4 helper; caller MUST already hold device lock.
    HRESULT C61SetStateTextureUnlocked(DWORD StateSampler,IDirect3DBaseTexture9* pTexture);"""
    if cpp.count(cpp_start)!=1 or header.count(header_from)!=1:
        raise RuntimeError("C61 original SetStateTexture frontend seam drift")
    if "C61SetStateTextureUnlocked" in cpp or "C61SetStateTextureUnlocked" in header:
        raise RuntimeError("C61 double overlay refused")
    replacement_cpp=once(cpp,cpp_start,cpp_replace)
    replacement_hdr=once(header,header_from,header_to)
    # The public SetTexture and normal SetStateTexture wrapper still honor
    # original D3D9 semantics. Only the FUTURE v4 receiver may call
    # C61SetStateTextureUnlocked under the batch's already-held lock.
    assert replacement_cpp.count("HRESULT D3D9DeviceEx::C61SetStateTextureUnlocked(")==1
    assert replacement_cpp.count("HRESULT D3D9DeviceEx::SetStateTexture(")==1
    assert replacement_cpp.count("return C61SetStateTextureUnlocked(StateSampler,pTexture);")==1
    data = {
        "revision": current, "candidate": "C61",
        "abi": 4, "runtime_enabled": False,
        "v3_export_modified": False,
        "status": "source-extraction-only-build-required",
        "files": {}
    }
    for p,old,new in ((cpp_path,cpp,replacement_cpp),(header_path,header,replacement_hdr)):
        p.write_text(new,encoding="utf-8",newline="\n")
        data["files"][p.name] = {
            "before": hashlib.sha256(old.encode()).hexdigest(),
            "after": hashlib.sha256(new.encode()).hexdigest()
        }
    print("C61_PINNED_DXVK_SET_TEXTURE_SINGLE_LOCK_EXTRACTION_PASS",current)
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--manifest",type=Path)
    args=p.parse_args()
    result=extract(args.dxvk.resolve())
    if args.manifest:
        args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

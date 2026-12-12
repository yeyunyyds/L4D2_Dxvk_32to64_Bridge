#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reuse verified DXVK backends from v1.3.7 complete ZIP, replace EXACTLY 3 Bridge binaries.

No DXVK recompilation or modification; preserve licensing, defaults and third-party assets.
The v1.3.7 complete ZIP must come from the repository's existing GitHub Release.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PATCH=ROOT/"dist/pscs-native-v138-official"
TRIPLET=(
    "bin/dxvk_d3d9.dll",
    "bin/.l4d2bridge/L4D2Bridge64.exe",
    "bin/.l4d2bridge/L4D2Bridge32.exe",
)
DXVK=("bin/.l4d2bridge/d3d9vk_x64.dll","bin/.l4d2bridge/d3d9vk_x86.dll")

def sha(data):return hashlib.sha256(data).hexdigest()
def load(archive):
    files={}
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            name=info.filename.replace("\\","/")
            if info.is_dir():continue
            if name.startswith("/") or any(part in ("","..") for part in name.split("/")):
                raise ValueError("Unsafe full package path: "+name)
            if name in files:raise ValueError("Duplicate full package file "+name)
            files[name]=z.read(info)
    return files

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    args=p.parse_args()
    if os.environ.get("LDB_V138_OFFICIAL_RELEASE")!="1":
        raise ValueError("Requires release build flag")
    base=load(args.base)
    if "VERSION" not in base or base["VERSION"].strip()!=b"1.3.7":
        raise ValueError("Expected only official v1.3.7 full package as base")
    if not set(TRIPLET+DXVK).issubset(base):
        raise ValueError("Base full package missing a matched backend or Bridge binary")
    build=json.loads((PATCH/"BUILD-INFO.json").read_text(encoding="utf-8"))
    if (build.get("release_version")!="1.3.8" or
        build.get("variant")!="pscs-native-v138-official" or
        build.get("distribution")!="prerelease" or
        len(build.get("files",{}))!=3):
        raise ValueError("Mismatched official triplet metadata")
    # Validate and preserve BOTH original DXVK backends exactly.
    preserved={k:sha(base[k]) for k in DXVK}
    try:
        original=json.loads(base.get("SHA256.json",b"{}").decode("utf-8"))
    except ValueError as exc:
        raise ValueError("Original full package has invalid SHA256") from exc
    for item in (*TRIPLET,*DXVK):
        if item in original and sha(base[item])!=original[item]:
            raise ValueError("v1.3.7 full package hash mismatch for "+item)
    for item in TRIPLET:
        actual=(PATCH/item).read_bytes()
        if sha(actual)!=build["files"][item] or build["build_id"].encode() not in actual:
            raise ValueError("Triplet SHA or build identity mismatch: "+item)
        base[item]=actual
    base["VERSION"]=b"1.3.8\n"
    docs={
      "README.md":"README.md",
      "LDBREADME.md":"LDBREADME.md",
      "CHANGELOG.md":"CHANGELOG.md",
      "docs/RELEASE-V1.3.8.md":"docs/RELEASE-V1.3.8.md",
    }
    for dest,source in docs.items():
        base[dest]=(ROOT/source).read_bytes()
    base["BUILD-INFO.json"]=json.dumps(dict(build,package_kind="full",
        dxvk_source="unchanged bundled v1.3.7 official DXVK 2.6.1 backends",
        preserved_dxvk_sha256=preserved),indent=2).encode()+b"\n"
    hashes={k:sha(base[k]) for k in TRIPLET+DXVK}
    base["SHA256.json"]=json.dumps(hashes,indent=2).encode()+b"\n"
    if any(sha(base[k])!=v for k,v in preserved.items()):
        raise ValueError("DXVK backend was altered")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    if args.output.exists():raise FileExistsError(args.output)
    with zipfile.ZipFile(args.output,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for k in sorted(base):
            z.writestr(k,base[k])
    final=load(args.output)
    assert set(final)==set(base) and all(sha(final[k])==sha(v) for k,v in base.items())
    assert final["VERSION"].strip()==b"1.3.8"
    for item in TRIPLET:
        assert sha(final[item])==build["files"][item]
    for item,digest in preserved.items():
        assert sha(final[item])==digest
    print("V138_FULL_REUSED_DXVK_AND_MATCHED_TRIPLET_PASS",args.output,flush=True)

if __name__=="__main__":main()

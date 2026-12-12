#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 M90 complete drop-in OFFLINE analysis module for genuine M87 FR6 logs.

No Client/Host/DXVK binaries are supplied or modified. M90 baseline stays frozen.
The archive's exact every-file SHA manifest is self-verifying and fails closed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="ldb.s2.m90.offline-source-module.v1"
BASE="1aa806e2d81ace8fc9bc29d540163758066138c8"
MANIFEST="S2-M90-MODULE-MANIFEST.json"
FILES={
  "measurement/s2_source/s2_m90_source_reduction.py":
     ROOT/"scripts/s2_m90_source_reduction.py",
  "measurement/s2_source/analyze_s2_fr3_client_log.py":
     ROOT/"scripts/analyze_s2_fr3_client_log.py",
  "measurement/s2_source/README.md":
     ROOT/"docs/IPC-3.0-S2-M90-SOURCE-REDUCTION.md",
}
def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(ok:bool,why:str):
    if not ok:raise ValueError("S2 M90 module rejected: "+why)

def manifest_for(contents):
    return {
      "schema":SCHEMA,
      "official_dxvk261_base_m87_source_commit":BASE,
      "m90_field_binary_replacement":False,
      "m90_frozen_field_compatible_as_optional_offline_addon":True,
      "requires_fr6_client_log_to_populate_counters":True,
      "in_game_fps_proven":False,
      "additional_safe_elision_proven":False,
      "all_module_payload_sha256":{p:sha(v) for p,v in sorted(contents.items())},
    }

def verify_bytes(raw):
    need(MANIFEST in raw,"manifest absent")
    manifest=json.loads(raw[MANIFEST])
    need(manifest.get("schema")==SCHEMA and
         manifest.get("official_dxvk261_base_m87_source_commit")==BASE and
         manifest.get("m90_field_binary_replacement") is False and
         manifest.get("in_game_fps_proven") is False and
         manifest.get("additional_safe_elision_proven") is False,
         "incorrect version or game performance claim")
    files=manifest.get("all_module_payload_sha256")
    need(isinstance(files,dict) and
         set(files)==(set(raw)-{MANIFEST}) and
         set(files)==set(FILES),
         "payload missing, extra or untrusted path")
    for name,expected in files.items():
        need(sha(raw[name])==expected,"mismatched payload SHA "+name)
    return manifest

def build(output:Path):
    need(not output.exists(),"refuse overwrite independent proven artifact")
    contents={}
    for name,path in FILES.items():
        need(path.is_file(),"source file missing: "+name)
        contents[name]=path.read_bytes()
    meta=manifest_for(contents)
    contents[MANIFEST]=(
        json.dumps(meta,sort_keys=True,indent=2)+"\n").encode("utf-8")
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,payload in sorted(contents.items()):
            z.writestr(name,payload)
    with zipfile.ZipFile(output) as z:
        need(len(z.namelist())==len(set(z.namelist())),
             "duplicate zip member names")
        verify_bytes({n:z.read(n) for n in z.namelist()})
    (output.parent/(output.name+".sha256")).write_text(
        sha(output.read_bytes())+"  "+output.name+"\n",encoding="utf-8")
    print("S2_M90_OFFLINE_FR6_SOURCE_MODULE_EXACT_PAYLOAD_PASS",
          len(FILES),sha(output.read_bytes()))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    build(a.out)

if __name__=="__main__":
    main()

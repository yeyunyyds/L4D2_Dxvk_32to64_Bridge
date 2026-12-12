#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Package ONE complete, hash-locked M79 + S2 FR6 field candidate.

Never ships a loose x86 d3d9.dll to mix with another Host or DXVK.
Assumes M's existing real seven-mode paired pixel/UID/Reset acceptance,
not a synthetic standalone benchmark. No user installation is performed.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

BASE_M79_SHA="434b84cb40a230e80b1b8d750d42a9b16af2e0d2"
REQUIRED_BINARY=(
    "bin/dxvk_d3d9.dll",
    "bin/.l4d2bridge/L4D2Bridge64.exe",
    "bin/.l4d2bridge/L4D2Bridge32.exe",
    "bin/.l4d2bridge/d3d9vk_x64.dll",
)
REQUIRED_FIELD=(
    "bin/.l4d2bridge/bridge.conf",
    "BUILD-INFO.json",
    "M76-MODES.json",
    "M77-ROUTE-ATTESTATION.json",
    "measurement/analyze_s2_fr3_client_log.py",
    "measurement/m75_presentmon_import.py",
    "measurement/m78_field_suite.py",
    "measurement/m79_collect_field.py",
    "measurement/S2-FR6-FIELD-GUIDE.md",
    "measurement/S2-FR6-COMPILED-CLIENT-RECEIPT.json",
)
MANIFEST="S2-FR6-FULL-PAYLOAD.json"
SCHEMA="ldb.s2.fr6.m79.direct-field.v1"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(test,message):
    if not test:
        raise ValueError(message)

def collect(staging,bridge_receipt,source_commit):
    require(re.fullmatch(r"[0-9a-f]{40}",source_commit) is not None,
            "S2 FR6 requires exact source commit")
    files={}
    for p in sorted(staging.rglob("*")):
        if p.is_symlink():
            raise ValueError("S2 FR6 refuses symlink in install candidate")
        if p.is_file():
            name=p.relative_to(staging).as_posix()
            require(name!=MANIFEST,"S2 FR6 old manifest not allowed")
            require(name not in files,"S2 FR6 path collision")
            files[name]=p.read_bytes()
    require(all(k in files for k in REQUIRED_BINARY+REQUIRED_FIELD),
            "S2 FR6 incomplete matched game/install/measurement package")
    config=files["bin/.l4d2bridge/bridge.conf"].decode("utf-8")
    matches=re.findall(r"(?mi)^\s*client\.s2Fr6Counters\s*=\s*(\w+)\s*(?:#.*)?$",config)
    require(matches==["False"],
            "S2 FR6 live-game baseline MUST start in bridge.conf OFF")
    bridge=json.loads(bridge_receipt.read_text(encoding="utf-8"))
    meta=json.loads(files["BUILD-INFO.json"].decode("utf-8"))
    require(meta.get("source_sha")==source_commit,
            "S2 FR6 original M79 game package built from another source SHA")
    require(meta.get("gameplay_validated") is False,
            "S2 FR6 cannot label any unplayed game candidate validated")
    require(bridge.get("variant")=="pscs-native-c53-dxvk-shared-host"
            and bridge.get("s2_fr6_ready_source_locked") is True
            and bridge.get("s2_fr6_client_log_post_unlock") is True
            and bridge.get("s2_fr6_client_bridge_conf_key")=="client.s2Fr6Counters"
            and bridge.get("s2_fr6_client_runtime_default_on") is False,
            "S2 FR6 paired real x86 Client config/lock receipt missing")
    require(meta.get("build_id")==bridge.get("build_id"),
            "S2 FR6 original host and game build IDs differ")
    for name in REQUIRED_BINARY[:3]:
        require(sha(files[name])==bridge.get("files",{}).get(name),
                "S2 FR6 x86 Client/x64 Host/x86 Host SHA incompatible: "+name)
    for name,digest in meta.get("files_sha256",{}).items():
        require(name in files and sha(files[name])==digest,
                "S2 FR6 original M79 package source digest drift: "+name)
    require(files["bin/.l4d2bridge/d3d9vk_x64.dll"][:2]==b"MZ",
            "S2 FR6 x64 DXVK binary missing PE header")
    require(files["bin/dxvk_d3d9.dll"][:2]==b"MZ",
            "S2 FR6 x86 Client binary missing PE header")
    # Only enumerate every stage file AFTER all measurement scripts are copied.
    # All bytes (including measurement executable .py files) are hashed.
    result={
      "schema":SCHEMA,
      "status":"REAL_PAIRED_BUILD_NOT_YET_GAME_VALIDATED",
      "source_commit":source_commit,
      "parent_m79_source":BASE_M79_SHA,
      "bridge_build_id":bridge["build_id"],
      "s2_fr6_client_source_sha256":bridge["s2_fr6_client_source_sha256"],
      "s2_client_observer_build_enabled":True,
      "s2_client_observer_runtime_default_on":False,
      "s2_client_observer_runtime_toggle":"client.s2Fr6Counters",
      "observer_output_semantics":"queued, not Host executed nor displayed",
      "log_after_original_writer_unlock":True,
      "fr6_binary_family":"M79 existing old-custom DXVK 3.2.1; NOT official 2.6.1",
      "forbid_mix_with_other_bridge_host_dxvk":True,
      "actual_game_tested":False,
      "actual_game_fps":None,
      "source_elision_claim":False,
      "all_payload_files_sha256":{k:sha(v) for k,v in sorted(files.items())},
    }
    return files,result

def create(staging,receipt,out,source_commit):
    require(not out.exists(),"S2 FR6 refuses to overwrite candidate ZIP")
    files,manifest=collect(staging,receipt,source_commit)
    payload=json.dumps(manifest,indent=2,sort_keys=True).encode("utf-8")+b"\n"
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zipout:
        for name,data in sorted(files.items()):
            zipout.writestr(name,data)
        zipout.writestr(MANIFEST,payload)
    with zipfile.ZipFile(out) as z:
        unpacked={name:z.read(name) for name in z.namelist()}
        verify_content(unpacked)
    (out.parent/(out.name+".sha256")).write_text(
        sha(out.read_bytes())+"  "+out.name+"\n",encoding="utf-8")
    print("S2_FR6_ACTUAL_PAIRED_M79_GAME_READY_ALL_PAYLOAD_SHA256_PASS",
          len(files),sha(out.read_bytes()),manifest["bridge_build_id"])
    return manifest

def verify_content(unpacked):
    require(MANIFEST in unpacked,"S2 FR6 full manifest absent")
    manifest=json.loads(unpacked[MANIFEST].decode("utf-8"))
    require(manifest.get("schema")==SCHEMA,
            "S2 FR6 full manifest wrong schema")
    expected=manifest.get("all_payload_files_sha256")
    require(isinstance(expected,dict) and
            set(expected)==(set(unpacked)-{MANIFEST}),
            "S2 FR6 missing/unattested added/removed payload entry")
    for name,digest in expected.items():
        require(sha(unpacked[name])==digest,
                "S2 FR6 tampered payload, including measurement scripts: "+name)
    require(manifest.get("actual_game_tested") is False and
            manifest.get("s2_client_observer_runtime_default_on") is False,
            "S2 FR6 unsafe/incorrect validation claim")
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stage",required=True,type=Path)
    p.add_argument("--bridge-receipt",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--source-commit",required=True)
    a=p.parse_args()
    create(a.stage,a.bridge_receipt,a.out,a.source_commit)

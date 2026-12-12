#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build/install/attest ONE complete drop-in S4 measurement module.

M79 integration changes no game binary, bridge.conf, runtime ABI or
Host/Client/DXVK behavior. A tested candidate can become ONE self-attested
experiment ZIP, with all 7 previously-untracked M79 measurement assets
included in a newly computed complete content digest inventory.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PREFIX="measurement/s4_field/"
SCHEMA="ldb.s4.field-module.v1"
INTEGRATED="ldb.s4.field-integration.v1"
MARKER="S4-FIELD-INSTALL-ATTESTATION.json"
REQUIRED_BINARIES=(
    "bin/dxvk_d3d9.dll",
    "bin/.l4d2bridge/L4D2Bridge32.exe",
    "bin/.l4d2bridge/L4D2Bridge64.exe",
    "bin/.l4d2bridge/d3d9vk_x64.dll",
    "bin/.l4d2bridge/bridge.conf",
)
# Exact original genuinely paired x86/x64 MSVC + DXVK run #48927239469.
PINNED_M79_SOURCE="ca34f220120cc8c730fb900c020c362e3fbebf08"
PINNED_M79_BUILD="ldb-pscs-c53-host+ed60326e4498096a"
PINNED_M79_RUN="48927239469"
PINNED_M79_DXVK_SHA="d1aed7a43393bd7512347ad57b242bc7567d8e47168596a385dc224755b6afe5"
UPSTREAM_OLD="167f9de161a4f1b71a5e53f6202ac3d241952ae1"
UPSTREAM_OFFICIAL_261="2b1a284f8453baa2bd193709b67e5183074c74ba"
MODULE_FILES={
    "scripts/s4_field_runtime.py":"run.py",
    "scripts/m75_host_attest.py":"m75_host_attest.py",
    "scripts/m75_presentmon_import.py":"m75_presentmon_import.py",
    "scripts/m75_review.py":"m75_review.py",
    "scripts/m75_timeline.py":"m75_timeline.py",
    "scripts/s4_m79_wer_archive_triage.py":"s4_m79_wer_archive_triage.py",
    "docs/IPC-3.0-S4-READY-INTEGRATION.md":"README.md",
}
MAX_CANDIDATE=80_000_000
MAX_ARCHIVE_EXPANDED=180_000_000

class PackageError(ValueError):pass

def demand(test,reason):
    if not test:raise PackageError(reason)

def sha(data):return hashlib.sha256(data).hexdigest()
def jb(obj):return (json.dumps(obj,indent=2,ensure_ascii=False,sort_keys=True)+"\n").encode("utf-8")

def source_commit():
    try:
        out=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,
                                    stderr=subprocess.DEVNULL).decode().strip()
    except (OSError,subprocess.CalledProcessError):out=""
    demand(re.fullmatch("[0-9a-f]{40}",out) is not None,
           "source Git commit unavailable; pass --source-sha from trusted GitHub checkout")
    return out

def contents(z):
    items=z.infolist()
    names=[e.filename for e in items if not e.is_dir()]
    demand(len(items)<500 and len(names)==len(set(names)),
           "duplicate or unbounded ZIP members")
    demand(sum(x.file_size for x in items)<MAX_ARCHIVE_EXPANDED,
           "expanded archive too large")
    demand(all(x and not x.startswith(("/","\\")) and
               "\\" not in x and ".." not in x.split("/")
               for x in names),"unsafe ZIP path")
    return {name:z.read(name) for name in names}

def read_module(module):
    raw=Path(module).read_bytes()
    demand(0<len(raw)<10_000_000,"missing/unbounded ready S4 module ZIP")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:data=contents(z)
    marker=PREFIX+"S4-MODULE.json"
    demand(marker in data,"missing source-locked S4 manifest")
    rec=json.loads(data[marker])
    demand(rec.get("schema")==SCHEMA and rec.get("gameplay_validated") is False
           and rec.get("no_runtime_DLL_or_bridge_conf_changes") is True,
           "unrecognized S4 source/behavior contract")
    listed=rec.get("file_sha256")
    demand(isinstance(listed,dict) and
           set(data)==set(PREFIX+x for x in listed)|{marker},
           "unlisted or missing module runtime file")
    for name,want in listed.items():
        demand("/" not in name and "\\" not in name and name and
               re.fullmatch("[0-9a-f]{64}",want or "") is not None and
               sha(data[PREFIX+name])==want,
               "S4 original source hash mismatch: "+name)
    demand(all(PREFIX+name in data for name in
               ("run.py","m75_review.py","m75_host_attest.py",
                "m75_presentmon_import.py","s4_m79_wer_archive_triage.py")),
           "missing directly callable complete field module")
    return raw,data,rec

def build(output,source_sha=None):
    path=Path(output)
    demand(not path.exists(),"refuse to replace old S4 module")
    commit=source_sha if source_sha else source_commit()
    demand(re.fullmatch("[0-9a-f]{40}",commit or "") is not None,
           "invalid S4 source Git SHA")
    entries={}
    for original,name in MODULE_FILES.items():
        p=ROOT/original
        demand(p.is_file() and p.stat().st_size<3_000_000,
               "missing bounded S4 source: "+original)
        entries[PREFIX+name]=p.read_bytes()
    marker={
        "schema":SCHEMA,"source_repo":"yeyunyyds/L4D2_Dxvk_32to64_Bridge",
        "source_branch":"research/ipc3-s4-evidence-harness",
        "source_sha":commit,
        "file_sha256":{name:sha(value) for name,value in
                       sorted((k.removeprefix(PREFIX),v) for k,v in entries.items())},
        "compatible_known_original_source_sha":PINNED_M79_SOURCE,
        "compatible_known_m79_run":PINNED_M79_RUN,
        "known_tested_upstream":UPSTREAM_OLD,
        "future_official_upstream_unvalidated":UPSTREAM_OFFICIAL_261,
        "needs_user_gameplay_p99_for_performance_claim":True,
        "gameplay_validated":False,
        "no_runtime_DLL_or_bridge_conf_changes":True,
        "no_game_launch":True,
        "Python_requirement":">=3.10, standard library only",
    }
    entries[PREFIX+"S4-MODULE.json"]=jb(marker)
    path.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for name,b in sorted(entries.items()):z.writestr(name,b)
    read_module(path)
    return {"schema":SCHEMA,"zip_sha256":sha(path.read_bytes()),
            "source_sha":commit,"files":len(entries),
            "gameplay_validated":False,"module_ready_for_integration":True}

def inspect_candidate(data,allow_unknown=False):
    demand(all(name in data for name in (*REQUIRED_BINARIES,"BUILD-INFO.json",
                                        "M76-MODES.json")),
           "not an original full matched game candidate")
    info=json.loads(data["BUILD-INFO.json"])
    listed=info.get("files_sha256")
    demand(isinstance(listed,dict) and
           all(k in data and sha(data[k])==v for k,v in listed.items()),
           "candidate's listed original source SHA mismatches bytes")
    demand(info.get("dxvk_sha256")==sha(
           data["bin/.l4d2bridge/d3d9vk_x64.dll"]),
           "actual custom DXVK DLL differs from original candidate")
    demand(info.get("gameplay_validated") is False and
           info.get("fps_gain_claim") is False,
           "reject unverified baseline with claims of successful real game")
    real=info.get("source_sha")==PINNED_M79_SOURCE and (
         info.get("build_id")==PINNED_M79_BUILD and
         info.get("ci_run")==PINNED_M79_RUN and
         info.get("dxvk_sha256")==PINNED_M79_DXVK_SHA)
    demand(real or allow_unknown,
           "source is NOT the CI-tested M79 research candidate; "
           "cannot silently adopt new DXVK 2.6.1 or unknown Host")
    return info,real

def install(candidate,module,out,allow_unknown=False):
    target=Path(out)
    demand(not target.exists(),"refuse overwrite existing unified experiment")
    candidate_file=Path(candidate)
    demand(candidate_file.is_file() and
           0<candidate_file.stat().st_size<MAX_CANDIDATE,
           "missing/oversized original full game candidate ZIP")
    original_zip=candidate_file.read_bytes()
    with zipfile.ZipFile(io.BytesIO(original_zip)) as z:original=contents(z)
    info,real=inspect_candidate(original,allow_unknown)
    module_bytes,module_entries,module_meta=read_module(module)
    demand(not set(original)&set(module_entries),
           "S4 module conflicts with original shipped game files")
    demand(MARKER not in original and all(PREFIX+"S4-MODULE.json"!=k for k in original),
           "existing S4 integration present; never overwrite")
    combined=dict(original)
    combined.update(module_entries)
    attestation={
       "schema":INTEGRATED,
       "attestation_is_content_sha_not_digital_signature":True,
       "original_candidate_zip_sha256":sha(original_zip),
       "original_build_info_sha256":sha(original["BUILD-INFO.json"]),
       "original_candidate_source_sha":info.get("source_sha"),
       "original_candidate_build_id":info.get("build_id"),
       "original_candidate_dxvk_sha256":sha(original[
           "bin/.l4d2bridge/d3d9vk_x64.dll"]),
       "s4_original_module_zip_sha256":sha(module_bytes),
       "s4_source_sha":module_meta["source_sha"],
       "pinned_real_m79_ci_match":real,
       "future_custom_261_build_gameplay_validated":False,
       "original_game_runtime_DLL_bytes_unchanged":True,
       "bridge_conf_bytes_unchanged":True,
       "complete_payload_sha256":{k:sha(v) for k,v in sorted(combined.items())},
       "original_M79_BUILD_INFO_has_legacy_incomplete_measurement_file_list":
           True,
       "gameplay_p99_and_AppHang_recovery":None,
    }
    combined[MARKER]=jb(attestation)
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,blob in sorted(combined.items()):
            z.writestr(name,blob)
    x=verify_install(target)
    demand(x["source_locked_known_M79_candidate"]==real,
           "new integrated source identification changed")
    return {"ready_zip":str(target),"unified_zip_sha256":sha(target.read_bytes()),
            **x}

def verify_install(artifact):
    path=Path(artifact)
    demand(path.is_file(),"missing final combined game experiment ZIP")
    with zipfile.ZipFile(path) as z:data=contents(z)
    demand(MARKER in data,"not a complete S4-installed experiment")
    info=json.loads(data[MARKER])
    demand(info.get("schema")==INTEGRATED,"unknown S4 installed schema")
    listed=info.get("complete_payload_sha256")
    demand(isinstance(listed,dict) and
           set(listed)==set(data)-{MARKER},
           "S4 integrated whole-payload inventory missing file(s)")
    for name,want in listed.items():
        demand(re.fullmatch("[0-9a-f]{64}",want or "") and
               sha(data[name])==want,
               "post-integration payload SHA conflict: "+name)
    for binary in REQUIRED_BINARIES:
        demand(binary in data and binary in listed,
               "runtime file removed while installing the verifier")
    module_manifest=PREFIX+"S4-MODULE.json"
    m=json.loads(data[module_manifest])
    demand(m.get("schema")==SCHEMA and
           m.get("source_sha")==info.get("s4_source_sha"),
           "installed S4 script source SHA/source identity mismatch")
    demand(all(sha(data[PREFIX+name])==value for name,value in
               m.get("file_sha256",{}).items()),
           "embedded S4 original source hash conflict")
    demand(info.get("original_candidate_dxvk_sha256")==sha(
           data["bin/.l4d2bridge/d3d9vk_x64.dll"]) and
           info.get("original_build_info_sha256")==sha(data["BUILD-INFO.json"]),
           "original runtime or M79 BUILD-INFO changed in S4 ZIP")
    info0,_=inspect_candidate(data,allow_unknown=True)
    same=info0.get("source_sha")==PINNED_M79_SOURCE and (
         info0.get("build_id")==PINNED_M79_BUILD and
         info0.get("ci_run")==PINNED_M79_RUN and
         info0.get("dxvk_sha256")==PINNED_M79_DXVK_SHA)
    demand(info.get("pinned_real_m79_ci_match") is same,
           "installed version safety gate contradicts true source")
    return {"schema":INTEGRATED,"source_locked_known_M79_candidate":same,
            "full_integrated_payload_sha256_verified":True,
            "integrated_payload_files":len(listed),
            "original_client_host_dxvk_and_bridge_conf_preserved":True,
            "improved_P99_proven":False,
            "real_game_AppHang_fixed":False,
            "future_261_compatibility": "unverified_not_installed"
                if same else "unknown_custom_source_not_research_admissible",
            "gameplay_test_required_for_performance":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="cmd",required=True)
    build_p=subs.add_parser("build")
    build_p.add_argument("--out",type=Path,required=True)
    build_p.add_argument("--source-sha")
    install_p=subs.add_parser("install")
    install_p.add_argument("--candidate",type=Path,required=True)
    install_p.add_argument("--module",type=Path,required=True)
    install_p.add_argument("--out",type=Path,required=True)
    install_p.add_argument("--allow-unknown-source",action="store_true")
    verify_p=subs.add_parser("verify-integrated")
    verify_p.add_argument("--zip",type=Path,required=True)
    args=p.parse_args()
    try:
        if args.cmd=="build":x=build(args.out,args.source_sha)
        elif args.cmd=="install":
            x=install(args.candidate,args.module,args.out,args.allow_unknown_source)
        else:x=verify_install(args.zip)
    except (OSError,ValueError,zipfile.BadZipFile,subprocess.CalledProcessError) as exc:
        p.exit(2,"S4 field module FAIL CLOSED: "+str(exc)+"\n")
    print(json.dumps(x,indent=2))

if __name__=="__main__":main()

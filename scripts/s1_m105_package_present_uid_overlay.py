#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 default-OFF Present UID overlay on M #124's ONE matched diagnostic ZIP.

Never alter the M compiler/packer, original game binaries, config, or M package
producer. Consume one already validated M #124 archive, require the additional
S1 authentic source receipt + actual compiled Client32/Host64 marker bytes,
and emit exactly ONE new final package. Not gameplay/display evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile
import package_m105_p0_unified_diagnostic as m

SCHEMA="ldb.s1.m105.p0.original-present-uid-matched-game-overlay.v1"
SOURCE_SCHEMA="ldb.s1.m105.p0.original-client-host-present-uid-v1"
MAX_ARCHIVE=128*1024*1024
MAX_SOURCE=16*1024*1024
MARKER_CLIENT=b"S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count="
MARKER_HOST=b" original_uid="
NEW_ANALYZER="M105-DIAGNOSTICS/s1_m105_p0_original_present_uid_join.py"
NEW_RECEIPT="M105-DIAGNOSTICS/source-s1-present-uid-evidence.json"

def refuse(cond,reason):
    if not cond:
        raise ValueError("S1 M105 MATCHED PRESENT UID BUNDLE REFUSED: "+reason)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def truthy_hash(value):
    return isinstance(value,str) and len(value)==64 and all(c in "0123456789abcdef" for c in value)

def read_zip(path):
    refuse(path.is_file() and path.stat().st_size<=MAX_ARCHIVE,
           "input original M archive missing or oversize")
    result={}
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        refuse(len(infos)<=160,"too many M members")
        refuse(sum(i.file_size for i in infos)<=MAX_ARCHIVE,
               "oversize uncompressed M package")
        for i in infos:
            p=PurePosixPath(i.filename)
            refuse(not i.is_dir() and not p.is_absolute()
                   and ".." not in p.parts and "\\" not in i.filename
                   and i.filename not in result, "unsafe/duplicate M member")
            result[i.filename]=z.read(i)
    return result

def read_source(path):
    refuse(path.is_file() and path.stat().st_size<MAX_SOURCE,
           "missing or oversize S1 source witness")
    return json.loads(path.read_text(encoding="utf-8"))

def produce(base_zip,final_zip,s1_proof,analysis_root):
    refuse(base_zip.resolve()!=final_zip.resolve() and not final_zip.exists(),
           "cannot overwrite in-place or replace prior final M105 archive")
    files=read_zip(base_zip)
    refuse("M105-DIAGNOSTIC-INFO.json" in files and NEW_ANALYZER not in files
           and NEW_RECEIPT not in files,"M archive missing or already re-staged")
    meta=json.loads(files["M105-DIAGNOSTIC-INFO.json"])
    refuse(meta.get("schema")==m.SCHEMA
           and meta.get("matched_real_x86_client_and_x64_host") is True
           and meta.get("default_game_original_session_enabled") is False
           and meta.get("positive_game_reset_enabled") is False
           and meta.get("compositor_physical_frame_change_proven") is False
           and meta.get("gameplay_compatible_proven") is False,
           "original M #124 single-package/disabled-session evidence untrusted")
    host=json.loads(files["M105-DIAGNOSTICS/source-host-map-evidence.json"])
    client=json.loads(files["M105-DIAGNOSTICS/source-client-link-evidence.json"])
    witness=read_source(s1_proof)
    required={
        "schema":SOURCE_SCHEMA,
        "true_original_client_message_uid":True,
        "true_original_host_fifo_uid":True,
        "source_command_scope_closed_not_host_delivery":True,
        "host_original_production_swapchain_present":True,
        "same_path_count_uid_host_enter_and_return":True,
        "extra_ipc_commands":0,
        "extra_present_calls":0,
        "extra_com_operations":0,
        "runtime_default_off":True,
        "real_game_process_executed":False,
        "moving_display_pixels_proven":False,
        "game_reset_positive_enabled":False,
    }
    for key,value in required.items():
        refuse(witness.get(key)==value,"S1 source proof drift "+key)
    refuse(host.get("schema")=="ldb.m105.p0.actual-original-host-swap-link-provenance.v1"
           and client.get("schema")=="ldb.m105.p0.original-client-implicit-link-uid-joined-v1",
           "original M real Host map/Client Link receipts absent")
    for field in ("host_before_sha256","host_after_sha256",
                  "client_before_sha256","client_after_sha256"):
        refuse(truthy_hash(witness.get(field)),"invalid original source hash "+field)
    refuse(witness["host_before_sha256"]==host.get("host_source_sha_after")
           and client.get("real_host_gpD3DSwapChains_provenance_source_sha")
               ==host.get("host_source_sha_after"),
           "S1 real Host source is not EXACT SAME prepared M production map")
    refuse(meta.get("source_host_staged_sha256")==host.get("host_source_sha_after")
           and meta.get("source_client_staged_sha256")==client.get("original_client_sha_after"),
           "original M archive source pair changed")
    client_bin="bin/dxvk_d3d9.dll"
    host_bin="bin/.l4d2bridge/L4D2Bridge64.exe"
    refuse(client_bin in files and host_bin in files, "original M game binaries absent")
    refuse(m.base.machine(files[client_bin])==0x014c and
           m.base.machine(files[host_bin])==0x8664,
           "actual Client32/Host64 machine identities wrong")
    refuse(meta.get("binary_sha256",{}).get("Client32")==digest(files[client_bin]) and
           meta.get("binary_sha256",{}).get("Host64")==digest(files[host_bin]),
           "binary hashes do not match original M #124 receipt")
    refuse(MARKER_CLIENT in files[client_bin],"authentic x86 Client Present UID source literal NOT compiled")
    refuse(MARKER_HOST in files[host_bin],"authentic x64 Host FIFO Present UID literal NOT compiled")
    refuse(b"client.m105OriginalGameSession = False"
           in files["bin/.l4d2bridge/bridge.conf"],
           "default game opt-in not OFF")
    refuse(b"client.m105OriginalGameSession = True"
           in files["M105-EXPLICIT-OPTIN.bridge.conf"],
           "separate, uninstalled opt-in absent")
    for name,expected in meta.get("auditors_sha256",{}).items():
        refuse(name in files and digest(files[name])==expected,
               "existing M diagnostic auditor modified "+name)
    analyzer=(analysis_root/"s1_m105_p0_original_present_uid_join.py").read_bytes()
    refuse(analyzer.startswith(b"#!/usr/bin/env python3") and
           b"m105_p0_actual_host_swap_link_join" in analyzer and
           b"m105_p0_client_host_swapchain_link_uid_join" in analyzer and
           len(analyzer)<128*1024,
           "S1 cross-process UID analyzer missing/unsafe")
    files[NEW_ANALYZER]=analyzer
    files[NEW_RECEIPT]=(json.dumps(witness,sort_keys=True,indent=2)+"\n").encode()
    files["M105-DIAGNOSTICS/S1-PRESENT-UID-READ-ME.txt"]=(
        "S1 M105 original SwapChain Present UID, explicit opt-in diagnostic ONLY.\n"
        "CLI: py -3 M105-DIAGNOSTICS/s1_m105_p0_original_present_uid_join.py CLIENT_LOG HOST_LOG\n"
        "This classifier requires the SAME original clean game launch.\n"
        "The caller-provided same-run pairing is NOT independently proved.\n"
        "Original source Client UID is matched against genuine original\n"
        "Host FIFO UID, production swapchain map, current verified S3 Owner,\n"
        "and Host backend Present S_OK. Source-only command scope is NOT\n"
        "proof Host received the command. UID match and API S_OK are NOT\n"
        "proof that the compositor changed displayed menu pixels.\n"
        "Positive gameplay Reset is still OFF. DO NOT FPS benchmark or\n"
        "claim the historical frozen-screen bug fixed from these logs.\n"
    ).encode()
    meta["s1_original_swapchain_present_uid_client32_host64_compiled"]=True
    meta["s1_present_uid_source_receipt_sha256"]=digest(files[NEW_RECEIPT])
    meta["s1_present_uid_original_host_after_source_sha256"]=witness["host_after_sha256"]
    meta["s1_present_uid_original_client_after_source_sha256"]=witness["client_after_sha256"]
    meta["s1_present_uid_caller_same_game_session_trust_required"]=True
    meta["s1_present_uid_compositor_frame_change_proven"]=False
    meta["s1_present_uid_gameplay_validated"]=False
    meta["auditors_sha256"][NEW_ANALYZER]=digest(analyzer)
    meta["auditors_sha256"][NEW_RECEIPT]=digest(files[NEW_RECEIPT])
    meta["auditors_sha256"]["M105-DIAGNOSTICS/S1-PRESENT-UID-READ-ME.txt"]=digest(
        files["M105-DIAGNOSTICS/S1-PRESENT-UID-READ-ME.txt"])
    files["M105-DIAGNOSTIC-INFO.json"]=(json.dumps(
        meta,indent=2,sort_keys=True)+"\n").encode()
    refuse(not final_zip.exists(),"cannot replace existing S1 final package")
    with zipfile.ZipFile(final_zip,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(files.items()):
            z.writestr(name,data)
    return {
       "schema":SCHEMA,
       "archive_sha256":digest(final_zip.read_bytes()),
       "source_host_same_m_proven":True,
       "actual_client32_and_host64_uid_marker_compiled":True,
       "original_m_archive_remains_unchanged":True,
       "game_window_pixels_proven":False,
       "positive_game_reset_enabled":False,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("input","out","present-proof","analysis-root"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print("S1_M105_ORIGINAL_PRESENT_UID_ONE_MATCHED_GAME_ARCHIVE_PASS "+
          json.dumps(produce(a.input,a.out,a.present_proof,a.analysis_root),
                     sort_keys=True))

if __name__=="__main__":
    main()

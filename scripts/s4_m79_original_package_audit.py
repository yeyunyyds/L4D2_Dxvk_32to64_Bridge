#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 genuine M79 joint original evidence/package audit; diagnostic-only.

Actual source: GitHub Actions run 48927239469, BOTH independent original
artifacts. This tool verifies raw execution before evaluating the package.
It must not call an M79 game ZIP "fully source-attested" merely because its
old M77 BUILD-INFO verifies a SUBSET of the embedded measurement files.
"""
import argparse
import hashlib
import io
import json
import re
import struct
import zipfile
from pathlib import Path

RUN_ID="48927239469"
EXPECTED_RUN_SOURCE_SHA="ca34f220120cc8c730fb900c020c362e3fbebf08"
DXVK_OLD_UPSTREAM="167f9de161a4f1b71a5e53f6202ac3d241952ae1"
DXVK_NEW_UPSTREAM="2b1a284f8453baa2bd193709b67e5183074c74ba"
MODES=("ordinary-host","upload-v5","merged-v5","inplace-v5",
       "direct-draw-upload-v5","texture-scalar-upload-v5",
       "texture-v4-upload-v5")
V3=("M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED",
    "M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED")
V4=("M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
    "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
M75=re.compile(r"\bM75_ROUTE_SESSION[ \t]+({[^\r\n]+})")
DRAW_SCALAR=re.compile(r"\bM73_SCALAR_ROUTE_(PRE|POST)_RESET_"
                        r"(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b")
DRAW_DIRECT=re.compile(r"\bM73_DIRECT_ROUTE_(PRE|POST)_RESET_RESOURCE_DRAW_ACCEPTED\b")
FRAME=re.compile(r"C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=(\d+) "
                 r"indexed=(\d+) uploads=(\d+) colored=(\d+) hash=([a-f0-9]{16})")
PROCESS=re.compile(r"event=process-start[^\r\n]*role=(client|host-x64) "
                   r"pid=(\d+) bits=(32|64) build=([^\s]+)")
BINARIES={"bin/dxvk_d3d9.dll":0x14c,
          "bin/.l4d2bridge/L4D2Bridge32.exe":0x14c,
          "bin/.l4d2bridge/L4D2Bridge64.exe":0x8664,
          "bin/.l4d2bridge/d3d9vk_x64.dll":0x8664}
REQUIRED_SIDE=("BUILD-INFO.json","M76-MODES.json",
               "M77-ROUTE-ATTESTATION.json","M76-INSTALL-AND-TEST.md")
PACKAGE_ENTRY="m79-oom-guard-unified-RESEARCH.zip"
OUTER_PREFIX="m77-verified-game-candidate/"
MAX_INPUT=100_000_000
MAX_EXPANDED=180_000_000

class InvalidM79(ValueError):
    pass

def need(condition,why):
    if not condition:raise InvalidM79(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def checked_zip(z):
    infos=z.infolist()
    allnames=[x.filename for x in infos if not x.is_dir()]
    need(len(infos)<=400 and len(allnames)==len(set(allnames)),
         "duplicate original archive entry names")
    need(sum(x.file_size for x in infos)<MAX_EXPANDED,"unbounded original archive")
    need(all(not x.startswith(("/","\\")) and
             ".." not in x.split("/") and "\\" not in x
             for x in allnames), "unsafe original archive paths")
    return set(allnames)

def original(z,name):
    need(name in z.namelist(),"original file absent: "+name)
    return z.read(name)

def as_json(z,name):
    try:return json.loads(original(z,name))
    except (UnicodeError,ValueError) as exc:
        raise InvalidM79("original JSON invalid: "+name) from exc

def unique(z,prefix,suffix):
    paths=[x for x in z.namelist() if x.startswith(prefix) and x.endswith(suffix)]
    need(len(paths)==1,"missing/ambiguous real Host artifact "+prefix+suffix)
    return paths[0]

def pe_arch(data):
    need(len(data)>=0x40 and data[:2]==b"MZ","actual PE lacks DOS header")
    n=struct.unpack_from("<I",data,0x3c)[0]
    need(0<n<len(data)-24 and data[n:n+4]==b"PE\0\0","actual PE signature bad")
    return struct.unpack_from("<H",data,n+4)[0]

def review_source(z):
    checked_zip(z)
    real=original(z,"c66-process-evidence/c66-results.json")
    rows=json.loads(real)
    need(isinstance(rows,list) and tuple(x.get("mode") for x in rows)==MODES,
         "actual seven-mode x86/x64 process evidence missing")
    patch=as_json(z,"m79-oom-guard-overlay.json")
    need(patch.get("schema")=="ldb.m79.dxvk.oom-guard.v1" and
         patch.get("dxvk_upstream_pin")==DXVK_OLD_UPSTREAM and
         patch.get("normal_success_storage_behavior_unchanged") is True and
         patch.get("gameplay_validated") is False and
         patch.get("explicit_test_only_injection_export")==
           "LdbDxvkM79ArmNextAllocationNullV1",
         "M79 original pinned OOM research overlay identity invalid")
    need("buffer+image" in patch.get("scope",""),
         "M79 OOM implementation only covers a partial allocation path")
    for name in ("dxvk_buffer.cpp","dxvk_image.cpp"):
        obj=patch.get("files",{}).get(name,{})
        need(all(re.fullmatch("[0-9a-f]{64}",obj.get(key,""))
                 for key in ("before","after")) and
             obj["before"]!=obj["after"],
             "M79 pinned source patch before/after hash receipt missing")
    client_source=as_json(z,"m78-unified-s1-v5-overlay.json")
    need(client_source.get("source_revision")==DXVK_OLD_UPSTREAM and
         client_source.get("runtime_enabled") is False,
         "incorrect S1 shader receiver activation or mixed upstream source")
    builds=set()
    session_ids=set()
    hosts=set()
    nontex=None
    tex=None
    detail=[]
    for mode,row in zip(MODES,rows):
        need(row.get("exit")==0 and row.get("success") is True,
             "real x86→x64 process failed: "+mode)
        prefix="c66-process-evidence/"+mode+"/game/bin/L4D2BridgeLogs/"
        hn=unique(z,prefix,"/bridge-host-x64.log")
        cn=unique(z,prefix,"/bridge-client.log")
        sn=unique(z,prefix,"/session-info.txt")
        uid=hn.split("/")[5]
        need(cn.split("/")[5]==uid and sn.split("/")[5]==uid,
             "real Host/Client log session GUID mismatch")
        hb=original(z,hn)
        host=hb.decode("utf-8","replace")
        session=original(z,sn).decode("utf-8","replace")
        proc=PROCESS.findall(session)
        need(len(proc)==2 and {x[0] for x in proc}=={"client","host-x64"},
             "not an actual x86 Client / x64 Host pair")
        ids={role:(int(pid),int(bits),build) for role,pid,bits,build in proc}
        need(ids["client"][1]==32 and ids["host-x64"][1]==64 and
             ids["client"][0]!=ids["host-x64"][0] and
             ids["client"][2]==ids["host-x64"][2],
             "real Host/Client architecture or source build mismatch")
        builds.add(ids["host-x64"][2])
        hosts.add(ids["host-x64"][0])
        session_ids.add(uid)
        found=M75.findall(host)
        need(len(found)==1,"M79 real Host must emit exactly one M75 session")
        receipt=json.loads(found[0])
        need(receipt==row.get("m75_host_summary") and
             receipt.get("session_id")==uid and
             receipt.get("host_pid")==ids["host-x64"][0] and
             receipt.get("reset_count")==1 and
             receipt.get("reset_epochs")==[0,1] and
             receipt.get("duplicate_uid_count")==0 and
             receipt.get("different_device_draws")==0,
             "M79 bounded Host executed route/Reset/UID invalid")
        role="v4" if mode=="texture-v4-upload-v5" else (
             "v3" if mode=="direct-draw-upload-v5" else "scalar")
        expected=(8,0,0) if role!="scalar" else (0,8,0)
        need((receipt.get("direct"),receipt.get("native_scalar"),
              receipt.get("generic_scalar"))==expected and
             receipt.get("executed_draws")==8,
             "M79 actual executed Host M75 route disagreement")
        s={"PRE":0,"POST":0}
        d={"PRE":0,"POST":0}
        for item in DRAW_SCALAR.findall(host):s[item]+=1
        for item in DRAW_DIRECT.findall(host):d[item]+=1
        raw=row.get("m73_route_audit",{})
        for phase,idx in (("PRE",0),("POST",1)):
            n=4 if role!="scalar" else 0
            need((d[phase],s[phase])==(n,4-n) and
                 (raw.get("pre_reset" if idx==0 else "post_reset",{}).get(
                   "direct_v3_resource_draws"),
                  raw.get("pre_reset" if idx==0 else "post_reset",{}).get(
                   "scalar_draw_handlers"))==(n,4-n),
                 "M73 per-ACK executed route handler marker count changed")
            need(host.count(V3[idx])==(4 if role=="v3" else 0) and
                 host.count(V4[idx])==(4 if role=="v4" else 0),
                 "M79 v3/v4 receiver markers conflated or missing")
        readbacks=FRAME.findall(row.get("client_log",""))
        need(len(readbacks)==8 and
             "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS" in
               row.get("client_log","") and
             "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS" in
               row.get("client_log",""),
             "x86 full-frame Reset fixture missing")
        hashes=[]
        for i,(cycle,indexed,unlocks,colored,h) in enumerate(readbacks):
            need((int(cycle),int(indexed),int(unlocks),int(colored))==
                 (i,i%2,19,4753) and
                 row.get("frames",{}).get(str(i),{}).get("hash")==h,
                 "source x86 full-frame readback checksum/count mismatch")
            hashes.append(h)
        need(len(set(hashes))==8,"stale genuine Reset readback frames")
        if mode.startswith("texture-"):
            if tex is None:tex=hashes
            else:need(hashes==tex,"M79 v4 texture pixels differ from scalar")
        elif nontex is None:nontex=hashes
        else:need(hashes==nontex,"M79 v3 Draw pixels differ from scalar")
        detail.append({"mode":mode,"route":role,"direct":receipt["direct"],
                       "scalar":receipt["native_scalar"],
                       "session_id":uid,"host_pid":receipt["host_pid"],
                       "actual_build_id":ids["host-x64"][2],
                       "host_log_sha256":sha(hb),
                       "client_log_sha256":sha(original(z,cn)),
                       "session_info_sha256":sha(original(z,sn)),
                       "reset_epochs":[0,1],"pixels":hashes})
    need(len(builds)==1 and len(session_ids)==7 and len(hosts)==7,
         "mixed Bridge build ID / reused Host process/session across modes")
    need(nontex and tex and all(a!=b for a,b in zip(nontex,tex)),
         "texture mode never changed full-frame pixels")
    return real,patch,next(iter(builds)),detail

def review_package(z,real,patch,build,details):
    checked_zip(z)
    nested_bytes=original(z,PACKAGE_ENTRY)
    with zipfile.ZipFile(io.BytesIO(nested_bytes)) as inner:
        members=checked_zip(inner)
        for name in REQUIRED_SIDE:
            need(original(z,OUTER_PREFIX+name)==original(inner,name),
                 "M79 external source receipt differs from internal game candidate")
        for outer in z.namelist():
            if outer.startswith(OUTER_PREFIX) and not outer.endswith("/"):
                inner_path=outer[len(OUTER_PREFIX):]
                need(inner_path in members and
                     original(z,outer)==original(inner,inner_path),
                     "M79 package duplicated outer measurement script differs from inner ZIP")
        info=as_json(inner,"BUILD-INFO.json")
        env=as_json(inner,"M76-MODES.json")
        routes=as_json(inner,"M77-ROUTE-ATTESTATION.json")
        need(info.get("source_sha")==EXPECTED_RUN_SOURCE_SHA and
             info.get("ci_run")==RUN_ID and
             info.get("build_id")==build and
             info.get("seven_mode_evidence_sha256")==sha(real),
             "actual source run/build/C66 evidence not matched to the candidate")
        need(info.get("gameplay_validated") is False and
             info.get("fps_gain_claim") is False and
             info.get("m75_bounded_host_route_attested_in_real_paired_fixture") is True and
             info.get("m75_gameplay_route_attestation_still_required") is True,
             "candidate falsely promotes synthetic correctness to gameplay performance")
        need(routes.get("mode_count")==7 and
             routes.get("unverified_gameplay_frametimes") is True and
             routes.get("only_one_route_per_executed_draw") is True and
             set(routes.get("raw_receipts",{}))==set(MODES),
             "M79 package Host execution route evidence missing")
        for row in details:
            data=routes["raw_receipts"][row["mode"]]
            need((data.get("direct"),data.get("native_scalar"),
                  data.get("session_id"),data.get("host_pid"))==
                 (row["direct"],row["scalar"],row["session_id"],
                  row["host_pid"]),
                 "package M75 route profile mismatched actual original Host session")
        originals=info.get("files_sha256")
        need(isinstance(originals,dict) and originals,"no game payload file hash list")
        for name,digest in originals.items():
            need(name in members and
                 re.fullmatch("[0-9a-f]{64}",digest or "") and
                 sha(original(inner,name))==digest,
                 "M79 actual ZIP file hash mismatch: "+name)
        for path,arch in BINARIES.items():
            data=original(inner,path)
            need(pe_arch(data)==arch,"M79 client/Host/backend PE bitness mismatch")
            if path!="bin/.l4d2bridge/d3d9vk_x64.dll":
                need(build.encode() in data,"M79 mismatched Bridge binary build ID")
        dxvk=original(inner,"bin/.l4d2bridge/d3d9vk_x64.dll")
        need(sha(dxvk)==info.get("dxvk_sha256") and
             all(name in dxvk for name in
                 (b"LdbDxvkQueryResourceDrawBatchV3",
                  b"LdbDxvkQueryTextureDrawBatchV4",
                  b"LdbDxvkQueryBufferUploadsV5",
                  patch["explicit_test_only_injection_export"].encode())),
             "M79 actual custom DXVK OOM test/export/v3v4v5 source identity missing")
        need(env.get("same_binaries_and_config_all_modes") is True and
             set(env.get("profiles",{}))==
             {"compat","scalar-v5","direct-v3-v5","texture-v4-v5"} and
             env.get("common_environment",{}).get("LDB_M73_ROUTE_PROOF")=="0",
             "M79 candidate A/B profile binary or expensive Draw-proof mismatch")
        declared=set(originals)
        metadata=set(REQUIRED_SIDE)
        untracked=sorted(members-declared-metadata)
        # Actual observed packaging gap: M79 adds measurement scripts *after*
        # M77 BUILD-INFO files_sha256 was computed, retaining older milestone.
        # Never mark full package attestation PASS until every executable
        # script and data asset is source-addressed by a manifest.
        executable_untracked=[x for x in untracked
                              if x.endswith((".py",".exe",".dll"))]
        observed_untracked_sha256={
            name:sha(original(inner,name)) for name in untracked
        }
        return {
            "source_sha":info["source_sha"],"ci_run":RUN_ID,
            "original_evidence_sha256":sha(real),
            "nested_game_zip_sha256":sha(nested_bytes),
            "dxvk_sha256":sha(dxvk),"matched_bridge_build_id":build,
            "build_info_milestone":info.get("milestone"),
            "verified_manifest_files_count":len(declared),
            "untracked_payload_files":untracked,
            "observed_untracked_file_sha256_not_in_build_info":
                observed_untracked_sha256,
            "untracked_executable_or_measurement_scripts":executable_untracked,
            "nested_all_payload_file_count":len(members),
            "verified_pe_architecture":True,
            "same_source_real_route_verified":True,
            "has_m79_oom_injection_export":True,
            "old_custom_dxvk_upstream":DXVK_OLD_UPSTREAM,
            "official_next_research_dxvk_upstream":DXVK_NEW_UPSTREAM,
            "full_package_payload_hash_inventory_complete":len(untracked)==0,
            "measurement_code_fully_digest_pinned":len(executable_untracked)==0,
            "gameplay_validated":False,
            "game_performance_improvement":None,
        }

def audit(actual_ci,actual_candidate):
    paths=[Path(actual_ci),Path(actual_candidate)]
    need(all(x.is_file() and 0<x.stat().st_size<MAX_INPUT for x in paths),
         "both actual M79 Actions artifact ZIPs required")
    with zipfile.ZipFile(paths[0]) as z:
        evidence,patch,build,details=review_source(z)
    with zipfile.ZipFile(paths[1]) as z:
        package=review_package(z,evidence,patch,build,details)
    return {
        "schema":"ldb.ipc3.s4-m79-original-binary-and-evidence-audit.v1",
        "original_CI_evidence_artifact_sha256":sha(paths[0].read_bytes()),
        "original_M79_package_artifact_sha256":sha(paths[1].read_bytes()),
        "genuine_x86_to_x64_to_dxvk_seven_modes_pass":True,
        "verified_actual_dxvk_v3_v4_separate_receivers":True,
        "verified_host_route_and_eight_full_frame_reset":True,
        "verified_original_game_candidate_binary_hash_subset":True,
        "full_package_source_integrity_attested":
             package["full_package_payload_hash_inventory_complete"],
        "full_game_performance_claim_admissible":False,
        "game_presented_p99_ms":None,
        "field_client_apphang_recovery_proven":False,
        "field_client_hung_thread_stack_captured":False,
        "historical_oom_fix_only_supported_on_original_pinned_3_2_1_source":True,
        "package":package,"actual_modes":details,
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence",type=Path,required=True)
    parser.add_argument("--package",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    x=audit(args.evidence,args.package)
    need(not args.output.exists(),"refuse overwrite original S4 audit")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(x,indent=2)+"\n",encoding="utf-8")
    print("S4_M79_ORIGINAL_SEVEN_MODE_BINARIES_VERIFIED",
          "m79_source_sha="+x["package"]["source_sha"],
          "untracked_scripts="+str(len(
              x["package"]["untracked_executable_or_measurement_scripts"])),
          "full_payload_attestation="+str(x["full_package_source_integrity_attested"]),
          "game_performance=unmeasured")

if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 independent M77 seven-mode genuine process + exact same-binary candidate gate.

Does not run game, optimize renderer, or derive game FPS from synthetic tests.
Audits TWO independent real GitHub Actions archives (original Host fixture
evidence, and an actual packaged game candidate), then ties every claimed
receiver and binary SHA to the same pinned source/CI identity.
"""
import argparse
import hashlib
import io
import json
import re
import struct
import zipfile
from pathlib import Path

MODES=("ordinary-host","upload-v5","merged-v5","inplace-v5",
       "direct-draw-upload-v5","texture-scalar-upload-v5",
       "texture-v4-upload-v5")
EXPECTED_SOURCE="5350dbb9b7fff8bc40c12d20d2910e88c64a3323"
EXPECTED_RUN="48909229849"
EVIDENCE="c66-process-evidence/c66-results.json"
PACKAGE_ZIP="m77-verified-game-candidate.zip"
PACKAGE_ROOT="m77-verified-game-candidate/"
M75_LINE=re.compile(r"\bM75_ROUTE_SESSION[ \t]+({[^\r\n]+})")
SCALAR=re.compile(r"\bM73_SCALAR_ROUTE_(PRE|POST)_RESET_"
                  r"(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b")
DIRECT=re.compile(r"\bM73_DIRECT_ROUTE_(PRE|POST)_RESET_RESOURCE_DRAW_ACCEPTED\b")
PIXELS=re.compile(r"C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=(\d+) "
                  r"indexed=(\d+) uploads=(\d+) colored=(\d+) hash=([0-9a-f]{16})")
PROCESS=re.compile(r"\bevent=process-start[^\r\n]*\brole=(client|host-x64)"
                   r"[^\r\n]*\bpid=(\d+)\b[^\r\n]*\bbits=(32|64)"
                   r"[^\r\n]*\bbuild=([^\s]+)")
V3=("M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED",
    "M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED")
V4=("M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
    "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
BINARY_ARCH={"bin/dxvk_d3d9.dll":0x14c,
             "bin/.l4d2bridge/L4D2Bridge32.exe":0x14c,
             "bin/.l4d2bridge/L4D2Bridge64.exe":0x8664,
             "bin/.l4d2bridge/d3d9vk_x64.dll":0x8664}

class Rejection(ValueError):
    pass

def need(condition,reason):
    if not condition:
        raise Rejection(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def zip_guard(z):
    allnames=z.namelist()
    need(len(allnames)<1000 and len(allnames)==len(set(allnames)),
         "duplicate or unbounded ZIP entries")
    need(all(not p.startswith("/") and ".." not in Path(p).parts and
             not p.startswith("\\") and "\\" not in p
             for p in allnames), "unsafe ZIP source path")
    need(sum(i.file_size for i in z.infolist())<75_000_000,
         "unbounded ZIP contents")
    return allnames

def read(z,name):
    need(name in z.namelist(),"missing exact artifact entry: "+name)
    return z.read(name)

def json_file(z,name):
    try:return json.loads(read(z,name))
    except (ValueError,UnicodeError) as exc:
        raise Rejection("invalid original JSON: "+name) from exc

def unique(z,prefix,suffix):
    matches=[n for n in z.namelist()
             if n.startswith(prefix) and n.endswith(suffix)]
    need(len(matches)==1,"ambiguous original Host/Client file "+prefix+suffix)
    return matches[0]

def pe_arch(data):
    need(len(data)>0x40 and data[:2]==b"MZ","missing real PE DOS header")
    offset=struct.unpack_from("<I",data,0x3c)[0]
    need(0<=offset<len(data)-24 and data[offset:offset+4]==b"PE\0\0",
         "missing PE signature")
    return struct.unpack_from("<H",data,offset+4)[0]

def validate_original(z):
    zip_guard(z)
    raw=read(z,EVIDENCE)
    try:rows=json.loads(raw)
    except ValueError as exc:raise Rejection("invalid true C66 original seven-mode report") from exc
    need(isinstance(rows,list) and tuple(x.get("mode") for x in rows)==MODES,
         "original paired seven-mode sequence missing/altered")
    previous_hashes=None
    textured_hashes=None
    source_builds=set()
    sessions=set()
    hosts=set()
    observations=[]
    for mode,row in zip(MODES,rows):
        need(row.get("exit")==0 and row.get("success") is True,
             "one actual Host mode failed: "+mode)
        start="c66-process-evidence/"+mode+"/game/bin/L4D2BridgeLogs/"
        hostfn=unique(z,start,"/bridge-host-x64.log")
        clientfn=unique(z,start,"/bridge-client.log")
        sessionfn=unique(z,start,"/session-info.txt")
        session=hostfn.split("/")[5]
        need(clientfn.split("/")[5]==session and
             sessionfn.split("/")[5]==session,
             "original Client/Host session GUID mismatch")
        host_bytes=read(z,hostfn)
        host=host_bytes.decode("utf-8",errors="replace")
        session_raw=read(z,sessionfn).decode("utf-8",errors="replace")
        matches=M75_LINE.findall(host)
        need(len(matches)==1,"M77 must emit one real x64 Host M75 shutdown receipt")
        try:receipt=json.loads(matches[0])
        except ValueError as exc:raise Rejection("malformed genuine Host receipt") from exc
        need(receipt==row.get("m75_host_summary") and
             receipt.get("schema")=="ldb.m75.host-route.v1" and
             receipt.get("source")=="bounded_session_summary" and
             receipt.get("observer_mode")=="summary",
             "Host M75 raw receipt disagrees with machine report/source")
        need(receipt.get("session_id")==session and
             type(receipt.get("host_pid")) is int and receipt["host_pid"]>0 and
             isinstance(receipt.get("device_id"),str) and
             receipt.get("device_id") not in ("","0"),
             "genuine M75 session/Host/device identity incomplete")
        need(receipt.get("reset_count")==1 and
             receipt.get("reset_epochs")==[0,1] and
             receipt.get("reset_overflow") is False and
             receipt.get("duplicate_uid_count")==0 and
             receipt.get("different_device_draws")==0,
             "Host actual Reset/UID/device lifecycle conflict")
        for field in ("direct","native_scalar","generic_scalar","executed_draws"):
            need(type(receipt.get(field)) is int and receipt[field]>=0,
                 "missing M75 Host executed Draw count")
        need(receipt["executed_draws"]==8 and
             receipt["direct"]+receipt["native_scalar"]+
             receipt["generic_scalar"]==8,
             "actual Host Draw route count wrong")
        processes=PROCESS.findall(session_raw)
        need(len(processes)==2 and {p[0] for p in processes}=={"client","host-x64"},
             "not a real x86 Client / x64 Host pair")
        proc={role:(int(pid),int(bits),build)
              for role,pid,bits,build in processes}
        need(proc["client"][1]==32 and proc["host-x64"][1]==64 and
             proc["client"][0]!=proc["host-x64"][0] and
             proc["host-x64"][0]==receipt["host_pid"] and
             proc["client"][2]==proc["host-x64"][2],
             "actual process architecture, build or PID mismatch")
        need("L4D2 backend:" in host and
             "Non-RTX standard d3d9vk_x64.dll loaded" in host,
             "Host never loaded customized DXVK")
        source_builds.add(proc["host-x64"][2])
        hosts.add(proc["host-x64"][0])
        sessions.add(session)
        route= "v4" if mode=="texture-v4-upload-v5" else (
               "v3" if mode=="direct-draw-upload-v5" else "scalar")
        s={"PRE":0,"POST":0}
        d={"PRE":0,"POST":0}
        for x in SCALAR.findall(host):s[x]+=1
        for x in DIRECT.findall(host):d[x]+=1
        for idx,half in enumerate(("PRE","POST")):
            n=4 if route!="scalar" else 0
            need((d[half],s[half])==(n,4-n),
                 "M73 raw Host replay/redundant Direct Draw: "+mode+" "+half)
            old=row.get("m73_route_audit",{}).get(
                "pre_reset" if idx==0 else "post_reset",{})
            need((old.get("direct_v3_resource_draws"),
                  old.get("scalar_draw_handlers"))==(n,4-n),
                 "published M73 route summary contradicts actual Host")
            need(host.count(V3[idx])==(4 if route=="v3" else 0) and
                 host.count(V4[idx])==(4 if route=="v4" else 0),
                 "original DXVK v3 versus v4 receiver provenance conflated")
        need((receipt["direct"],receipt["native_scalar"],
              receipt["generic_scalar"])==
             ((8,0,0) if route!="scalar" else (0,8,0)),
             "M75 shutdown route does not match actual M73 Draw handlers")
        expected_uid=(53,402) if mode.startswith("texture-") else (43,336)
        need((receipt.get("first_draw_uid"),receipt.get("last_draw_uid"))==expected_uid,
             "M77 texture vs nontexture original Draw UID envelope drift")
        texture=row.get("m74_texture_v4",{})
        need(texture.get("enabled") is (route=="v4") and
             texture.get("pre_reset_batches")==host.count(V4[0]) and
             texture.get("post_reset_batches")==host.count(V4[1]) and
             texture.get("native_route_excludes_host_scalar_draw") is (route=="v4"),
             "M74 original v4 texture evidence inconsistent")
        pixel=PIXELS.findall(row.get("client_log",""))
        need(len(pixel)==8 and
             "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS" in row["client_log"] and
             "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS" in row["client_log"],
             "missing genuine x86 source eight-frame Reset report")
        hashes=[]
        for index,(cycle,indexed,updates,colored,h) in enumerate(pixel):
            need((int(cycle),int(indexed),int(updates),int(colored))==
                 (index,index%2,19,4753) and
                 row.get("frames",{}).get(str(index),{}).get("hash")==h,
                 "original x86 full-frame readback/data changed")
            hashes.append(h)
        need(len(set(hashes))==8,"source pixels stale after Reset")
        if mode.startswith("texture-"):
            if textured_hashes is None:textured_hashes=hashes
            else:need(hashes==textured_hashes,
                      "M74 scalar-v4 textured full frames differ")
        elif previous_hashes is None:previous_hashes=hashes
        else:need(hashes==previous_hashes,
                  "M71/M73 ordinary-v3 full frames differ")
        observations.append({"mode":mode,"route":route,
            "host_session":session,"host_pid":receipt["host_pid"],
            "direct":receipt["direct"],"native_scalar":receipt["native_scalar"],
            "generic_scalar":receipt["generic_scalar"],
            "executed_draws":receipt["executed_draws"],
            "reset_epochs":receipt["reset_epochs"],
            "uid_first":receipt["first_draw_uid"],"uid_last":receipt["last_draw_uid"],
            "build_id":proc["host-x64"][2],
            "host_log_sha256":sha(host_bytes),
            "client_log_sha256":sha(read(z,clientfn)),
            "session_info_sha256":sha(read(z,sessionfn)),
            "full_frame_hashes":hashes})
    need(len(source_builds)==1 and len(sessions)==7 and len(hosts)==7,
         "mixed builds or reused real session during seven-mode CI")
    need(previous_hashes is not None and textured_hashes is not None and
         all(a!=b for a,b in zip(previous_hashes,textured_hashes)),
         "M74 texture never changed nontextured pixels")
    return raw,observations,next(iter(source_builds))

def validate_package(z,raw,observations,build_id):
    zip_guard(z)
    archive_bytes=read(z,PACKAGE_ZIP)
    need(len(archive_bytes)<30_000_000,"nested real M77 game candidate too large")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as game:
        innernames=zip_guard(game)
        need(all(read(z,PACKAGE_ROOT+name)==read(game,name)
                 for name in ("BUILD-INFO.json","M76-MODES.json",
                              "M77-ROUTE-ATTESTATION.json")),
             "M77 outer sidecar differs from actual inner game candidate")
        info=json_file(game,"BUILD-INFO.json")
        profiles=json_file(game,"M76-MODES.json")
        ledger=json_file(game,"M77-ROUTE-ATTESTATION.json")
        need(info.get("milestone")=="M77" and
             info.get("source_sha")==EXPECTED_SOURCE and
             info.get("ci_run")==EXPECTED_RUN and
             info.get("build_id")==build_id and
             info.get("seven_mode_evidence_sha256")==sha(raw) and
             info.get("execution_plan")=="Remote-DXVK 2.0",
             "game candidate not from same true seven-mode Host source/build")
        need(info.get("gameplay_validated") is False and
             info.get("fps_gain_claim") is False and
             info.get("m75_bounded_host_route_attested_in_real_paired_fixture") is True and
             info.get("m75_gameplay_route_attestation_still_required") is True and
             info.get("m75_independent_reviewers_bundled") is True and
             info.get("m74_texture_v4_available_when_explicitly_selected") is True and
             info.get("m74_texture_v4_enabled") is False and
             info.get("timed_runs_m73_per_draw_logging_enabled") is False,
             "M77 candidate overclaims untested gameplay or default ABI")
        need(ledger.get("source")=="M75_REAL_HOST_SINGLE_SESSION_ROUTE_V1" and
             ledger.get("mode_count")==7 and
             ledger.get("only_one_route_per_executed_draw") is True and
             ledger.get("unverified_gameplay_frametimes") is True,
             "wrong M77 attestation provenance/claim")
        actual=ledger.get("raw_receipts")
        need(isinstance(actual,dict) and set(actual)==set(MODES),
             "package is missing an original executed Host route")
        for o in observations:
            receipt=actual[o["mode"]]
            for original,new in (("direct","direct"),("native_scalar","native_scalar"),
                                 ("generic_scalar","generic_scalar"),
                                 ("host_session","session_id"),
                                 ("host_pid","host_pid"),
                                 ("reset_epochs","reset_epochs")):
                need(o[original]==receipt.get(new),
                     "package Host route receipt disagrees with actual log: "+
                     o["mode"]+"/"+new)
        expected_files=info.get("files_sha256")
        need(isinstance(expected_files,dict) and
             set(innernames)==set(expected_files)|{
                 "BUILD-INFO.json","M76-MODES.json",
                 "M77-ROUTE-ATTESTATION.json","M76-INSTALL-AND-TEST.md"},
             "candidate has missing or extra untracked files")
        for name,digest in expected_files.items():
            need(re.fullmatch(r"[a-f0-9]{64}",digest or "") is not None and
                 sha(read(game,name))==digest,
                 "real packaged file hash mismatch: "+name)
        for name,arch in BINARY_ARCH.items():
            b=read(game,name)
            need(pe_arch(b)==arch,"wrong x86/x64 PE architecture: "+name)
            if name!="bin/.l4d2bridge/d3d9vk_x64.dll":
                need(build_id.encode() in b,"PE source build ID mismatch "+name)
        dxvk=read(game,"bin/.l4d2bridge/d3d9vk_x64.dll")
        need(info.get("dxvk_sha256")==sha(dxvk) and
             all(export in dxvk for export in
                 (b"LdbDxvkQueryResourceDrawBatchV3",
                  b"LdbDxvkQueryTextureDrawBatchV4",
                  b"LdbDxvkQueryBufferUploadsV5")),
             "M77 customized x64 DXVK doesn't export actual v3/v4/upload-v5")
        need(profiles.get("same_binaries_and_config_all_modes") is True and
             set(profiles.get("profiles",{}))==
                 {"compat","scalar-v5","direct-v3-v5","texture-v4-v5"},
             "M77 A/B modes replace DLL/config or omit isolated v4 control")
        common=profiles.get("common_environment",{})
        for k in ("LDB_M73_ROUTE_PROOF","LDB_M71_HOST_PROOF",
                  "LDB_C54_HOST_PROOF","LDB_C55_HOST_RESET_PROOF",
                  "LDB_C63_HOST_PROOF","LDB_C66_HOST_PROOF",
                  "LDB_M74_TEXTURE_V4"):
            need(common.get(k)=="0","expensive proof enabled in game capture "+k)
        need(common.get("LDB_M75_SUMMARY")=="1",
             "actual Host route summary not ON in measured game mode")
        def env(name,key):
            return profiles["profiles"][name]["environment"].get(key,common.get(key))
        for name,resource,upload,texture in (
              ("compat","0","0","0"),
              ("scalar-v5","0","1","0"),
              ("direct-v3-v5","1","1","0"),
              ("texture-v4-v5","1","1","1")):
            need((env(name,"LDB_C51_DXVK_RESOURCES"),
                  env(name,"LDB_C63_BUFFER_UPLOAD_V5"),
                  env(name,"LDB_M74_TEXTURE_V4"))==(resource,upload,texture),
                 "A/B feature isolation invalid: "+name)
        conf=read(game,"bin/.l4d2bridge/bridge.conf").decode("utf-8")
        for key,value in (("client.targetProcess","left4dead2.exe"),
                          ("forceX64Server","true"),("client.testX86Server","false"),
                          ("client.apiWaitDiagnostics","false"),
                          ("server.apiWaitDiagnostics","false"),
                          ("logApiCalls","false"),("logServerCommands","false"),
                          ("logAllCalls","false"),("logAllCommands","false")):
            vals=re.findall(r"(?mi)^\s*"+re.escape(key)+r"\s*=\s*([^\s#]+)",conf)
            need(len(vals)==1 and vals[0].lower()==value,
                 "M77 candidate bridge.conf is intrusive or wrong target: "+key)
        checkers=("measurement/m75_host_attest.py",
                  "measurement/m75_review.py",
                  "measurement/m75_timeline.py")
        need(all(x in innernames for x in checkers),
             "missing independent S4 field review utility")
    return {"nested_zip_sha256":sha(archive_bytes),
            "match_source_sha":EXPECTED_SOURCE,"original_ci":EXPECTED_RUN,
            "build_id":build_id,"dxvk_sha256":info["dxvk_sha256"],
            "attested_mode_names":list(MODES),
            "hash_verified_files":len(expected_files),
            "PE_architecture_verified":True,
            "same_binary_A_B_profiles_verified":True,
            "diagnostic_per_draw_logging_disabled_in_package":True,
            "performance_source_verification_still_required":True}

def audit(original_zip,package_zip):
    original_zip=Path(original_zip)
    package_zip=Path(package_zip)
    need(all(x.is_file() and 0<x.stat().st_size<100_000_000
             for x in (original_zip,package_zip)),
         "two exact original M77 GitHub artifacts are mandatory")
    with zipfile.ZipFile(original_zip) as orig:
        raw,observations,build_id=validate_original(orig)
    with zipfile.ZipFile(package_zip) as packaged:
        candidate=validate_package(packaged,raw,observations,build_id)
    return {"schema":"ldb.ipc3.s4-m77-joint-source-package-audit.v1",
            "independent_raw_source_artifact_sha256":sha(original_zip.read_bytes()),
            "independent_original_package_artifact_sha256":sha(package_zip.read_bytes()),
            "same_actual_source_and_candidate":True,
            "genuine_x86_x64_host_custom_dxvk_modes":7,
            "eight_actual_draws_per_mode":True,
            "all_original_frame_hashes_valid_and_paired":True,
            "Host_M75_shutdown_counts_match_raw_M73_routes":True,
            "M74_v4_and_M71_v3_receiver_separate":True,
            "all_original_host_UIDs_reconciled":True,
            "actual_game_fps_gain_percent":None,
            "physically_presented_p99_ms":None,
            "observer_instrumentation_overhead_ms":None,
            "admissible_game_performance_conclusion":False,
            "performance_blockers":[
              "M77 original source CI is 8-Draw synthetic correctness, not L4D2",
              "Host M73 per-Draw text proof was ON in actual correctness CI",
              "M75 summary off retains minimal on-Draw atomic counters",
              "No real-game physically presented frame captures or route A/B",
              "No observer ON/OFF uninstrumented baseline"],
            "candidate":candidate,"modes":observations}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-artifact",type=Path,required=True)
    p.add_argument("--package-artifact",type=Path,required=True)
    p.add_argument("--out-json",type=Path,required=True)
    args=p.parse_args()
    r=audit(args.source_artifact,args.package_artifact)
    args.out_json.parent.mkdir(parents=True,exist_ok=True)
    args.out_json.write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8")
    print("S4_M77_REAL_SEVEN_MODE_HOST_AND_SAME_BINARY_PACKAGE_ATTESTED",
          "source="+r["candidate"]["match_source_sha"],
          "performance=not_admissible",flush=True)

if __name__=="__main__":
    main()

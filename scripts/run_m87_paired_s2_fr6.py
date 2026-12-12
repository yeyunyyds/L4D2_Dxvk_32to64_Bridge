#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M84 genuine freshly rebuilt M Host + M81 x86 Client + DXVK261 S3 collector.

Three real x86->x64 sessions A/C/C+S1v5 with identical C62 uploads,
actual Shader+texture pixels, Reset, UID, Host executed v3/v4/v5 Draw
route receipts. Does NOT pretend that S3's separate Host collector has
been linked, and does NOT claim actual game or presented-frame performance.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,shutil,subprocess
from pathlib import Path
from analyze_s2_fr3_client_log import analyze as analyze_s2_fr6
from run_m82_dxvk261_paired_shader import (need,sha,pe_machine,collect_logs,
    frames_from_stdout,EXECUTED,M81_SHA,M81_CLIENT_SHA,M81_HOST_SHA,UPSTREAM,
    audit_m73,audit_m75)

MODES=("a-native-scalar-261","c-texture-v4-261",
       "c-shader-v5-261","a-s2-fr6-on-261")
DXVK261_SHA="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
C62_SHA="7cdb209d40315bdf89da330ba978b628a5f96fc55dba66342f9f9ea397122153"
M79_SHA="ddf70c7600e9a26a1f659dfb05db3e1ffc6f81796d90d529f61a06c7ee72a5d5"

def preflight(f:dict[str,Path])->dict:
    need(all(p.is_file() for p in f.values()),"one M84/S3 matched input missing")
    receipt=json.loads(f["m84_build"].read_text(encoding="utf-8"))
    need(receipt.get("variant")=="pscs-native-c53-dxvk-shared-host" and
         receipt.get("build_id","").startswith("ldb-pscs-c53-host+") and
         receipt.get("m84_official_dxvk261_s3_host_collector_source_locked") is True and
         receipt.get("m84_official_dxvk261_s3_telemetry_default_enabled") is False and
         re.fullmatch(r"[0-9a-f]{64}", receipt.get("source_hashes",{}).get(
             ".deps/dxvk-remix/bridge/src/server/main.cpp", "")),
         "M84 build receipt mismatch: check variant, build ID, S3 flags and Host source SHA")
    need(sha(f["bridge"])!=M81_CLIENT_SHA and sha(f["host"])!=M81_HOST_SHA,
         "M84 paired binaries are an unchanged M81 artifact, not fresh rebuild")
    need(sha(f["dxvk"])==DXVK261_SHA and
         pe_machine(f["dxvk"])==0x8664 and
         pe_machine(f["bridge"])==0x14c and
         pe_machine(f["host"])==0x8664,
         "actual matched x86/x64/official-DXVK261 SHA or PE machine mismatch")
    identity=json.loads(f["identity"].read_text(encoding="utf-8"))
    pin=json.loads(f["dll_hash"].read_text(encoding="utf-8"))
    need(identity.get("schema")=="ldb.s3.dxvk261.composed.v1" and
         identity.get("upstream")==UPSTREAM and
         identity.get("feature_mask")==127 and
         identity.get("source_c62_device_sha256")==C62_SHA and
         identity.get("m79_manifest_sha256")==M79_SHA,
         "S3 integrated DXVK identity mismatch")
    need(pin.get("Hash","").lower()==DXVK261_SHA,
         "S3 integrated DLL SHA manifest mismatch")
    binary=f["dxvk"].read_bytes()
    for entry in (b"LdbDxvkQueryResourceDrawBatchV3",
                  b"LdbDxvkQueryTextureDrawBatchV4",
                  b"LdbDxvkQueryShaderTextureDrawBatchV5",
                  b"LdbDxvkQueryBufferUploadsV5",
                  b"LdbDxvkS3Integrated261IdentityV1",
                  b"LdbDxvkS3StagingV261StatsV1",
                  b"LdbDxvkS3UPPerDraw261StatsV1"):
        need(entry in binary,"missing source-matched DXVK symbol "+repr(entry))
    return identity

def readjson_m87(path):
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    p=argparse.ArgumentParser()
    for field in ("client","bridge","host","dxvk","config",
                  "identity","dll-hash","m84-build","out"):
        p.add_argument("--"+field,required=True,type=Path)
    a=p.parse_args()
    names=("client","bridge","host","dxvk","config",
           "identity","dll_hash","m84_build")
    files={k:getattr(a,k).resolve() for k in names}
    identity=preflight(files)
    output=a.out.resolve()
    need(not output.exists(),"do not overwrite a previous real run")
    output.mkdir(parents=True)
    original=files["config"].read_text(encoding="utf-8")
    original,n=re.subn(r"(?m)^\s*experimental\.m78Profile\s*=\s*\S+\s*$","",original)
    need(n<=1,"ambiguous duplicate original profile keys")
    original,n=re.subn(r"(?m)^\s*experimental\.m80ShaderV5\s*=\s*\S+\s*$","",original)
    need(n<=1,"ambiguous duplicate original Shader opt-in keys")
    # The genuine S2 FR6 research config ships one explicit False. Strip
    # that source value before adding each test mode's unique True/False.
    original,n=re.subn(r"(?m)^\s*client\.s2Fr6Counters\s*=\s*\S+\s*$","",original)
    need(n==1,"M87 original FR6 config must have one default-off key")
    original,n=re.subn(
        r"(?m)^(\s*client\.targetProcess\s*=\s*)\S+",
        r"\g<1>c64_game_client32.exe",original)
    need(n==1,"original M81 game target not uniquely patchable")
    receipts=[]
    for mode in MODES:
        direct=mode in (MODES[1],MODES[2])
        v5=mode==MODES[2]
        fr6_on=mode==MODES[3]
        profile="A" if not direct else "C"
        root=output/mode/"game"/"bin"
        hostdir=root/".l4d2bridge"
        hostdir.mkdir(parents=True)
        for src,dst in ((files["client"],root/"c64_game_client32.exe"),
                        (files["bridge"],root/"dxvk_d3d9.dll"),
                        (files["host"],hostdir/"L4D2Bridge64.exe"),
                        (files["dxvk"],hostdir/"d3d9vk_x64.dll")):
            shutil.copy2(src,dst)
        text=original+("\n# M83 actual x86/x64 official DXVK 2.6.1\n"
                        "experimental.m78Profile = "+profile+"\n"
                        "experimental.m80ShaderV5 = "+("True" if v5 else "False")+"\n"
                        "experimental.m84S3Telemetry = "+("True" if v5 else "False")+"\n"
                        "experimental.m85RouteAudit = True\n"
                        "client.s2Fr6Counters = "+("True" if fr6_on else "False")+"\n")
        (hostdir/"bridge.conf").write_text(text,encoding="utf-8")
        env=dict(os.environ,
            LDB_C51_DXVK_RESOURCES="0",
            LDB_C63_BUFFER_UPLOAD_V5="0",
            LDB_M74_TEXTURE_V4="0",
            LDB_M80_SHADER_V5="0",
            LDB_M80_SHADER_TEST="1",
            LDB_M74_TEXTURE_TEST="1",
            LDB_M73_ROUTE_PROOF="1",
            LDB_M75_SUMMARY="1",
            LDB_C63_HOST_PROOF="1",
            LDB_C66_HOST_PROOF="1",
            LDB_C66_MERGE_UPLOAD_V5="0",
            LDB_C68_INPLACE_UPLOAD_V5="0",
            LDB_C54_HOST_PROOF="0",
            LDB_C55_HOST_RESET_PROOF="0",
            LDB_M71_HOST_PROOF="0",
            LDB_S3_DXVK261_OBSERVER="0",
            LDB_S3_DXVK261_UPDRAW="0",
            LDB_S2_CLIENT_COUNTERS="0")
        print("M83_REAL_CLIENT_HOST_START",mode,flush=True)
        result=subprocess.run(
            [str(root/"c64_game_client32.exe"),str(root/"dxvk_d3d9.dll")],
            cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            encoding="utf-8",errors="replace",timeout=120,check=False)
        (output/(mode+".stdout.log")).write_text(result.stdout,encoding="utf-8")
        need(result.returncode==0,mode+" genuine Client exit "+
             str(result.returncode)+" (full logs retained)")
        frames=frames_from_stdout(result.stdout)
        # Only the actual x86 Client can emit these FR6 summaries. Keep
        # the original S2 parser and exact source-build receipt.
        sources=[]
        if "LDB S2 FR3 counts " in result.stdout:
            sources.append(("client-stdout",result.stdout))
        for candidate in sorted((output/mode).rglob("*.log")):
            payload=candidate.read_text(encoding="utf-8",errors="replace")
            if "LDB S2 FR3 counts " in payload:
                sources.append((str(candidate),payload))
        fr6_proof=None
        if fr6_on:
            need(bool(sources),
                 mode+" true x86 FR6 checkpoint absent in actual matched process")
            logname,raw=max(sources,key=lambda x:x[1].count("LDB S2 FR3 counts "))
            fr6_proof=analyze_s2_fr6(raw,readjson_m87(files["m84_build"]))
            stats=fr6_proof["last_cumulative"]
            need(fr6_proof["summary_count"]>=1 and
                 stats["present_commands_queued"]>=1 and
                 stats["physical_blocks"]>0 and
                 fr6_proof["source_build_id"]==readjson_m87(files["m84_build"])["build_id"],
                 "S2 FR6 actual x86 Client counts not recorded")
            (output/"m87-fr6-real-client-counters.json").write_text(
               json.dumps(fr6_proof,indent=2)+"\n",encoding="utf-8")
            print("M87_FR6_REAL_X86_CONF_ENABLED_OVER_ENV_DISABLED_PASS",
                  logname,stats["physical_blocks"],flush=True)
        else:
            need(not sources,mode+" S2 FR6 logged despite conf=False")
        host=collect_logs(output/mode)
        need("Non-RTX standard d3d9vk_x64.dll loaded" in host and
             "L4D2 backend:" in host,mode+" actual x64 Host did not load backend")
        need(host.count("M78_CONFIG_SELECTED profile="+profile)==1,
             mode+" x64 Host selected wrong bridge.conf M78 profile")
        need(host.count("M81_SHADER_CONFIG_SESSION source=bridge.conf enabled="+
                        ("1" if v5 else "0")+" invalid=0")==1,
             mode+" Shader flag not sourced from bridge.conf over env=0")
        # M73 is intentionally a conditional C54-resource-prefix tracer,
        # NOT an exhaustive direct receiver type audit. M85 instead counts
        # each actually executed direct Draw at the selected v3/v4/v5 call.
        route=(audit_m73(host,direct_expected=False) if not direct
               else {"validated_by":"M85 exact DXVK native receiver selection"})
        summary=audit_m75(host,expected_direct=direct,expanded=True)
        vpath=re.findall(r"M85_NATIVE_RECEIVER_ROUTE_SESSION (\{[^\r\n]+\})",host)
        need(len(vpath)==1,mode+" missing exactly one typed native receiver receipt")
        typed=json.loads(vpath[0])
        need(typed.get("schema")=="ldb.m85.native-version.v1" and
             typed.get("host_pid")==summary["host_pid"] and
             typed.get("session_id")==summary["session_id"],
             mode+" mismatched actual Host identity in typed receipt")
        version=("v5" if v5 else "v4" if direct else None)
        for field in ("v3","v4","v5"):
            pre=4 if version==field else 0
            need(typed.get(field+"_pre")==pre and
                 typed.get(field+"_post")==pre,
                 mode+" per-version executed x64 Host Draw route failed: "+field)
        need(sum(typed[x+"_pre"]+typed[x+"_post"] for x in ("v3","v4","v5"))
             ==summary["direct"],mode+" subtype native counts != M75 executed Draws")
        if direct:
            need("M73_SCALAR_ROUTE_" not in host,
                 mode+" original scalar handler ran despite true Direct")
        found=EXECUTED.findall(host)
        if v5:
            need(host.count("M84_S3_ATTACH module=actual_loaded_host_dxvk status=0 attached=1")==1,
                 "M84 Host did not attach exact versioned S3 V8/V9 to loaded d3d9vk_x64.dll")
            snapshots=re.findall(r"M84_S3_DXVK261_HOST (\{[^\r\n]+\})",host)
            need(len(snapshots)==2,
                 "M84 genuine Host must emit one successful Reset epoch and one shutdown snapshot")
            parsed=[json.loads(x) for x in snapshots]
            m75_token=summary["session_id"].encode("utf-8")
            token=14695981039346656037
            for char in m75_token:
                token=((token^char)*1099511628211)&0xffffffffffffffff
            for idx,sample in enumerate(parsed):
                need(sample.get("schema")=="ldb.s3.dxvk261.host.v1" and
                     sample.get("source")=="actual_loaded_d3d9.dll" and
                     sample.get("upstream")==UPSTREAM and
                     sample.get("pid")==summary["host_pid"] and
                     sample.get("host_session")==token and
                     sample.get("device_epoch")==idx and
                     sample.get("observer_stage_on")==1 and
                     sample.get("observer_up_on")==1 and
                     sample.get("s1_c62_sha256")==C62_SHA and
                     sample.get("s1_m79_manifest_sha256")==M79_SHA,
                     "M84 S3 collector uses wrong real Host/DXVK identity or Reset epoch")
            need("M84_S3_CAPTURE reason=quiescent_shutdown epoch=1 result=0" in host and
                 "M84_S3_HOST_COLLECTOR_CLOSED" in host,
                 "M84 Host S3 telemetry did not close before DXVK unload")
        else:
            need("M84_S3_DXVK261_HOST " not in host and
                 "M84_S3_ATTACH " not in host,
                 "M84 Host observer was enabled without bridge.conf opt-in")
        if v5:
            need(len(found)==1 and tuple(map(int,found[0]))==(8,16,8),
                 "M83 real Host failed actual Shader-v5 16 constants/8 Draw")
        else:
            need(not found,"v5 executed in a control mode")
        # M74's legacy diagnostics require a texture reference in the
        # exact prefix, and can legitimately print zero for the actual v4
        # receiver. M85's bounded post-submit route is authoritative.
        before=host.count("M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
        after=host.count("M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
        need((before,after)==(0,0) if v5 else True,
             mode+" v5 Draw falsely counted as legacy v4")
        # Real C62/V5 upload receipts are generated only after resource
        # uploads on the loaded x64 DXVK and per-reset lifecycle.
        need("C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS" in host and
             "C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS" in host,
             mode+" missing genuine C62 buffered v5 unlock before/after Reset")
        receipts.append(dict(mode=mode,profile=profile,shader_v5=v5,
                             frame_hashes=[frames[i]["hash"] for i in range(8)],
                             m73=route,m75=summary,m85_typed=typed,
                             fr6_enabled=fr6_on,fr6_attested=bool(fr6_proof),
                             m74_v4_pre=before,
                             m74_v4_post=after,
                             actual_v5_constants=int(found[0][1]) if found else 0,
                             actual_v5_draws=int(found[0][2]) if found else 0))
        print("M83_GENUINE_V261_MODE_PASS",mode,
              "executed_direct",summary["direct"],
              "native_scalar",summary["native_scalar"],flush=True)
    for i in range(8):
        expected=receipts[0]["frame_hashes"][i]
        need(all(row["frame_hashes"][i]==expected for row in receipts),
             "A versus C versus C+Shader-v5 real pixel mismatch cycle "+str(i))
    receipt=dict(schema="ldb.m83.actual.x86-x64-dxvk261.v1",
                 upstream=UPSTREAM,s3_identity=identity,
                 m84_client_sha256=sha(files["bridge"]),
                 m84_host_sha256=sha(files["host"]),
                 m84_build_id=json.loads(files["m84_build"].read_text())["build_id"],
                 dxvk261_sha256=DXVK261_SHA,
                 c62_device_sha256=C62_SHA,m79_manifest_sha256=M79_SHA,
                 modes=receipts,mode_count=4,all_eight_frames_exact=True,
                 m87_s2_fr6_real_x86_client_attested=True,
                 one_reset_each=True,real_dxvk_c62_uploads=True,
                 real_shader_v5_records=16,real_shader_v5_draws=8,
                 s3_host_collector_connected=True,
                 typed_v3_v4_v5_native_receiver_verified=True,
                 s4_real_presented_frames=None,
                 l4d2_gameplay_validated=False,
                 performance_claim=None)
    (output/"m87-paired-receipt.json").write_text(
        json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("M87_ACTUAL_X86_FR6_AA_AND_X64_V345_S3_DXVK261_RESET_PIXEL_PASS",
          DXVK261_SHA,flush=True)
if __name__=="__main__": main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M83 first genuine cross-process official DXVK 2.6.1 acceptance.

Three real x86->x64 sessions A/C/C+S1v5 with identical C62 uploads,
actual Shader+texture pixels, Reset, UID, Host executed v3/v4/v5 Draw
route receipts. Does NOT pretend that S3's separate Host collector has
been linked, and does NOT claim actual game or presented-frame performance.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,shutil,subprocess
from pathlib import Path
from run_m82_dxvk261_paired_shader import (need,sha,pe_machine,collect_logs,
    frames_from_stdout,EXECUTED,M81_SHA,M81_CLIENT_SHA,M81_HOST_SHA,UPSTREAM,
    audit_m73,audit_m75)

MODES=("a-native-scalar-261","c-texture-v4-261","c-shader-v5-261")
DXVK261_SHA="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
C62_SHA="7cdb209d40315bdf89da330ba978b628a5f96fc55dba66342f9f9ea397122153"
M79_SHA="ddf70c7600e9a26a1f659dfb05db3e1ffc6f81796d90d529f61a06c7ee72a5d5"

def preflight(f:dict[str,Path])->dict:
    need(all(p.is_file() for p in f.values()),"one attested M81/S3 input missing")
    info=json.loads(f["build_info"].read_text(encoding="utf-8"))
    need(info.get("source_sha")==M81_SHA and
         info.get("build_id","").startswith("ldb-pscs-c53-host+"),
         "M81 paired Client/Host build identity changed")
    need(sha(f["bridge"])==M81_CLIENT_SHA and
         sha(f["host"])==M81_HOST_SHA,"not the previously verified M81 binaries")
    need(sha(f["dxvk"])==DXVK261_SHA and
         pe_machine(f["dxvk"])==0x8664 and
         pe_machine(f["bridge"])==0x14c and
         pe_machine(f["host"])==0x8664,
         "actual source-locked x86/x64/official-261 DLL hashes or PE machine mismatch")
    identity=json.loads(f["identity"].read_text(encoding="utf-8"))
    pin=json.loads(f["dll_hash"].read_text(encoding="utf-8"))
    need(identity.get("schema")=="ldb.s3.dxvk261.composed.v1" and
         identity.get("upstream")==UPSTREAM and
         identity.get("feature_mask")==127 and
         identity.get("source_c62_device_sha256")==C62_SHA and
         identity.get("m79_manifest_sha256")==M79_SHA,
         "S3 unified DXVK 2.6.1 S1/C62/M79/V8/V9 identity does not match")
    need(pin.get("Hash","").lower()==DXVK261_SHA,
         "S3 build manifest does not match actual payload")
    binary=f["dxvk"].read_bytes()
    for entry in (b"LdbDxvkQueryResourceDrawBatchV3",
                  b"LdbDxvkQueryTextureDrawBatchV4",
                  b"LdbDxvkQueryShaderTextureDrawBatchV5",
                  b"LdbDxvkQueryBufferUploadsV5",
                  b"LdbDxvkS3Integrated261IdentityV1",
                  b"LdbDxvkS3StagingV261StatsV1",
                  b"LdbDxvkS3UPPerDraw261StatsV1"):
        need(entry in binary,"missing exact required x64 DXVK symbol "+repr(entry))
    return identity

def main():
    p=argparse.ArgumentParser()
    for field in ("client","bridge","host","dxvk","config","build-info",
                  "identity","dll-hash","out"):
        p.add_argument("--"+field,required=True,type=Path)
    a=p.parse_args()
    names=("client","bridge","host","dxvk","config","build_info",
           "identity","dll_hash")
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
    original,n=re.subn(
        r"(?m)^(\s*client\.targetProcess\s*=\s*)\S+",
        r"\g<1>c64_game_client32.exe",original)
    need(n==1,"original M81 game target not uniquely patchable")
    receipts=[]
    for mode in MODES:
        direct=(mode!=MODES[0])
        v5=(mode==MODES[2])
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
                        "experimental.m80ShaderV5 = "+("True" if v5 else "False")+"\n")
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
            LDB_S3_DXVK261_UPDRAW="0")
        print("M83_REAL_CLIENT_HOST_START",mode,flush=True)
        result=subprocess.run(
            [str(root/"c64_game_client32.exe"),str(root/"dxvk_d3d9.dll")],
            cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            encoding="utf-8",errors="replace",timeout=120,check=False)
        (output/(mode+".stdout.log")).write_text(result.stdout,encoding="utf-8")
        need(result.returncode==0,mode+" genuine Client exit "+
             str(result.returncode)+" (full logs retained)")
        frames=frames_from_stdout(result.stdout)
        host=collect_logs(output/mode)
        need("Non-RTX standard d3d9vk_x64.dll loaded" in host and
             "L4D2 backend:" in host,mode+" actual x64 Host did not load backend")
        need(host.count("M78_CONFIG_SELECTED profile="+profile)==1,
             mode+" x64 Host selected wrong bridge.conf M78 profile")
        need(host.count("M81_SHADER_CONFIG_SESSION source=bridge.conf enabled="+
                        ("1" if v5 else "0")+" invalid=0")==1,
             mode+" Shader flag not sourced from bridge.conf over env=0")
        route=audit_m73(host,direct_expected=direct)
        summary=audit_m75(host,expected_direct=direct,expanded=True)
        found=EXECUTED.findall(host)
        if v5:
            need(len(found)==1 and tuple(map(int,found[0]))==(8,16,8),
                 "M83 real Host failed actual Shader-v5 16 constants/8 Draw")
        else:
            need(not found,"v5 executed in a control mode")
        before=host.count("M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
        after=host.count("M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
        need((before,after)==((4,4) if mode==MODES[1] else (0,0)),
             mode+" native v4 or v5 real Draw route falsely classified")
        # Real C62/V5 upload receipts are generated only after resource
        # uploads on the loaded x64 DXVK and per-reset lifecycle.
        need("C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS" in host and
             "C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS" in host,
             mode+" missing genuine C62 buffered v5 unlock before/after Reset")
        receipts.append(dict(mode=mode,profile=profile,shader_v5=v5,
                             frame_hashes=[frames[i]["hash"] for i in range(8)],
                             m73=route,m75=summary,m74_v4_pre=before,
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
                 m81_client_sha256=M81_CLIENT_SHA,
                 m81_host_sha256=M81_HOST_SHA,
                 dxvk261_sha256=DXVK261_SHA,
                 c62_device_sha256=C62_SHA,m79_manifest_sha256=M79_SHA,
                 modes=receipts,mode_count=3,all_eight_frames_exact=True,
                 one_reset_each=True,real_dxvk_c62_uploads=True,
                 real_shader_v5_records=16,real_shader_v5_draws=8,
                 s3_host_collector_connected=False,
                 s4_real_presented_frames=None,
                 l4d2_gameplay_validated=False,
                 performance_claim=None)
    (output/"m83-paired-receipt.json").write_text(
        json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("M83_ACTUAL_X86_X64_OFFICIAL_DXVK261_A_C_V5_C62_M79_SHADER_RESET_PIXEL_PARITY_PASS",
          DXVK261_SHA,flush=True)
if __name__=="__main__": main()

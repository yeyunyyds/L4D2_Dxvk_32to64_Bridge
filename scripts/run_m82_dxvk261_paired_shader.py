#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M82 two genuine x86 Client→x64 Host→official DXVK2.6.1 shader runs.

Uses M81 *pinned, previously compiled* Bridge only. The official 2.6.1
S1 v3/v4/v5 DLL lacks C62 BufferUploadsV5 and M79 OOM guard. Set C63=0
in BOTH processes; this gate proves Shader v5 only, NOT a game candidate.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,shutil,subprocess
from pathlib import Path
from audit_m73_routes import analyze as audit_m73
from audit_m75_summary import analyze as audit_m75

UPSTREAM="2b1a284f8453baa2bd193709b67e5183074c74ba"
M81_SHA="871082d8fb29e29034385bb0e0adf76bbd4af88b"
M81_CLIENT_SHA="3ab15e9e17d5f886788997e0d6c071f54839975e62621a2b251aaa52acf7b6e5"
M81_HOST_SHA="26c1d8daae35be471e140ded9d10ea998efe454798e910b921b94f19157e3d6d"
PIXEL=re.compile(
    r"C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=(\d+) indexed=([01]) "
    r"uploads=(\d+) colored=(\d+) hash=([0-9a-f]{16})")
EXECUTED=re.compile(
    r"M80_V5_SESSION batches=(\d+) constant_records=(\d+) direct_draws=(\d+)")
MODES=("shader-scalar-261","shader-direct-261")

def need(ok,msg):
    if not ok:raise RuntimeError("M82 official-DXVK261 proof: "+msg)

def sha(path:Path)->str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def pe_machine(path:Path)->int:
    import struct
    raw=path.read_bytes()
    need(len(raw)>=64 and raw[:2]==b"MZ","not a PE "+str(path))
    offset=struct.unpack_from("<I",raw,0x3c)[0]
    need(offset+6<=len(raw) and raw[offset:offset+4]==b"PE\0\0",
         "invalid PE "+str(path))
    return struct.unpack_from("<H",raw,offset+4)[0]

def collect_logs(root:Path):
    host=[]
    session=[]
    for f in root.rglob("*"):
        if not f.is_file() or f.stat().st_size>16*1024*1024:
            continue
        norm=f.as_posix().lower()
        if norm.endswith("/bridge-host-x64.log"):
            host.append(f.read_text(encoding="utf-8",errors="replace"))
        if norm.endswith("/session-info.txt"):
            session.append(f.read_text(encoding="utf-8",errors="replace"))
    need(len(host)==1 and len(session)==1,
         "missing/duplicate x64 Host and session log")
    need("role=host-x64 " in session[0] and "bits=64" in session[0],
         "client bypassed genuine x64 Host")
    return host[0]

def frames_from_stdout(stdout:str):
    hits=PIXEL.findall(stdout)
    need(len(hits)==8,"missing eight actual D3D9 framebuffer readbacks")
    frames={}
    for cyc,idx,uploads,col,h in hits:
        i=int(cyc)
        need(i not in frames and int(idx)==(i&1) and int(uploads)==19
             and int(col)==4753,"wrong indexed/VB/IB frame workload")
        frames[i]={"hash":h,"colored":int(col),"uploads":int(uploads)}
    need(set(frames)==set(range(8)) and
         len({f["hash"] for f in frames.values()})==8,
         "stale/misaligned RenderTarget frames")
    need("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS" in stdout and
         "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS" in stdout,
         "not genuine pre-and-post Reset D3D9 lifecycle")
    return frames

def main():
    ap=argparse.ArgumentParser()
    for name in ("client","bridge","host","dxvk","config","build-info","out"):
        ap.add_argument("--"+name,type=Path,required=True)
    ap.add_argument("--s1-manifest",type=Path,required=True)
    args=ap.parse_args()
    files={k:getattr(args,k).resolve() for k in
           ("client","bridge","host","dxvk","config","build_info","s1_manifest")}
    need(all(p.is_file() for p in files.values()),"missing pinned M81/S1 input file")
    info=json.loads(files["build_info"].read_text(encoding="utf-8"))
    need(info.get("source_sha")==M81_SHA and
         info.get("build_id","").startswith("ldb-pscs-c53-host+"),
         "M81 original combined Bridge binary identity not attested")
    need(sha(files["bridge"])==M81_CLIENT_SHA and
         sha(files["host"])==M81_HOST_SHA,
         "M81 actual Client/Host do not match original passed paired CI")
    need(pe_machine(files["bridge"])==0x14c and
         pe_machine(files["host"])==0x8664 and
         pe_machine(files["dxvk"])==0x8664,
         "wrong 32-bit Client/x64 Host/2.6.1 DXVK architecture")
    dxvk=files["dxvk"].read_bytes()
    need(all(b in dxvk for b in (
        b"LdbDxvkQueryResourceDrawBatchV3",
        b"LdbDxvkQueryTextureDrawBatchV4",
        b"LdbDxvkQueryShaderTextureDrawBatchV5")),
        "official 2.6.1 native v3/v4/Shader-v5 exports absent")
    need(b"LdbDxvkQueryBufferUploadsV5" not in dxvk,
         "M82 must isolate Shader from a separate C62 ABI or version-mixed DLL")
    source=json.loads(files["s1_manifest"].read_text(encoding="utf-8"))
    need(source.get("upstream")==UPSTREAM and source.get("abi")==5,
         "not exact official 2.6.1 S1 independent Shader-v5 source manifest")
    output=args.out.resolve()
    need(not output.exists(),"refuses overwrite of previous genuine paired run")
    output.mkdir(parents=True)
    baseline_config=files["config"].read_text(encoding="utf-8")
    # Previously released M81 candidate carries profile A; this isolated
    # 2.6.1 test MUST strip it or Profile A would force C63 uploads ON.
    baseline_config,n=re.subn(
        r"(?m)^\s*experimental\.m78Profile\s*=\s*\S+\s*$","",
        baseline_config)
    need(n<=1,"duplicate M78 config profile unexpectedly found")
    baseline_config,n=re.subn(
        r"(?m)^(\s*client\.targetProcess\s*=\s*)\S+",
        r"\g<1>c64_game_client32.exe",baseline_config)
    need(n==1,"Bridge synthetic game target process not uniquely set")
    need("experimental.m80ShaderV5" not in baseline_config,
         "ambiguous Shader v5 config; refuse duplicate keys")
    rows=[]
    for mode in MODES:
        direct=mode==MODES[1]
        root=output/mode/"game"/"bin"
        root.mkdir(parents=True)
        bridge_dir=root/".l4d2bridge"
        bridge_dir.mkdir()
        for source_path,dest in (
            (files["client"],root/"c64_game_client32.exe"),
            (files["bridge"],root/"dxvk_d3d9.dll"),
            (files["host"],bridge_dir/"L4D2Bridge64.exe"),
            (files["dxvk"],bridge_dir/"d3d9vk_x64.dll")):
            shutil.copy2(source_path,dest)
        text=baseline_config+(
            "\n# M82 Shader-only 2.6.1: C63 intentionally left OFF.\n"
            "experimental.m80ShaderV5 = "+("True" if direct else "False")+"\n")
        (bridge_dir/"bridge.conf").write_text(text,encoding="utf-8")
        # A real client process and its spawned Host receive env=0 for
        # shader v5. Only the config may activate native v5 in direct run.
        env=dict(os.environ,
            LDB_C51_DXVK_RESOURCES="1" if direct else "0",
            LDB_M74_TEXTURE_V4="1" if direct else "0",
            LDB_C63_BUFFER_UPLOAD_V5="0",
            LDB_M80_SHADER_V5="0",
            LDB_M80_SHADER_TEST="1",
            LDB_M74_TEXTURE_TEST="1",
            LDB_M73_ROUTE_PROOF="1",
            LDB_M75_SUMMARY="1",
            LDB_C66_MERGE_UPLOAD_V5="0",
            LDB_C68_INPLACE_UPLOAD_V5="0",
            LDB_C54_HOST_PROOF="0",
            LDB_C55_HOST_RESET_PROOF="0",
            LDB_M71_HOST_PROOF="0",
            LDB_S3_DXVK_DISCARD_THROTTLE="0")
        print("M82_REAL_PROCESS_START",mode,flush=True)
        p=subprocess.run([str(root/"c64_game_client32.exe"),
                          str(root/"dxvk_d3d9.dll")],cwd=root,
                         env=env,stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT,encoding="utf-8",
                         errors="replace",timeout=90,check=False)
        (output/(mode+".stdout.log")).write_text(p.stdout,encoding="utf-8")
        need(p.returncode==0,mode+" original x86 Client exit "+
             str(p.returncode)+"; see archived logs")
        frames=frames_from_stdout(p.stdout)
        host=collect_logs(output/mode)
        need("Non-RTX standard d3d9vk_x64.dll loaded" in host and
             "L4D2 backend:" in host,
             "real x64 Host did not load external custom DXVK DLL")
        source_label=("M81_SHADER_CONFIG_SESSION source=bridge.conf enabled="+
                      ("1" if direct else "0")+" invalid=0")
        need(host.count(source_label)==1,
             mode+" M81 config did not override env=0 in real Host")
        route=audit_m73(host,direct_expected=direct)
        bounded=audit_m75(host,expected_direct=direct,expanded=True)
        match=EXECUTED.findall(host)
        if direct:
            need(len(match)==1 and tuple(map(int,match[0]))==(8,16,8),
                 "actual official 2.6.1 Shader-v5 16 constants+8 Draws absent")
        else:
            need(not match,"scalar control accidentally used DXVK v5")
        # This reduced backend deliberately lacks C62 Upload v5.
        need("C63_REAL_HOST_V5_MULTI_UNLOCK_BATCH_PASS" not in host and
             "C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=8" not in host,
             "forbidden 3.2.1-only C62 route executed")
        rows.append(dict(mode=mode,exit=p.returncode,frames=frames,
            m73=route,m75=bounded,m80_v5=dict(zip(
                ("batches","constant_records","actual_draws"),map(int,match[0])))
                if match else None,
            config_opt_in=direct,dxvk_sha256=sha(files["dxvk"]),
            client_sha256=sha(files["bridge"]),host_sha256=sha(files["host"])))
        print("M82_REAL_HOST_SHADER_ROUTE",mode,
              "direct="+str(bounded["direct"]),
              "scalar="+str(bounded["native_scalar"]),
              "uid_anomalies="+str(bounded["duplicate_uid_count"]),flush=True)
    scalar,direct=rows
    for i in range(8):
        need(scalar["frames"][i]["hash"]==direct["frames"][i]["hash"],
             "actual official v2.6.1 Shader scalar/v5 pixels diverge cycle "+str(i))
    receipt=dict(schema="ldb.m82.dxvk261.actual-paired-shader.v1",
        official_dxvk_source=UPSTREAM,s1_port_commit=
        "ddc565d27656d2d5cd4ceab8f9bea75d05f371e6",
        m81_bridge_source=M81_SHA,dxvk_sha256=sha(files["dxvk"]),
        client_sha256=sha(files["bridge"]),host_sha256=sha(files["host"]),
        scope="only Shader-v5 with original scalar VB/IB unlock; C62/M79 not ported",
        mode_count=2,full_raster_matches=True,actual_v5_draws=8,
        native_shader_constants=16,reset_epochs=[0,1],
        no_doubled_uid=True,
        gameplay_tested=False,gameplay_fps_gain=None,experimental_default_enabled=False,
        modes=rows)
    (output/"m82-paired-receipt.json").write_text(
        json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("M82_OFFICIAL_DXVK261_GENUINE_X86_X64_SHADER_V5_RESET_PIXEL_PARITY_PASS",
          receipt["dxvk_sha256"],flush=True)

if __name__=="__main__":
    main()

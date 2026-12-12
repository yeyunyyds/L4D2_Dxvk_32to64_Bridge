#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M90: package ONLY already-proven M85 x86/x64 + official 2.6.1 binaries.

No DXVK rebuild, game launch, installation, release, FPS synthesis or
unverified FR6 source mixing. The original full paired receipt and exact
Windows CI build hashes are a *prerequisite*. Every output file is sealed.
"""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,struct,sys,zipfile
from pathlib import Path

DXVK_SHA="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
C62_SHA="7cdb209d40315bdf89da330ba978b628a5f96fc55dba66342f9f9ea397122153"
M79_SHA="ddf70c7600e9a26a1f659dfb05db3e1ffc6f81796d90d529f61a06c7ee72a5d5"
ACCEPTED_M88_CI="48964009832"
ACCEPTED_M88_HEAD="19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d"
MODES=("a-native-scalar-261","c-texture-v4-261","c-shader-v5-261")
BINARIES={
 "bin/dxvk_d3d9.dll":0x14c,
 "bin/.l4d2bridge/L4D2Bridge64.exe":0x8664,
 "bin/.l4d2bridge/L4D2Bridge32.exe":0x14c,
 "bin/.l4d2bridge/d3d9vk_x64.dll":0x8664,
}
ROOT=Path(__file__).resolve().parents[1]
class Reject(ValueError): pass
def must(ok,why):
    if not ok:raise Reject("M90 FAIL CLOSED: "+why)
def sha(b):return hashlib.sha256(b).hexdigest()
def readjson(path):return json.loads(path.read_text(encoding="utf-8"))
def pe(raw):
    must(raw[:2]==b"MZ" and len(raw)>64,"missing PE MZ")
    off=struct.unpack_from("<I",raw,60)[0]
    must(off+24<len(raw) and raw[off:off+4]==b"PE\0\0","bad PE signature")
    return struct.unpack_from("<H",raw,off+4)[0]
def safe_config(source,profile,shader,diagnostic):
    lines=source.splitlines()
    forbidden=("experimental.m78Profile","experimental.m80ShaderV5",
               "experimental.m84S3Telemetry","experimental.m85RouteAudit")
    base=[line for line in lines if
          not any(re.match(r"^\s*"+re.escape(k)+r"\s*=",line)
                  for k in forbidden)]
    value={}
    for line in base:
        m=re.match(r"^\s*([A-Za-z][A-Za-z0-9_.]*)\s*=\s*([^\s#]+)",line)
        if m:value.setdefault(m.group(1),[]).append(m.group(2))
    for k,v in (("client.targetProcess","left4dead2.exe"),
                ("forceX64Server","True"),
                ("client.testX86Server","False"),
                ("client.apiWaitDiagnostics","False"),
                ("server.apiWaitDiagnostics","False"),
                ("logApiCalls","False"),
                ("logServerCommands","False")):
        must(value.get(k)==[v],f"unverified game config {k} expected {v}")
    must(profile in ("A","C") and not(shader and profile=="A"),
         "invalid A/C/v5 combination")
    settings=dict(experimental_m78Profile=profile,
                  experimental_m80ShaderV5="True" if shader else "False",
                  experimental_m84S3Telemetry="True" if diagnostic else "False",
                  experimental_m85RouteAudit="True" if diagnostic else "False")
    extra="\n".join(k.replace("_",".",1)+" = "+v for k,v in settings.items())
    # By replacing only first underscore, experimental_m78Profile -> experimental.m78Profile.
    return ("\n".join(base).rstrip()+"\n\n# M90 research: same four binaries, one changed config\n"
            +extra+"\n").encode("utf-8")
def validate_receipt(r,build,bridge_files,dxvk,identity):
    must(r.get("schema")=="ldb.m83.actual.x86-x64-dxvk261.v1"
         and r.get("mode_count")==3 and r.get("all_eight_frames_exact") is True
         and r.get("one_reset_each") is True
         and r.get("real_dxvk_c62_uploads") is True
         and r.get("real_shader_v5_records")==16
         and r.get("real_shader_v5_draws")==8
         and r.get("s3_host_collector_connected") is True
         and r.get("typed_v3_v4_v5_native_receiver_verified") is True
         and r.get("l4d2_gameplay_validated") is False
         and r.get("performance_claim") is None,
         "original REAL M85 three-mode executable evidence incomplete")
    must(build.get("source_commit")==ACCEPTED_M88_HEAD,
         "unexpected actual Windows CI source commit")
    must(build.get("build_id")==r.get("m84_build_id")
         and build.get("m85_exact_executed_dxvk_v345_route_source_locked") is True
         and build.get("m84_official_dxvk261_s3_host_collector_source_locked") is True
         and build.get("m85_exact_native_route_audit_default_enabled") is False
         and build.get("m84_official_dxvk261_s3_telemetry_default_enabled") is False
         and build.get("m78_s2_fr3_source_headers_present") is True,
         "binary compilation identity or M85/S3/S2 FR3 default OFF invalid")
    files=build.get("files",{})
    for path in BINARIES:
        if path.endswith("d3d9vk_x64.dll"):continue
        must(sha(bridge_files[path])==files.get(path),
             "native source-proven binary SHA mismatch "+path)
    must(sha(bridge_files["bin/dxvk_d3d9.dll"])==r.get("m84_client_sha256")
         and sha(bridge_files["bin/.l4d2bridge/L4D2Bridge64.exe"])
            ==r.get("m84_host_sha256"),"actual M85 receipt binaries differ")
    must(sha(dxvk)==DXVK_SHA and r.get("dxvk261_sha256")==DXVK_SHA,
         "unverified official DXVK 2.6.1 payload")
    must(r.get("c62_device_sha256")==C62_SHA and
         r.get("m79_manifest_sha256")==M79_SHA and
         identity==r.get("s3_identity"),"S1/S3 identity drift")
    seq=r.get("modes")
    must(isinstance(seq,list) and tuple(x.get("mode") for x in seq)==MODES,
         "missing/extra genuine process mode")
    frames=[]
    for i,row in enumerate(seq):
        summary=row.get("m75",{})
        typed=row.get("m85_typed",{})
        direct=8 if i else 0
        counts=[summary.get(x) for x in ("direct","native_scalar",
                   "generic_scalar","executed_draws","duplicate_uid_count",
                   "different_device_draws","reset_count")]
        must(counts==[direct,0 if i else 8,0,8,0,0,1],
             "incorrect genuine Host Draw/UID/Reset receipt "+row["mode"])
        must(summary.get("reset_epochs")==[0,1] and
             typed.get("session_id")==summary.get("session_id") and
             typed.get("host_pid")==summary.get("host_pid"),
             "typed vs bounded Host identity/Reset disagreement")
        kind={0:None,1:"v4",2:"v5"}[i]
        for v in ("v3","v4","v5"):
            must(typed.get(v+"_pre")==(4 if kind==v else 0) and
                 typed.get(v+"_post")==(4 if kind==v else 0),
                 "incorrect executed v3/v4/v5 typed receiver proof")
        must(row.get("actual_v5_constants")==(16 if i==2 else 0) and
             row.get("actual_v5_draws")==(8 if i==2 else 0),
             "Shader v5 actual execution count mismatch")
        hashes=row.get("frame_hashes")
        must(isinstance(hashes,list) and len(hashes)==8 and
             len(set(hashes))==8 and all(re.fullmatch("[0-9a-f]{16}",h or "")
                                       for h in hashes),
             "invalid eight full-frame readback hashes")
        frames.append(hashes)
    must(frames[0]==frames[1]==frames[2],
         "not same workload and pixels across actual x86/x64 A/C/v5 sessions")
def verify(folder:Path):
    manifest=readjson(folder/"M90-FULL-PAYLOAD.json")
    must(manifest.get("schema")=="ldb.m90.research.field.payload.v1"
         and manifest.get("gameplay_validated") is False
         and manifest.get("performance_gain_confirmed") is False
         and manifest.get("ci_run")==ACCEPTED_M88_CI,
         "manifest provenance/schema/claims invalid")
    files=manifest.get("files",{})
    must(isinstance(files,dict) and len(files)>10,"incomplete payload manifest")
    on_disk={p.relative_to(folder).as_posix():p for p in folder.rglob("*") if p.is_file()}
    must(set(on_disk)==set(files)|{"M90-FULL-PAYLOAD.json"},
         "missing/extra/corrupted payload file")
    for name,expected in files.items():
        must(re.fullmatch(r"[0-9a-f]{64}",expected or "") is not None and
             sha(on_disk[name].read_bytes())==expected,
             "payload SHA mismatch "+name)
    for name,arch in BINARIES.items():
        must(pe(on_disk[name].read_bytes())==arch,"wrong cross-process architecture "+name)
    must(sha(on_disk["bin/.l4d2bridge/d3d9vk_x64.dll"].read_bytes())==DXVK_SHA,
         "DXVK 2.6.1 identity drift")
    print("M90_FULL_MATCHED_OFFICIAL_DXVK261_GAME_PAYLOAD_VERIFY_PASS",
          len(files),"payload files",flush=True)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--verify",type=Path,help="Verify package root using full manifest")
    ap.add_argument("--dist",type=Path)
    ap.add_argument("--dxvk",type=Path)
    ap.add_argument("--evidence",type=Path)
    ap.add_argument("--identity",type=Path)
    ap.add_argument("--config",type=Path)
    ap.add_argument("--out",type=Path)
    a=ap.parse_args()
    if a.verify:return verify(a.verify)
    must(all(getattr(a,x) for x in ("dist","dxvk","evidence","identity",
                                    "config","out")),"missing all build inputs")
    must(not a.out.exists() and not a.out.with_suffix(".zip").exists(),
         "never overwrite a previously verified research package")
    receipt=readjson(a.evidence)
    build=readjson(a.dist/"BUILD-INFO.json")
    identity=readjson(a.identity)
    contents={}
    for path,arch in BINARIES.items():
        b=a.dxvk.read_bytes() if path.endswith("d3d9vk_x64.dll") else (a.dist/path).read_bytes()
        must(pe(b)==arch,"actual PE machine mismatch "+path)
        contents[path]=b
    validate_receipt(receipt,build,contents,a.dxvk.read_bytes(),identity)
    base=a.config.read_text(encoding="utf-8")
    profiles={"A":("A",False,False),
              "C":("C",False,False),
              "C-Shader-v5":("C",True,False),
              "C-Shader-v5-evidence":("C",True,True)}
    configs={name:safe_config(base,*args) for name,args in profiles.items()}
    # One default safe A config. Users may copy an entire alternative config
    # to bin/.l4d2bridge/bridge.conf with the game and Host fully closed.
    contents["bin/.l4d2bridge/bridge.conf"]=configs["A"]
    for name,raw in configs.items():
        contents["measurement/configs/"+name+".conf"]=raw
    contents["measurement/M85-REAL-THREE-MODE-RECEIPT.json"]=a.evidence.read_bytes()
    contents["measurement/M85-BUILD-INFO.json"]=(a.dist/"BUILD-INFO.json").read_bytes()
    contents["measurement/S1-S3-DXVK261-IDENTITY.json"]=a.identity.read_bytes()
    for path in ("scripts/m75_review.py","scripts/m75_host_attest.py",
                 "scripts/m75_presentmon_import.py","scripts/m75_timeline.py",
                 "docs/IPC-3.0-S4-M75-MEASUREMENT.md"):
        p=ROOT/path
        must(p.is_file(),"S4 original independent reviewer missing "+path)
        contents["measurement/"+p.name]=p.read_bytes()
    contents["README-M90-FIELD.txt"]=(
      "M90 RESEARCH ONLY. NOT RELEASED / NOT GAME-TESTED / NO FPS CLAIM.\n"
      "This is exactly ONE M88 quiet-Host x86 Client, x64 Host and official\n"
      "DXVK 2.6.1 backend, accepted by genuine Windows paired M85 CI.\n"
      "Back up matching Bridge, DXVK and bridge.conf before ANY copying.\n"
      "Never partially mix this set with another version. Do NOT use VAC.\n"
      "Game test only after fully closing game and Bridge Hosts.\n"
      "Default game config=A. M74 per-Draw Host logs are disabled in this build. Change one complete bridge.conf from\n"
      "measurement/configs/: A, C, C-Shader-v5. Each requires restart.\n"
      "C-Shader-v5-evidence enables bounded M84/S3 and M85 provenance\n"
      "and should be for PATH AUDIT, not measured FPS/P99.\n"
      "For timed A/C/V5 keep diagnostic text and API Wait OFF; use the\n"
      "unchanged S4 PresentMon displayed-frame source. Preserve Host/Client\n"
      "logs plus PID, session GUID, Reset epochs and environment.\n"
      "Original synthesis CI is NOT L4D2 game performance evidence.\n"
      "If crash, missing graphics, new hang, severe regression or mixed\n"
      "build detected, stop and restore all components and original config.\n"
      "This package includes original S2 FR3 only. Independent S2 FR6\n"
      "ready build is DXVK 3.2.1; NEVER mix those binaries into this 2.6.1.\n"
    ).encode()
    a.out.mkdir(parents=True)
    for name,raw in sorted(contents.items()):
        target=a.out/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(raw)
    manifest={"schema":"ldb.m90.research.field.payload.v1",
      "ci_run":ACCEPTED_M88_CI,"accepted_source_commit":ACCEPTED_M88_HEAD,
      "source_m85_build_id":build["build_id"],
      "dxvk_261_sha256":DXVK_SHA,"source_c62_sha256":C62_SHA,
      "m79_source_manifest_sha256":M79_SHA,
      "profiles":["A","C","C-Shader-v5","C-Shader-v5-evidence"],
      "gameplay_validated":False,"performance_gain_confirmed":False,
      "s2":"FR3 matched (NOT FR6 3.2.1)",
      "source_receipt_sha256":sha(contents["measurement/M85-REAL-THREE-MODE-RECEIPT.json"]),
      "files":{path:sha(data) for path,data in sorted(contents.items())}}
    (a.out/"M90-FULL-PAYLOAD.json").write_text(
        json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    verify(a.out)
    zipped=a.out.with_suffix(".zip")
    with zipfile.ZipFile(zipped,"w",zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        for p in sorted(a.out.rglob("*")):
            if p.is_file():z.write(p,p.relative_to(a.out))
    digest=sha(zipped.read_bytes())
    zipped.with_suffix(".zip.sha256").write_text(digest+"  "+zipped.name+"\n",encoding="utf-8")
    print("M90_GENUINE_MATCHED_X86_X64_OFFICIAL_261_FIELD_CANDIDATE_READY_NOT_GAME_TESTED",
          digest,flush=True)
if __name__=="__main__":
    try:main()
    except (Reject,OSError,KeyError,ValueError) as exc:
        print(str(exc),file=sys.stderr);raise SystemExit(1)

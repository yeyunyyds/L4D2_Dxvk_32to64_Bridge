#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M91 validate original game ZIPs against the frozen, sanitized session index.

Original user archives remain local. Never upload raw source paths, stacks,
full text logs or WER files to GitHub. This tool emits only digest-checked
route/stability statistics and refuses cross-version A-vs-M90 claims.
"""
from __future__ import annotations
import argparse,hashlib,json,re,sys,zipfile
from pathlib import Path
class Invalid(ValueError): pass
def need(cond,why):
    if not cond:raise Invalid("M91 FAIL CLOSED: "+why)
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()
def extract_line(line,tag):
    marker=tag+b" "
    if marker not in line:return None
    match=re.search(re.escape(marker)+rb"(\{[^\r\n]+\})",line)
    need(bool(match),"malformed "+tag.decode("ascii")+" JSON")
    return json.loads(match.group(1))
def inspect_session(z,relative,index):
    # Streaming scan: the original old M86 C log contains ~1.1M hot
    # lines / ~89MB uncompressed. Do NOT allocate a giant list of lines.
    names={n for n in z.namelist() if n.startswith(relative)}
    required=[relative+x for x in ("bridge-host-x64.log","session-info.txt")]
    need(all(n in names for n in required),"missing original session files "+relative)
    tags={b"M75_ROUTE_SESSION":[],b"M78_PROFILE_SESSION":[]}
    hot=0;dxt1=0;shader=0;m80=None
    with z.open(relative+"bridge-host-x64.log") as src:
        for line in src:
            if b"M74_REAL_HOST_" in line and b"_V4_NONNULL_TEXTURE_DRAW_CONSUMED" in line:
                hot+=1
            if b"CreateTexture failed:" in line and b"format=0x31545844" in line and b"width=1 height=1" in line and b"hresult=0x8876086c" in line:
                dxt1+=1
            if b"M81_SHADER_CONFIG_SESSION source=bridge.conf enabled=" in line:
                shader+=1
                expect=b"enabled="+(b"1" if index["shader_v5"] else b"0")
                need(expect in line,"actual Shader v5 mode differs from field label")
            if b"M80_V5_SESSION " in line:
                need(m80 is None,"duplicate M80 v5 quiescent log")
                m80=line.decode("utf-8","replace")
            for tag in tags:
                obj=extract_line(line,tag)
                if obj is not None:tags[tag].append(obj)
    need(shader==1,"missing exactly one live Shader bridge.conf acknowledgement")
    need(all(len(v)==1 for v in tags.values()),"missing/duplicate Host M75/M78 session summary")
    m75=tags[b"M75_ROUTE_SESSION"][0];m78=tags[b"M78_PROFILE_SESSION"][0]
    sid=index["id"]
    need(m75.get("session_id")==sid and m78.get("session_id")==sid,
         "mixed Host session IDs")
    need(m75.get("host_pid")==index["host_pid"] and
         m78.get("host_pid")==index["host_pid"],"mixed Host PID")
    need(m78.get("config_profile")==index["profile"] and
         m78.get("requested_from_bridge_conf") is True,"wrong game-mode source")
    need([m75.get(k) for k in ("direct","native_scalar","generic_scalar",
                              "duplicate_uid_count","reset_count")]==
         [index[k] for k in ("direct_draws","native_scalar_draws",
                             "generic_scalar_draws","duplicate_uid_count","reset_count")],
         "draw counts, UID or Reset mismatch")
    need(m75.get("executed_draws")==sum(m75[k] for k in
         ("direct","native_scalar","generic_scalar")) and
         m75.get("reset_epochs")==[0,1],
         "invalid genuine game Draw/Reset arithmetic")
    need(hot==index["hotlog_m74_count"],"per-Draw logging count drift")
    need(dxt1==index["create_texture_dxt1_invalidcall_count"],
         "texture compatibility failure count drift")
    if index.get("m80_v5_direct_draws") is not None:
        need(m80 is not None,"actual Shader v5 receiver receipt absent")
        for field in ("direct_draws","constant_records"):
            target=index["m80_v5_"+field]
            need(re.search(r"\b"+field+r"="+str(target)+r"\b",m80) is not None,
                 "Shader v5 counter "+field+" changed")
    details=z.read(relative+"session-info.txt").decode("utf-8","replace")
    for role,pid,bits in (("client",index["client_pid"],"32"),
                          ("host-x64",index["host_pid"],"64")):
        need(re.search(r"role="+re.escape(role)+r" pid="+str(pid)+
             r" bits="+bits+r" build="+re.escape(index["build_id"]),details)
             is not None,"mismatched true x86/x64 Client/Host binary identity")
    except_name=relative+"exception-client.txt"
    need((except_name in names)==index["client_av_dump_present"],
         "unexpected/missing Client AV stack evidence")
    if except_name in names:
        err=z.read(except_name).decode("utf-8","replace")
        av=index["client_av"]
        for token in (av["exception_code"],"access_type="+av["access"],
                      "target_address="+av["fault_target"].replace("0x000","0x")):
            # Address text is 0x104b0 (zero pad not guaranteed).
            if token.startswith("target_address="):
                need(re.search(r"target_address=0x0*104b0\b",err) is not None,
                     "different fault address or access kind")
            else:need(token in err,"wrong original Client exception "+token)
        for frame in av["stack_contains"]:
            module,offset=frame.split("+",1)
            need(re.search(r"module="+re.escape(module)+r"\\b[^\\r\\n]*module_offset="+
                re.escape(offset)+r"\\b",err) is not None,
                 "missing expected module+offset in best-effort fault stack "+frame)
    return {"session_id":sid,"series":index["series"],"mode":index["profile"],
            "shader_v5":index["shader_v5"],"build_id":index["build_id"],
            "direct_draws":m75["direct"],"generic_scalar_draws":m75["generic_scalar"],
            "native_scalar_draws":m75["native_scalar"],
            "reset_count":m75["reset_count"],"duplicate_uid_count":m75["duplicate_uid_count"],
            "old_m74_draw_log_lines":hot,
            "one_by_one_dxt1_invalidcalls":dxt1,
            "client_exception_dump_present":except_name in names,
            "fps_user_approximate":index.get("fps"),
            "presentmon_p99_ms":None}
def audit(index,archivedir):
    need(index.get("schema")=="ldb.ipc3.m91.field-evidence.v1",
         "wrong source index schema")
    cases=index.get("sessions",[])
    need(len(cases)==6 and len({x["id"] for x in cases})==6,
         "incomplete six-session original pilot evidence")
    mapped={}
    for sample in cases:mapped.setdefault(sample["archive"],[]).append(sample)
    data=[]
    for name,subset in mapped.items():
        path=archivedir/name
        need(path.is_file(),"original field archive missing "+name)
        actual=sha(path)
        need(all(s["archive_sha256"]==actual for s in subset),
             "original archive SHA256 differs "+name)
        with zipfile.ZipFile(path) as z:
            for sample in subset:
                direct=[n for n in z.namelist() if n.endswith("session-info.txt")]
                valid=[n[:-len("session-info.txt")] for n in direct]
                relatives=[p for p in valid if p=="" or p.strip("/")==sample["id"]]
                need(len(relatives)==1,"original ZIP session directory missing/mixed")
                data.append(inspect_session(z,relatives[0],sample))
    a=[x for x in data if x["profile"]=="A"]
    m90=[x for x in data if x["series"]=="M90"]
    need(len(a)==2 and all(x["series"]=="M86" for x in a),
         "M90 A matched game baseline was falsely inferred")
    need(len(m90)==2 and {x["shader_v5"] for x in m90}=={False,True},
         "M90 real C/v5 evidence incomplete")
    need(len({x["build_id"] for x in m90})==1 and
         a[0]["build_id"]!=m90[0]["build_id"],
         "M86 A cannot be a matched M90 native baseline")
    return {"schema":"ldb.m91.local-upload-attestation.v1","sessions":data,
       "archived_zip_count":len(mapped),"original_game_sessions":len(data),
       "only_unchanged_source_logs_processed":True,
       "original_A_equals_M90_build":False,
       "A_C_v5_true_matched_user_fps":False,
       "presentmon_displayed_p99_ms":None,
       "flashlight_performance_gain_proven":False,
       "m90_c_vs_v5_sampled_one_shot_only":True,
       "s4_measurement_admissibility":"insufficient_original_displayed_frames_and_scene_boundaries",
       "original_stability_risks":index.get("risks",[])}
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--index",type=Path,required=True)
    ap.add_argument("--archive-dir",type=Path,required=True)
    ap.add_argument("--out",type=Path)
    a=ap.parse_args()
    try:
        result=audit(json.loads(a.index.read_text(encoding="utf-8")),a.archive_dir)
    except (Invalid,OSError,zipfile.BadZipFile,KeyError,ValueError) as err:
        print(str(err),file=sys.stderr);raise SystemExit(1)
    out=json.dumps(result,indent=2,ensure_ascii=False)+"\n"
    if a.out:a.out.write_text(out,encoding="utf-8")
    else:print(out)
    print("M91_ALL_ORIGINAL_SIX_GAME_SESSIONS_PROVENANCE_AND_STABILITY_PARSING_PASS",
          file=sys.stderr)
if __name__=="__main__":main()

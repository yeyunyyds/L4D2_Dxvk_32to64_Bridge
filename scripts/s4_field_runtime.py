#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 field module: one directly drop-in, source-locked measurement entrypoint.

No gameplay launch. No Host/Client/DXVK hooks. The installed original game
binary, config, and M79 collector remain unchanged. All reviews are file-only.
"""
import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path
import subprocess
import sys
import zipfile

import m75_host_attest
import m75_presentmon_import
import m75_review
import s4_m79_wer_archive_triage as m79

MODULE_SCHEMA="ldb.s4.field-module.v1"
REPORT_SCHEMA="ldb.s4.field-postgame.v1"
HERE=Path(__file__).resolve().parent

class InvalidFieldModule(ValueError):
    pass

def demand(ok,reason):
    if not ok:raise InvalidFieldModule(reason)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def jbytes(obj):
    return (json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode("utf-8")

def verify_module(root=HERE):
    root=Path(root)
    path=root/"S4-MODULE.json"
    demand(path.is_file(),"missing original S4 module file list")
    rec=json.loads(path.read_text(encoding="utf-8"))
    demand(rec.get("schema")==MODULE_SCHEMA,"wrong S4 module version")
    entries=rec.get("file_sha256")
    demand(isinstance(entries,dict) and entries and
           "run.py" in entries,"missing source-locked S4 scripts")
    actual={p.relative_to(root).as_posix() for p in root.iterdir()
            if p.is_file() and p.name!="S4-MODULE.json"}
    demand(actual==set(entries),"unexpected/missing S4 module source file")
    for name,want in entries.items():
        demand("/" not in name and "\\" not in name and ".." not in name
               and len(want)==64 and all(c in "0123456789abcdef" for c in want),
               "unsafe/invalid module path or SHA")
        src=root/name
        demand(src.is_file() and digest(src.read_bytes())==want,
               "original S4 module source SHA mismatch: "+name)
    return {"module_schema":rec["schema"],"module_sha256":digest(path.read_bytes()),
            "source_sha":rec.get("source_sha"),
            "contents_checked":len(entries),
            "module_source_valid":True,
            "original_runtime_unchanged":True,
            "gameplay_validated":False}

def inspect_m79_archive(src):
    file=Path(src)
    demand(file.is_file() and file.stat().st_size<=300_000_000,
           "original M79 source archive missing/oversized")
    result=m79.parse_original_m79_archive(file.read_bytes())
    result.pop("_logs",None)
    return result

def postgame(field_zip,out,wer=None,original_presentmon=None,
             scenes=None,game_pid=None,swapchain=None,
             event_xml=None,local_log_date=None,utc_offset_minutes=None):
    verify_module()
    src=Path(field_zip)
    demand(src.is_file() and 0<src.stat().st_size<=300_000_000,
           "missing actual original M79 field source ZIP")
    output=Path(out)
    demand(not output.exists(),"refuse to overwrite original S4 diagnosis")
    demand((original_presentmon is None and scenes is None and game_pid is None)
           or (original_presentmon is not None and scenes is not None
               and type(game_pid) is int and game_pid>0),
           "displayed-frame evidence requires original CSV, exact scene markers, real game PID")
    demand(event_xml is None or wer is not None,
           "Windows Event Viewer XML requires the original WER report")
    data=src.read_bytes()
    inspected=m79.parse_original_m79_archive(data)
    route=None
    candidate_host_logs=[(k,raw) for k,raw in inspected.get("_logs",[])
                         if "host" in k.lower() and
                         m79.RECEIPTS["m75"].search(raw)]
    if inspected["single_unambiguous_host_session"] and len(candidate_host_logs)==1:
        text=candidate_host_logs[0][1].decode("utf-8","replace")
        # True M75 receipt source, not operator intent; text logging prohibits
        # physical performance claims. Missing graceful M75 is unknown.
        r=m75_host_attest.parse_raw_log(text)
        route={"session_id":r["session_id"],"host_pid":r["host_pid"],
               "executed_draws":r["executed_draws"],
               "direct":r["direct"],"native_scalar":r["native_scalar"],
               "generic_scalar":r["generic_scalar"],
               "reset_epochs":r["reset_epochs"],
               "sha256":digest(candidate_host_logs[0][1]),
               "per_draw_text_proof_in_source_log":bool(
                   re.search(r"\bM73_(?:SCALAR_ROUTE|DIRECT_ROUTE)_",text))}
    inspected.pop("_logs",None)
    outputs={}
    wer_result=None
    if wer is not None:
        w=Path(wer)
        demand(w.is_file() and w.stat().st_size<3_000_000,
               "original Windows WER missing/oversized")
        xml=Path(event_xml).read_bytes() if event_xml is not None else None
        wer_result=m79.triage(w.read_bytes(),data,xml,
                             local_log_date,utc_offset_minutes)
        outputs["s4-wer-review.json"]=jbytes(wer_result)
    display_result=None
    metadata={
        "schema":REPORT_SCHEMA,
        "original_field_zip_sha256":digest(data),
        "original_WER_sha256":digest(Path(wer).read_bytes()) if wer else None,
        "original_field_archive":inspected,
        "independent_raw_host_receipt":route,
        "apphang_classification":wer_result["WER"]["windows_classification"]
            if wer_result else None,
        "display_provenance":None,
        "client_hung_thread_stack_available":False,
        "gameplay_p99_or_fps_claim_admissible":False,
        "receiver_v3_vs_v4_distinguished_in_game":False,
        "runtime_DLLs_and_bridge_conf_untouched":True,
        "limitations":[
            "M79 source collector may include multiple Host sessions",
            "Original WER metadata cannot reveal the blocked Client thread",
            "Only an original displayed-frame CSV can support P99 measurement",
            "M75 Direct count cannot distinguish actual v3 versus v4 execution",
        ],
    }
    output.parent.mkdir(parents=True,exist_ok=True)
    # Review output is atomic. An invalid original CSV, Host receipt
    # or WER never leaves a misleading half-finished evidence folder.
    with tempfile.TemporaryDirectory(prefix=".s4-field-stage-",
                                     dir=str(output.parent)) as scratch:
        staged=Path(scratch)/"evidence"
        staged.mkdir()
        if original_presentmon is not None:
            display_result=m75_presentmon_import.convert(
                original_presentmon,scenes,staged/"s4-displayed-frames.csv",
                staged/"s4-original-display-provenance.json",game_pid,
                swapchain=swapchain)
            metadata["display_provenance"]=display_result
        outputs["s4-source-review.json"]=jbytes(metadata)
        for name,value in outputs.items():
            (staged/name).write_bytes(value)
        demand(not output.exists(),"refuse output created concurrently")
        staged.rename(output)
    print("S4_FIELD_POSTGAME_ORIGINAL_RAW_EVIDENCE_ARCHIVED",
          "host_route="+("attested" if route else "unavailable"),
          "wer="+("parsed" if wer_result else "not_provided"),
          "display="+("imported" if display_result else "not_provided"),
          "actual_FPS_claim=false")
    return metadata

def review_many(manifest,out_json,out_md):
    verify_module()
    target=Path(manifest)
    demand(target.is_file(),"missing original multi-session M75 manifest")
    for out in (out_json,out_md):
        demand(not Path(out).exists(),"refuse overwrite M75 review")
    obj=json.loads(target.read_text(encoding="utf-8"))
    result=m75_review.analyze(obj,target.parent)
    Path(out_json).parent.mkdir(parents=True,exist_ok=True)
    Path(out_md).parent.mkdir(parents=True,exist_ok=True)
    Path(out_json).write_bytes(jbytes(result))
    Path(out_md).write_text(m75_review.one_page(result),encoding="utf-8")
    print("S4_M75_ORIGINAL_GAME_DISPLAYED_FRAME_REVIEW",
          result["verdict"],"pairs="+str(result["pair_count"]))
    return result

def capture_m79(args):
    verify_module()
    parent=HERE.parent
    collector=parent/"m79_collect_field.py"
    demand(collector.is_file(),
           "M79 native collector missing from adjacent measurement folder")
    argv=[sys.executable,str(collector),"--game-root",str(args.game_root),
          "--mode",args.mode,"--out",str(args.out),
          "--minutes",str(args.minutes)]
    if args.presentmon:argv+=["--presentmon",str(args.presentmon)]
    # Preserve original collector's no-overwrite, original SHA,
    # one-game-session ZIP behavior; no launcher or new process hooks.
    return subprocess.run(argv,check=True).returncode

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("verify")
    c=sub.add_parser("capture")
    c.add_argument("--game-root",type=Path,required=True)
    c.add_argument("--mode",choices=("A","B","C","OFF"),required=True)
    c.add_argument("--out",type=Path,required=True)
    c.add_argument("--minutes",type=int,default=90)
    c.add_argument("--presentmon",type=Path)
    q=sub.add_parser("postgame")
    q.add_argument("--field-zip",type=Path,required=True)
    q.add_argument("--out",type=Path,required=True)
    q.add_argument("--wer",type=Path)
    q.add_argument("--event-xml",type=Path)
    q.add_argument("--original-presentmon",type=Path)
    q.add_argument("--scenes",type=Path)
    q.add_argument("--game-pid",type=int)
    q.add_argument("--swapchain")
    q.add_argument("--local-log-date")
    q.add_argument("--utc-offset-minutes",type=int)
    r=sub.add_parser("review-ab")
    r.add_argument("--manifest",type=Path,required=True)
    r.add_argument("--out-json",type=Path,required=True)
    r.add_argument("--out-md",type=Path,required=True)
    args=p.parse_args()
    try:
        if args.action=="verify":print(json.dumps(verify_module(),indent=2))
        elif args.action=="capture":capture_m79(args)
        elif args.action=="postgame":
            postgame(args.field_zip,args.out,args.wer,args.original_presentmon,
                     args.scenes,args.game_pid,args.swapchain,args.event_xml,
                     args.local_log_date,args.utc_offset_minutes)
        else:review_many(args.manifest,args.out_json,args.out_md)
    except (ValueError,OSError,zipfile.BadZipFile,subprocess.CalledProcessError) as e:
        p.exit(2,"S4 FIELD FAIL CLOSED: "+str(e)+"\n")

if __name__=="__main__":main()

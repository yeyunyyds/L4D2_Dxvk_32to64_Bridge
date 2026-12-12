#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M79: collect one actual L4D2 gameplay session after the game is closed.

Preserves raw logs and optionally an original PresentMon CSV. Never starts
or modifies L4D2, Host, config, Vulkan, or performance telemetry.
"""
import argparse
from datetime import datetime,timezone,timedelta
import hashlib,json,re,zipfile
from pathlib import Path

ALLOWED={".log",".txt",".json",".csv"}
MAX_FILE=64*1024*1024
MAX_TOTAL=256*1024*1024
MAX_FILES=120
DIRS=("L4D2BridgeLogs","bin/L4D2BridgeLogs",
      "bin/.l4d2bridge/L4D2BridgeLogs",
      "bin/.l4d2bridge")
PROFILE_RE=re.compile(rb'M78_PROFILE_SESSION (\{[^\r\n]+\})')
ROUTE_RE=re.compile(rb'M75_ROUTE_SESSION (\{[^\r\n]+\})')
S3_RE=re.compile(rb'M78_S3_DXVK_SESSION (\{[^\r\n]+\})')

def sha(data):return hashlib.sha256(data).hexdigest()

def inspect(data):
    out={}
    for key,exp in (("profile",PROFILE_RE),("route",ROUTE_RE),("s3",S3_RE)):
        values=[]
        for raw in exp.findall(data):
            try:
                item=json.loads(raw)
                if isinstance(item,dict):values.append(item)
            except (ValueError,UnicodeDecodeError): pass
        out[key]=values[-1:] if values else []
        out[key+"_receipt_count"]=len(values)
    return out

def capture(game_root, mode, dest, minutes, presentmon=None):
    root=Path(game_root).expanduser().resolve()
    if not (root/"left4dead2.exe").is_file():
        raise ValueError("not a genuine L4D2 game root")
    if mode not in ("A","B","C","OFF"):
        raise ValueError("expected A, B, C or OFF profile")
    out=Path(dest).expanduser().resolve()
    if out.exists():raise ValueError("refuse overwrite of an existing session")
    if out.suffix.lower()!=".zip":raise ValueError("output must be .zip")
    cutoff=datetime.now(timezone.utc)-timedelta(minutes=minutes)
    files={}
    for folder in DIRS:
        base=root/folder
        if not base.is_dir():continue
        for p in base.rglob("*"):
            if not p.is_file() or p.is_symlink() or p.suffix.lower() not in ALLOWED:
                continue
            if datetime.fromtimestamp(p.stat().st_mtime,timezone.utc)<cutoff:continue
            if p.stat().st_size>MAX_FILE:continue
            key="game/"+p.relative_to(root).as_posix()
            if key not in files:files[key]=p
    for base in (root,root/"bin"):
        if not base.is_dir():continue
        for p in base.glob("*.log"):
            if p.is_file() and not p.is_symlink() and p.stat().st_size<=MAX_FILE:
                if datetime.fromtimestamp(p.stat().st_mtime,timezone.utc)>=cutoff:
                    files["game/"+p.relative_to(root).as_posix()]=p
    if presentmon:
        p=Path(presentmon).expanduser().resolve()
        if not p.is_file() or p.suffix.lower()!=".csv":raise ValueError("PresentMon must be original CSV")
        if p.stat().st_size>MAX_FILE:raise ValueError("PresentMon CSV too large")
        files["measurement/presentmon-original.csv"]=p
    if not files:raise ValueError("no recent source logs; game may not have created files")
    if len(files)>MAX_FILES or sum(p.stat().st_size for p in files.values())>MAX_TOTAL:
        raise ValueError("too many log files; narrow --minutes to a single session")
    rows=[]
    receipts=[]
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for key,p in sorted(files.items()):
            data=p.read_bytes()
            z.writestr(key,data)
            rows.append({"path":key,"size":len(data),"sha256":sha(data)})
            if key.lower().endswith(".log"):
                record=inspect(data)
                if any(record[k+"_receipt_count"] for k in ("profile","route","s3")):
                    receipts.append({"source":key,"receipts":record})
        manifest={
          "schema":"ldb.m79.single-game-field.v1",
          "mode_declared_by_operator":mode,
          "collected_utc":datetime.now(timezone.utc).isoformat(),
          "lookback_minutes":minutes,
          "files":rows,
          "host_receipts_from_raw_logs":receipts,
          "original_presentmon_supplied":presentmon is not None,
          "actual_display_p99":None,
          "no_fps_or_route_claim_without_independent_parse":True,
        }
        z.writestr("measurement/M79-SOURCE-MANIFEST.json",
                   json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    print("M79_SINGLE_SESSION_EVIDENCE_ARCHIVED",out,"files",len(files),
          "presentmon",bool(presentmon))
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game-root",type=Path,required=True)
    p.add_argument("--mode",required=True,choices=("A","B","C","OFF"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--minutes",type=int,default=90)
    p.add_argument("--presentmon",type=Path)
    a=p.parse_args()
    if not 1<=a.minutes<=1440:raise ValueError("--minutes range 1..1440")
    capture(a.game_root,a.mode,a.out,a.minutes,a.presentmon)
if __name__=="__main__":main()

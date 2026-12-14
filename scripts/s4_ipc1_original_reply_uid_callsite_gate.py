#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed static inspection of IPC1 original waitForCommand UID callsites.
Original NVIDIA Bridge_Any bypasses verifyUID. Does not replace dynamic proof.
"""
import argparse,json,re
from pathlib import Path
SCHEMA="ldb.s4.ipc1.original-wait-uid-callsite-v1"
PATTERN=re.compile(r"\b(?:DeviceBridge|ModuleBridge|Bridge<[^;\n]*?>)::waitForCommand\s*\(|\bwaitForCommand\s*\(")
def args_at(text,pos):
 opening=text.find("(",pos)
 if opening<0:raise ValueError("missing open paren")
 depth=0;args=[];start=opening+1;quote=None;escape=False
 for i in range(opening,len(text)):
  ch=text[i]
  if quote:
   if escape:escape=False
   elif ch=="\\":escape=True
   elif ch==quote:quote=None
  elif ch in ('"',"'"):quote=ch
  elif ch=="(":depth+=1
  elif ch==")":
   depth-=1
   if depth==0:
    args.append(text[start:i].strip())
    return args
  elif ch=="," and depth==1:
   args.append(text[start:i].strip());start=i+1
 raise ValueError("unclosed waitForCommand")
def scan(root):
 rows=[];unsafe=[];ambiguous=[]
 for p in sorted((root/"bridge/src").rglob("*")):
  if not p.is_file() or p.suffix not in (".cpp",".h"):continue
  # The original transport function DEFINITIONS are not callsites.
  if p.name in ("util_bridgecommand.cpp","util_bridgecommand.h"):continue
  txt=p.read_text(encoding="utf8",errors="replace")
  for m in PATTERN.finditer(txt):
   # Strip obvious preprocessor definition and comment-only match.
   line=txt[txt.rfind("\n",0,m.start())+1:m.start()]
   if line.lstrip().startswith(("//","*","#")):continue
   a=args_at(txt,m.start())
   name=p.relative_to(root).as_posix()
   row={"path":name,"line":txt.count("\n",0,m.start())+1,
        "arg_count":len(a),"command":a[0] if a else None,
        "verify_uid_argument":a[3] if len(a)>=4 else None,
        "uid_supplied":len(a)>=5}
   rows.append(row)
   if not a or "Bridge_Any" in a[0]:
    # If ANY is used, even verifyUID=true is unsafe if treated as
    # authenticated ACK. Forbid ANY entirely in source callsites that
    # could be transformed into positive command authentication.
    unsafe.append(row)
   elif len(a)<5 or a[3] not in ("true","false"):
    ambiguous.append(row)
 return {"schema":SCHEMA,"callsites":rows,"unsafe_bridge_any":unsafe,
  "ambiguous_verification":ambiguous,
  "no_any_callsite_observed":not unsafe,
  "all_callsite_uid_arguments_static":not ambiguous,
  "original_reverse_response_uid_authenticated_in_live_s2_bridge":False,
  "s2_full_handshake_proven":False,
  "fps_or_player_ready":False,
  "status":"STATIC_NO_ANY_BYPASS_FOUND" if rows and not unsafe and not ambiguous
   else "STATIC_UID_AUTHENTICATION_REVIEW_REQUIRED"}
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--prepared-source",required=True,type=Path)
 p.add_argument("--out",required=True,type=Path)
 x=p.parse_args()
 try:report=scan(x.prepared_source);rc=0 if report["status"]=="STATIC_NO_ANY_BYPASS_FOUND" else 2
 except (OSError,ValueError) as e:
  report={"schema":SCHEMA,"status":"FAIL_CLOSED","reason":str(e),
          "s2_full_handshake_proven":False,"fps_or_player_ready":False};rc=2
 x.out.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n",encoding="utf8")
 print(report["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

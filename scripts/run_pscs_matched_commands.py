#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Same executable and semantic stream; compare real production Command to fixed candidate."""
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import uuid
ROOT=Path(__file__).resolve().parents[1]
BIN=ROOT/"work/ipc-full-native"
OUT=ROOT/"work/pscs-matched"
VARIANTS=("production","fixed-lock","fixed-spsc")
COUNT=200003
def sample(v,mode,batch,i):
    common=[str(uuid.uuid4()),v,mode,str(COUNT),str(batch)]
    row=dict(variant=v,mode=mode,batch=batch,iteration=i,valid=False)
    children=[];logs=[]
    try:
        for role in ("host64","client32"):
            children.append(subprocess.Popen([str(BIN/f"transport-{role}.exe"),*common],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        for p in children:logs.append(p.communicate(timeout=40)[0])
        if any(p.returncode for p in children):raise RuntimeError("child failure")
        ms=[json.loads(line)for log in logs for line in log.splitlines()if line.startswith("{")]
        if len(ms)!=2 or {m["role"]for m in ms}!={"host","client"}:raise RuntimeError("missing metrics")
        if any(m["count"]!=COUNT or m["bits"]!=(32 if m["role"]=="client"else 64)for m in ms):
            raise RuntimeError("role/architecture/count")
        row.update(valid=True,metrics={m["role"]:m for m in ms})
    except (RuntimeError,OSError,ValueError,subprocess.TimeoutExpired)as e:row.update(error=str(e),logs=logs)
    finally:
        for p in children:
            if p.poll()is None:p.kill()
            p.wait(timeout=5)
    return row
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=dict(machine=platform.platform(),count=COUNT,warmup_commands=8192,
        production_transport=True,production_gameplay=False,single_producer=True,rows=[],
        hashes={n:hashlib.sha256((BIN/n).read_bytes()).hexdigest()for n in
          ("transport-client32.exe","transport-host64.exe","matched-source-manifest.json")})
    summary=[]
    for mode in ("state","mixed"):
        for batch in (1,8,32):
            group=[]
            for i in range(-1,7):
                order=VARIANTS[i%len(VARIANTS):]+VARIANTS[:i%len(VARIANTS)]
                if i%2:order=order[::-1]
                for v in order:
                    row=sample(v,mode,batch,i);group.append(row);data["rows"].append(row)
                    (OUT/"raw.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
                    if not row["valid"]:raise RuntimeError(row)
            item=dict(mode=mode,batch=batch,variants={},paired_speedup={})
            paired={}
            for v in VARIANTS:
                rows=[r for r in group if r["variant"]==v and r["iteration"]>=0]
                item["variants"][v]={role+"_"+key:statistics.median(r["metrics"][role][key]/COUNT for r in rows)
                    for role in ("client","host")for key in ("submit_ns","complete_ns","cycles")}
                paired[v]={r["iteration"]:r["metrics"]["client"]["complete_ns"]for r in rows}
            for v in VARIANTS[1:]:
                item["paired_speedup"][v]=statistics.median(paired["production"][i]/paired[v][i]for i in paired[v])
            summary.append(item)
            (OUT/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
            print(json.dumps(item),flush=True)
    print(f"PSCS_MATCHED_PASS {len(data['rows'])} samples; scalar transport only")
if __name__=="__main__":main()

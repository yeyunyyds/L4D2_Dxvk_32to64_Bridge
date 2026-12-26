#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare actual production fixture binaries before and after bulk overlay."""
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import uuid

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/pscs-bulk"
COUNT=200003
VARIANTS={"production":OUT/"baseline","bulk":OUT/"candidate"}
def sample(variant,mode,batch,i):
    folder=VARIANTS[variant]
    args=[str(uuid.uuid4()),"production",mode,str(COUNT),str(batch)]
    row=dict(variant=variant,mode=mode,batch=batch,iteration=i,valid=False)
    children=[];logs=[]
    try:
        for role in ("host64","client32"):
            children.append(subprocess.Popen([str(folder/f"transport-{role}.exe"),*args],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        for child in children:logs.append(child.communicate(timeout=40)[0])
        if any(c.returncode for c in children):raise RuntimeError("nonzero exit")
        ms=[json.loads(line)for log in logs for line in log.splitlines()if line.startswith("{")]
        if len(ms)!=2 or {m["role"]for m in ms}!={"host","client"}:raise RuntimeError("missing metrics")
        for m in ms:
            if m["bits"]!=(32 if m["role"]=="client"else 64)or m["count"]!=COUNT:
                raise RuntimeError("architecture/count")
        row.update(valid=True,metrics={m["role"]:m for m in ms})
    except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired)as e:
        row.update(error=str(e),logs=logs)
    finally:
        for c in children:
            if c.poll()is None:c.kill()
            c.wait(timeout=5)
    return row

def main():
    result=dict(count=COUNT,rows=[],hashes={v:{p.name:hashlib.sha256(p.read_bytes()).hexdigest()
        for p in f.glob("*.exe")}for v,f in VARIANTS.items()})
    summaries=[]
    for mode in ("state","mixed"):
        for batch in (1,8,32):
            group=[]
            for i in range(-1,9):
                for variant in (tuple(VARIANTS)if i%2==0 else tuple(reversed(VARIANTS))):
                    row=sample(variant,mode,batch,i)
                    group.append(row);result["rows"].append(row)
                    (OUT/"raw.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
                    if not row["valid"]:raise RuntimeError(row)
            item=dict(mode=mode,batch=batch,variants={})
            paired={}
            for v in VARIANTS:
                rows=[r for r in group if r["variant"]==v and r["iteration"]>=0]
                item["variants"][v]={role+"_"+key:statistics.median(r["metrics"][role][key]/COUNT for r in rows)
                  for role in ("client","host")for key in ("submit_ns","complete_ns","cycles")}
                paired[v]={r["iteration"]:r["metrics"]["client"]["complete_ns"]for r in rows}
            item["paired_speedup"]=statistics.median(paired["production"][i]/paired["bulk"][i]for i in paired["bulk"])
            summaries.append(item)
            (OUT/"summary.json").write_text(json.dumps(summaries,indent=2),encoding="utf-8")
            print(json.dumps(item),flush=True)
    print(f"PSCS_BULK_PASS {len(result['rows'])} samples; same protocol and Command lifetime")
if __name__=="__main__":main()

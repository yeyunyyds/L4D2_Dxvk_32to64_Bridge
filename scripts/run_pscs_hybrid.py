#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import argparse
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import uuid

CONFIGS=(("single",1),("mutex",1),("atomic",1),("mutex",2),("atomic",2),("mutex",4),("atomic",4))
PER=25001

def sample(a,gate,threads,batch,workload,i):
    common=[str(uuid.uuid4()),gate,str(threads),str(PER),str(batch),workload]
    row=dict(gate=gate,threads=threads,batch=batch,workload=workload,iteration=i,valid=False)
    children=[];logs=[]
    try:
        for role,exe in (("host",a.host),("client",a.client)):
            children.append(subprocess.Popen([str(exe.resolve()),role,*common],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        for p in children:logs.append(p.communicate(timeout=35)[0])
        if any(p.returncode for p in children):raise RuntimeError("child failure")
        ms=[json.loads(line)for log in logs for line in log.splitlines()if line.startswith("{")]
        if len(ms)!=2 or {m["role"]for m in ms}!={"host","client"}:raise RuntimeError("metrics missing")
        wanted_rpc=sum(i%127==126 for i in range(PER))*threads if workload=="mixed"else 0
        wanted_upload=sum(i%127!=126 and i%31==30 for i in range(PER))*threads if workload=="mixed"else 0
        for m in ms:
            bits=32 if platform.system()=="Windows"and m["role"]=="client"else 64
            if (m["bits"],m["count"],m["uploads"],m["rpcs"])!=(bits,threads*PER,wanted_upload,wanted_rpc):
                raise RuntimeError("workload or architecture mismatch")
        if ms[0]["mapping_bytes"]!=ms[1]["mapping_bytes"]:raise RuntimeError("mapping mismatch")
        row.update(valid=True,metrics={m["role"]:m for m in ms})
    except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired)as e:row.update(error=str(e),logs=logs)
    finally:
        for p in children:
            if p.poll()is None:p.kill()
            p.wait(timeout=5)
    return row

def main():
    p=argparse.ArgumentParser()
    for key in ("client","host","out"):p.add_argument("--"+key,required=True,type=Path)
    p.add_argument("--rounds",type=int,default=3)
    a=p.parse_args()
    if a.rounds<1:p.error("rounds")
    a.out.mkdir(parents=True,exist_ok=True)
    data=dict(machine=platform.platform(),production_comparison=False,rows=[],
        hashes={k:hashlib.sha256(v.read_bytes()).hexdigest()for k,v in (("client",a.client),("host",a.host))})
    summary=[]
    for workload in ("scalar","mixed"):
        for batch in (1,8,32):
            group=[]
            for i in range(-1,a.rounds):
                order=CONFIGS[i%len(CONFIGS):]+CONFIGS[:i%len(CONFIGS)]
                if i%2:order=order[::-1]
                for gate,threads in order:
                    row=sample(a,gate,threads,batch,workload,i);group.append(row);data["rows"].append(row)
                    (a.out/"raw.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
                    if not row["valid"]:raise RuntimeError(row)
            item=dict(workload=workload,batch=batch,variants={})
            for gate,threads in CONFIGS:
                rows=[r for r in group if r["gate"]==gate and r["threads"]==threads and r["iteration"]>=0]
                item["variants"][f"{gate}-{threads}"]={
                    role+"_"+key:statistics.median(r["metrics"][role][key]/(threads*PER)for r in rows)
                    for role in ("client","host")for key in ("wall_ns","cpu_ns")}
                item["variants"][f"{gate}-{threads}"]["mapping_bytes"]=rows[0]["metrics"]["client"]["mapping_bytes"]
            summary.append(item)
            (a.out/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
            print(json.dumps(item),flush=True)
    print(f"PSCS_HYBRID_PASS {len(data['rows'])} samples; standalone ordered hybrid")
if __name__=="__main__":main()

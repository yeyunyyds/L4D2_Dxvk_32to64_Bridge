#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Counterbalanced bounded production-pool experiment; no game or backend."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import uuid

MODES=("direct","serial","parallel2","parallel4")
# Immediate descriptor publication is production policy; batch=8 is explicitly
# a hypothetical alternative, not the current production baseline.
SCENARIOS=[(size,mib,window,batch) for size in (512,65536,524288)
           for mib in (2,16) for window in (8,32) for batch in (1,8)]

def sample(a, mode, size, mib, window, batch, iteration):
    count=max(128,min(8193,134217728//size+1))
    args=[str(uuid.uuid4()),mode,str(count),str(size),str(mib),str(window),str(batch)]
    row=dict(mode=mode,size=size,mib=mib,window=window,batch=batch,count=count,iteration=iteration,valid=False)
    children=[];logs=[]
    try:
        for role,exe in (("host",a.host),("client",a.client)):
            children.append(subprocess.Popen([str(exe.resolve()),role,*args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        for p in children:logs.append(p.communicate(timeout=30)[0])
        if any(p.returncode for p in children):raise RuntimeError("child failure")
        metrics=[json.loads(line) for log in logs for line in log.splitlines() if line.startswith("{")]
        if len(metrics)!=2 or {m["role"] for m in metrics}!={"host","client"}:raise RuntimeError("metrics missing")
        for m in metrics:
            bits=32 if platform.system()=="Windows" and m["role"]=="client" else 64
            if m["bits"]!=bits or m["count"]!=count or m["bytes"]!=size:raise RuntimeError("fixture mismatch")
            if m["role"]=="host" and m["group_items"]!=count:raise RuntimeError("retirement mismatch")
        if metrics[0]["mapping_bytes"]!=metrics[1]["mapping_bytes"]:raise RuntimeError("mapping mismatch")
        row.update(valid=True,metrics=metrics)
    except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired) as e:
        row.update(error=str(e),logs=logs)
    finally:
        for p in children:
            if p.poll() is None:p.kill()
            p.wait(timeout=5)
    return row

def main():
    p=argparse.ArgumentParser()
    for key in ("client","host","out"):p.add_argument("--"+key,required=True,type=Path)
    p.add_argument("--rounds",type=int,default=3)
    a=p.parse_args()
    if a.rounds<1:p.error("rounds must be positive")
    a.out.mkdir(parents=True,exist_ok=True)
    data=dict(machine=platform.platform(),cpu_count=os.cpu_count(),production_pool=True,
        production_command_path=False,rows=[],
        binaries={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in (("client",a.client),("host",a.host))})
    def save(): (a.out/"raw.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    summary=[]
    for size,mib,window,batch in SCENARIOS:
        group=[]
        for i in range(-1,a.rounds):
            order=MODES[i%4:]+MODES[:i%4]
            if i%2:order=order[::-1]
            for mode in order:
                row=sample(a,mode,size,mib,window,batch,i)
                data["rows"].append(row);group.append(row);save()
                if not row["valid"]:raise RuntimeError(row)
        item=dict(size=size,mib=mib,window=window,batch=batch,variants={})
        for mode in MODES:
            rows=[r for r in group if r["iteration"]>=0 and r["mode"]==mode]
            def get(r,role,field):return next(m[field] for m in r["metrics"] if m["role"]==role)
            item["variants"][mode]={
                "client_complete_ns_per_upload":statistics.median(get(r,"client","complete_ns")/r["count"] for r in rows),
                "client_alloc_wait_ns_per_upload":statistics.median(get(r,"client","alloc_wait_ns")/r["count"] for r in rows),
                "host_process_cpu_ns_per_upload":statistics.median(get(r,"host","process_cpu_ns")/r["count"] for r in rows),
                "host_prep_ns_per_upload":statistics.median(get(r,"host","prep_ns")/r["count"] for r in rows),
                "host_mean_group":statistics.median(get(r,"host","group_items")/get(r,"host","groups") for r in rows),
                "mapping_bytes":get(rows[0],"client","mapping_bytes"),
                "host_staging_bytes":get(rows[0],"host","host_staging_bytes")}
        summary.append(item)
        (a.out/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print(json.dumps(item),flush=True)
    print(f"PSCS_UPLOAD_PASS {len(data['rows'])} samples")
if __name__=="__main__":main()

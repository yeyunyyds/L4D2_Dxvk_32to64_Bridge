#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Identical direct-consumption paired workload, only allocator differs."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import statistics
from types import SimpleNamespace
from run_pscs_upload_pipeline import sample

def main():
    p=argparse.ArgumentParser()
    for key in ("old-client","old-host","new-client","new-host","out"):
        p.add_argument("--"+key,required=True,type=Path)
    p.add_argument("--rounds",type=int,default=5)
    a=p.parse_args()
    if a.rounds<1:p.error("rounds")
    a.out.mkdir(parents=True,exist_ok=True)
    variants={"production":SimpleNamespace(client=a.old_client,host=a.old_host),
              "spans":SimpleNamespace(client=a.new_client,host=a.new_host)}
    data=dict(machine=platform.platform(),rows=[],same_production_pool_wire_layout=True,
        binary_hashes={v:{role:hashlib.sha256(getattr(x,role).read_bytes()).hexdigest()
                          for role in ("client","host")}for v,x in variants.items()})
    summary=[]
    for size in (512,65536,524288):
        for mib in (2,16,32):
            for window in (8,32):
                group=[]
                for i in range(-1,a.rounds):
                    order=tuple(variants) if i%2==0 else tuple(reversed(variants))
                    for v in order:
                        row=sample(variants[v],"direct",size,mib,window,1,i)
                        row["variant"]=v;group.append(row);data["rows"].append(row)
                        (a.out/"raw.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
                        if not row["valid"]:raise RuntimeError(row)
                def metric(r,role,key):return next(m[key] for m in r["metrics"] if m["role"]==role)/r["count"]
                item=dict(size=size,mib=mib,window=window,variants={})
                paired={}
                for v in variants:
                    rows=[r for r in group if r["variant"]==v and r["iteration"]>=0]
                    item["variants"][v]={role+"_"+key:statistics.median(metric(r,role,key)for r in rows)
                        for role,key in (("client","complete_ns"),("client","alloc_wait_ns"),
                            ("client","process_cpu_ns"),("host","process_cpu_ns"))}
                    paired[v]={r["iteration"]:metric(r,"client","complete_ns")for r in rows}
                item["paired_speedup"]=statistics.median(paired["production"][i]/paired["spans"][i]for i in paired["spans"])
                summary.append(item)
                (a.out/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
                print(json.dumps(item),flush=True)
    print(f"PSCS_SPAN_POOL_PASS {len(data['rows'])} samples; direct fixture only")
if __name__=="__main__":main()

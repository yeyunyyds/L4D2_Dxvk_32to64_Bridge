#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""CPU-only A/A same-source OFF/ON micro-observation receipt, never game FPS."""
import argparse
import hashlib
import json
import os
import statistics
import subprocess
from pathlib import Path

SCHEMA="ldb.s2.m90.observer-cost.v1"

def run(exe,mode):
    env=dict(os.environ)
    env.pop("LDB_S2_CLIENT_COUNTERS",None)
    if mode=="on":env["LDB_S2_CLIENT_COUNTERS"]="1"
    r=subprocess.run([str(exe),mode],capture_output=True,text=True,
                     env=env,timeout=40,check=True)
    result=json.loads(r.stdout.strip())
    if (result.get("schema")!=SCHEMA or result.get("mode")!=mode or
        result.get("calls")!=240000 or
        not isinstance(result.get("elapsed_ns"),int) or
        result["elapsed_ns"]<0):
        raise ValueError("S2 M90 invalid original source benchmark receipt")
    if mode=="off":
        if any(result.get(k)!=0 for k in
               ("raw","filtered","generic_queued","physical_blocks")):
            raise ValueError("S2 M90 default OFF mutated source counts")
    else:
        if [result.get(k) for k in
            ("raw","filtered","generic_queued","physical_blocks")] != [
            240000,30000,210000,7500]:
            raise ValueError("S2 M90 actual FR6 ON counters mismatch")
    return result

def measure(exe):
    # Distinct fresh processes (immutable source flag) and reversible order.
    # A paired median is descriptive only; not a significant difference test.
    sequence=(("off","on"),("on","off"),("off","on"),
              ("on","off"),("off","on"),("on","off"))
    digest=hashlib.sha256(exe.read_bytes()).hexdigest()
    pairs=[]
    for a,b in sequence:
        pair=[run(exe,a),run(exe,b)]
        pairs.append(pair)
    off=[next(x for x in p if x["mode"]=="off")["elapsed_ns"]
         for p in pairs]
    on=[next(x for x in p if x["mode"]=="on")["elapsed_ns"]
        for p in pairs]
    return {
        "schema":SCHEMA,"scope":"portable Linux single-thread CPU source fixture",
        "one_binary_sha256":digest,
        "runs":pairs,
        "pairs":len(pairs),
        "off_median_ns":statistics.median(off),
        "on_median_ns":statistics.median(on),
        "off_minmax_ns":[min(off),max(off)],
        "on_minmax_ns":[min(on),max(on)],
        "paired_on_minus_off_ns":[y-x for x,y in zip(off,on)],
        "guaranteed_no_extra_ipc_records":None,
        "real_x86_client_observer_perturbation":None,
        "actual_game_fps":None,
        "game_frame_p99":None,
        "recommendation":"do not promote source elision based on this CPU-only fixture",
    }

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    exe=a.exe.resolve()
    if not exe.is_file():raise ValueError("S2 M90 original compiled binary missing")
    out=measure(exe)
    if a.out.exists():raise ValueError("S2 M90 refuse overwrite previous result")
    a.out.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print("S2_M90_SAME_BINARY_ORIGINAL_FR6_AA_CPU_ONLY_PASS",
          out["one_binary_sha256"],out["pairs"],
          "off_median_ns="+str(out["off_median_ns"]),
          "on_median_ns="+str(out["on_median_ns"]),
          "paired_delta_ns="+json.dumps(out["paired_on_minus_off_ns"]))

if __name__=="__main__":
    main()

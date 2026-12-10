#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent paired C8/C16/C32 signal check, fixed process CPU placement.
No performance gate; low-sample results do not establish in-game FPS gains.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
BIN=ROOT/"work/ipc-full-native"
OUT=ROOT/"work/pscs-native-gear-profile"
COUNT=200003
VARIANTS=("production","native")
BATCHES=(8,16,32)
MODES=("state","mixed")

class CpuPlacement:
    def __init__(self):
        self.k=None
        self.core_masks=(0,0)
        self.isolated=False
        if sys.platform!="win32":
            return
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.GetCurrentProcess.restype=ctypes.c_void_p
        k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
        k.GetProcessAffinityMask.restype=ctypes.c_int
        k.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32]
        k.OpenProcess.restype=ctypes.c_void_p
        k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
        k.SetProcessAffinityMask.restype=ctypes.c_int
        k.CloseHandle.argtypes=[ctypes.c_void_p]
        k.CloseHandle.restype=ctypes.c_int
        permitted=ctypes.c_size_t()
        system=ctypes.c_size_t()
        if not k.GetProcessAffinityMask(k.GetCurrentProcess(),ctypes.byref(permitted),ctypes.byref(system)):
            raise RuntimeError(f"GetProcessAffinityMask failed: {ctypes.get_last_error()}")
        cores=[1<<i for i in range(ctypes.sizeof(ctypes.c_size_t)*8)
               if permitted.value&(1<<i)]
        if not cores:raise RuntimeError("No permitted CPU")
        self.core_masks=(cores[0],cores[-1])
        self.isolated=len(cores)>1
        self.k=k
    def pin(self,p,role):
        if self.k is None:return
        h=self.k.OpenProcess(0x0200,0,p.pid)
        if not h:raise RuntimeError(f"OpenProcess affinity failed {p.pid} {ctypes.get_last_error()}")
        try:
            mask=self.core_masks[0 if role=="client" else 1]
            if not self.k.SetProcessAffinityMask(h,mask):
                raise RuntimeError(f"SetProcessAffinityMask failed {p.pid} {ctypes.get_last_error()}")
        finally:self.k.CloseHandle(h)

def trial(placement,mode,batch,variant,index):
    name=str(uuid.uuid4())
    row=dict(variant=variant,mode=mode,batch=batch,iteration=index,guid=name,valid=False)
    cmd=[name,variant,mode,str(COUNT),str(batch)]
    children=[]
    try:
        for role,exe in (("host","transport-host64.exe"),("client","transport-client32.exe")):
            p=subprocess.Popen([str(BIN/exe),*cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            children.append((role,p))
            placement.pin(p,role)
        metrics={}
        for role,p in children:
            out=p.communicate(timeout=45)[0]
            if p.returncode:
                raise RuntimeError(f"{role} rc={p.returncode}: {out[-1600:]}")
            samples=[]
            for line in out.splitlines():
                if line.startswith("{"):
                    try:samples.append(json.loads(line))
                    except json.JSONDecodeError:pass
            if len(samples)!=1 or samples[0].get("role")!=role:
                raise RuntimeError(f"{role} missing unique metrics {out[-1600:]}")
            m=samples[0]
            if m.get("count")!=COUNT or m.get("bits")!=(32 if role=="client" else 64):
                raise RuntimeError(f"{role} wrong count/PE role {m}")
            metrics[role]=m
        row.update(valid=True,metrics=metrics)
    except (RuntimeError,OSError,subprocess.TimeoutExpired) as e:
        row["error"]=str(e)
    finally:
        for _,p in children:
            if p.poll() is None:p.kill()
            p.wait(timeout=5)
    return row

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    p=CpuPlacement()
    data=dict(platform=platform.platform(),count=COUNT,environment=dict(
        cpu_count=os.cpu_count(),masks=p.core_masks,isolated=p.isolated),
        binaries={name:hashlib.sha256((BIN/name).read_bytes()).hexdigest()
            for name in ("transport-client32.exe","transport-host64.exe")},
        rows=[])
    groups=[]
    for mode in MODES:
        for batch in BATCHES:
            observations=[]
            for i in range(-1,10):
                order=VARIANTS if i%2==0 else tuple(reversed(VARIANTS))
                for variant in order:
                    r=trial(p,mode,batch,variant,i)
                    observations.append(r);data["rows"].append(r)
                    (OUT/"raw.json").write_text(json.dumps(data,indent=2)+"\n")
                    if not r["valid"]:
                        raise RuntimeError(f"profile pair failed; details in raw.json: {r}")
            rows={v:{r["iteration"]:r for r in observations
                    if r["valid"] and r["iteration"]>=0 and r["variant"]==v}
                  for v in VARIANTS}
            speedups=[]
            for i in rows["production"]:
                a=rows["production"][i]["metrics"]["client"]["complete_ns"]
                b=rows["native"][i]["metrics"]["client"]["complete_ns"]
                speedups.append(a/b)
            item=dict(mode=mode,batch=batch,pairs=len(speedups),
                median_speedup=statistics.median(speedups),
                min_speedup=min(speedups),max_speedup=max(speedups),
                per_role={v:{role:{
                    "client_complete_ns_per_command":statistics.median(
                        r["metrics"][role]["complete_ns"]/COUNT for r in rows[v].values()),
                    "cycles_per_command":statistics.median(
                        r["metrics"][role]["cycles"]/COUNT for r in rows[v].values())
                    }for role in ("client","host")}for v in VARIANTS})
            groups.append(item)
            (OUT/"summary.json").write_text(json.dumps(groups,indent=2)+"\n")
            print("PSCS_GEAR_PROFILE",json.dumps(item),flush=True)
    print("PSCS_GEAR_PROFILE_PASS",len(groups),"groups",flush=True)

if __name__=="__main__":main()

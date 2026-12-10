#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Isolate receive spin vs wake behavior with generated fixtures only."""
import hashlib,json,os,statistics,subprocess,sys
from pathlib import Path
from profile_pscs_native_gears import CpuPlacement,trial,ROOT,BIN,COUNT
OUT=ROOT/"work/pscs-native-wake-profile"
SPINS=(128,512,2048,8192)
def prepare():
    subprocess.run([sys.executable,str(ROOT/"scripts/prepare_pscs_native_hotpath.py"),"matched"],cwd=ROOT,check=True)
    p=ROOT/"work/ipc-full-native/ipc_full/message_queue.h"
    s=p.read_text(encoding="utf-8")
    marker="  Header peek(bridge_util::Result &result, uint32_t timeout = 0, std::atomic<bool> *early = nullptr) {"
    insertion="""  static uint32_t profileReceiveSpins() {
    static const uint32_t value=[] {
      const char* s=std::getenv("LDB_PSCS_TEST_RX_SPINS");
      if(!s)return 128u;
      const auto n=std::strtoul(s,nullptr,10);
      if(n!=128u&&n!=512u&&n!=2048u&&n!=8192u)
        throw std::runtime_error("invalid test receive spins");
      return static_cast<uint32_t>(n);
    }();
    return value;
  }
"""
    before="timeout ? timeout : 2000, 128, shared.cold.producerPid.load(), metrics"
    host_policy="timeout ? timeout : 2000,\n#if defined(REMIX_BRIDGE_CLIENT)\n              128,\n#else\n              512,\n#endif\n              shared.cold.producerPid.load(), metrics"
    expected=before if s.count(before)==1 else host_policy
    if s.count(expected)!=1 or s.count(marker)!=1 or s.count('#include "pscs_stream.h"')!=1:
        raise RuntimeError("receive spin fixture seam changed")
    s=s.replace('#include "pscs_stream.h"','#include "pscs_stream.h"\n#include <cstdlib>',1)
    s=s.replace(marker,insertion+marker,1)
    s=s.replace(expected,"timeout ? timeout : 2000, profileReceiveSpins(), shared.cold.producerPid.load(), metrics",1)
    p.write_text(s,encoding="utf-8")
    print("PSCS_TEST_ONLY_RX_SPINS_INSTALLED",flush=True)
def run():
    OUT.mkdir(parents=True,exist_ok=True)
    p=CpuPlacement()
    variants=(("production",128),)+tuple(("native",n)for n in SPINS)
    data=dict(count=COUNT,fixture_only=True,receiver_spins=SPINS,
       cpu_masks=p.core_masks,rows=[],
       binaries={n:hashlib.sha256((BIN/n).read_bytes()).hexdigest()
         for n in ("transport-client32.exe","transport-host64.exe")})
    summary=[]
    try:
        for mode in ("state","mixed"):
            for batch in (8,32):
                samples=[]
                for i in range(-1,8):
                    order=variants[i%len(variants):]+variants[:i%len(variants)]
                    if i%2:order=tuple(reversed(order))
                    for v,spin in order:
                        os.environ["LDB_PSCS_TEST_RX_SPINS"]=str(spin)
                        row=trial(p,mode,batch,v,i)
                        row["receiver_spins"]=spin
                        samples.append(row);data["rows"].append(row)
                        (OUT/"raw.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
                        if not row["valid"]:raise RuntimeError(f"wake profile failed {row}")
                base={r["iteration"]:r for r in samples if r["iteration"]>=0 and r["variant"]=="production"}
                group=dict(mode=mode,batch=batch,policies={})
                for spin in SPINS:
                    sub={r["iteration"]:r for r in samples if r["iteration"]>=0
                         and r["variant"]=="native" and r["receiver_spins"]==spin}
                    ratios=[base[i]["metrics"]["client"]["complete_ns"]/
                            sub[i]["metrics"]["client"]["complete_ns"] for i in base]
                    group["policies"][str(spin)]=dict(
                        median_speedup=statistics.median(ratios),
                        min_speedup=min(ratios),max_speedup=max(ratios),
                        client_cycles=statistics.median(r["metrics"]["client"]["cycles"]/COUNT for r in sub.values()),
                        host_cycles=statistics.median(r["metrics"]["host"]["cycles"]/COUNT for r in sub.values()))
                summary.append(group)
                (OUT/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
                print("PSCS_WAKE_PROFILE",json.dumps(group),flush=True)
        print("PSCS_WAKE_PROFILE_PASS",len(summary),"groups",flush=True)
    finally:os.environ.pop("LDB_PSCS_TEST_RX_SPINS",None)
if __name__=="__main__":
    if sys.argv[1:]==["--prepare"]:prepare()
    elif len(sys.argv)==1:run()
    else:raise SystemExit("usage: profile_pscs_native_wake.py [--prepare]")

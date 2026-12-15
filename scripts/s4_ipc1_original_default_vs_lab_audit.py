#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Original NVIDIA runtime defaults vs actual S2 reduced-ring laboratory override.
Source-level configuration provenance only; cannot certify tested game defaults.
"""
import argparse,json,re
from pathlib import Path
SCHEMA="ldb.s4.ipc1.config-default-vs-lab.v1"
UPSTREAM_GIT="9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
S2_GIT="3e0c488b5a68413f030b8259c79f61a6e8e1005f"
def require(v,m):
 if not v:raise ValueError(m)
def audit(upstream_header,lab_script):
 h=Path(upstream_header).read_text(encoding="utf8")
 s=Path(lab_script).read_text(encoding="utf8")
 # Original compiled class defaults, not merely bridge.conf comments.
 original={
  "original_client_channel_bytes":(r"kDefaultClientChannelMemSize\s*=\s*96\s*<<\s*20",96<<20),
  "original_command_timeout_ms":(r'getOption<uint32_t>\("commandTimeout",\s*1\x27000\)',1000),
  "original_command_retries":(r'getOption<uint32_t>\("commandRetries",\s*300\)',300),
  "original_use_shared_heap":(r'getOption<bool>\("useSharedHeap",\s*false\)',False)}
 for name,(pattern,_) in original.items():
  require(len(re.findall(pattern,h))==1,"NVIDIA original runtime default changed: "+name)
 # Confirm S2 test-only config was injected after copying actual bridge.conf.
 needles=(
   'f.write("clientChannelMemSize = 1048576',
   'f.write("useSharedHeap = False',
   'f.write("sendCreateFunctionServerResponses = True',
   'if args.stress:',
   'lab=WORK/(("real-resource-stress-"')
 for needle in needles:
  require(needle in s,"S2 real reduced-ring lab config missing: "+needle)
 require("if args.stress and not args.trace_host:" in s,
         "S2 reduced-ring audit must require test-only observed Host")
 return {"schema":SCHEMA,"status":"SOURCE_VERIFIED_NVIDIA_DEFAULT_DIFFERS_FROM_S2_LAB",
  "original_compiled_NVIDIA_options":{k:v for k,(_,v) in original.items()},
  "S2_lab_overrides":{"client_channel_bytes":1048576,
       "use_shared_heap":False,"send_create_server_responses":True,
       "requires_test_only_host":True},
  "S2_lab_client_ring_capacity_ratio_to_documented_default":1/96,
  "actual_game_default_runtime_config_measured":False,
  "game_default_no_reader_backpressure_passed":False,
  "player_ready":False,"fps_eligible":False}
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--original-header",type=Path,required=True)
 p.add_argument("--s2-lab-script",type=Path,required=True)
 p.add_argument("--out",type=Path,required=True)
 a=p.parse_args()
 try:result=audit(a.original_header,a.s2_lab_script);rc=0
 except (OSError,ValueError) as e:
  result={"schema":SCHEMA,"status":"FAIL_CLOSED","reason":str(e),
          "game_default_no_reader_backpressure_passed":False,
          "fps_eligible":False,"player_ready":False};rc=2
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf8")
 print(result["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only S3 v3 DXVK actual staging path positive-control adjudicator.

Both modes must have identical original v5 dynamic VB/IB input and pixels.
This is an architectural diagnostic, not a valid native/game FPS comparison.
"""
import argparse
import json
from pathlib import Path

def review(direct,buffer):
    if direct.get("summary",{}).get("map_mode")!="direct":
        raise ValueError("missing explicit DXVK direct map mode")
    if buffer.get("summary",{}).get("map_mode")!="buffer":
        raise ValueError("missing explicit forced-backed map mode")
    ds=direct["rounds"];bs=buffer["rounds"]
    if len(ds)!=4 or len(bs)!=4:
        raise ValueError("each DXVK mapping mode requires 4 ABBA process runs")
    if [r["enabled"] for r in ds]!=[False,True,True,False] or [
        r["enabled"] for r in bs]!=[False,True,True,False]:
        raise ValueError("paired probe controls must follow OFF/ON/ON/OFF")
    if {str(r["frames"]) for r in ds+bs}.__len__()!=1:
        raise ValueError("different rendered pixels under DXVK map modes")
    real=[]
    for d,b in zip(ds,bs):
        if d["enabled"]!=b["enabled"]:
            raise ValueError("ABBA sample misaligned")
        if (d["metrics"]["enabled"]!=int(d["enabled"]) or
            b["metrics"]["enabled"]!=int(b["enabled"])):
            raise ValueError("actual execution toggle does not match label")
        if d["enabled"]:
            a=d["metrics"];z=b["metrics"]
            if any(a[k]!=z[k] for k in ("batches","rejected","updates",
                                        "copy_bytes","success_updates",
                                        "reject_update_attempts","lock_calls","unlocks")):
                raise ValueError("DXVK mapping compared unlike v5 input")
            if (a["buffer_mode_unlocks"]!=0 or a["nonbuffer_mode_unlocks"]!=456 or
                a["flush_buffer_calls"]!=0 or a["staging_copy_bytes"]!=0):
                raise ValueError("direct-map path still used extra DXVK staging")
            if (z["buffer_mode_unlocks"]!=456 or z["nonbuffer_mode_unlocks"]!=0 or
                z["flush_buffer_calls"]!=456 or z["staging_copy_bytes"]<=0 or
                z["staging_copy_calls"]!=z["staging_alloc_calls"] or
                z["staging_copy_calls"]!=z["staging_emit_cs_calls"]):
                raise ValueError("forced-buffer FlushBuffer path not authenticated")
            real.append({"round":d["round"],
                         "original_dxvk_v5_physical_writes":a["lock_calls"],
                         "original_input_bytes":a["copy_bytes"],
                         "direct_map_extra_dxvk_copy_bytes":a["staging_copy_bytes"],
                         "buffer_map_extra_dxvk_copy_bytes":z["staging_copy_bytes"],
                         "buffer_map_gpu_recorded_copy_commands":z["staging_emit_cs_calls"]})
        elif any(d["metrics"][k] or b["metrics"][k] for k in (
                 "flush_buffer_calls","staging_copy_bytes","lock_calls")):
            raise ValueError("read-only stage probe OFF was not dormant")
    if len(real)!=2:raise ValueError("missing two successful positive controls")
    return {
        "status":"S3_ACTUAL_DXVK_FLUSHBUFFER_STAGING_POSITIVE_CONTROL_PASS",
        "scope":"same public x64 DXVK build, same D3D9 input, CPU/CS counters only",
        "real_game_fps_ms":None,
        "gpu_queue_completion_ms":None,
        "m_host_staging_ms":None,
        "mapped_modes":["direct","buffer"],
        "all_full_frames_identical":True,
        "positive_control":real,
        "note":"Forced backed map is a diagnostic positive control, never a proposed default "
               "or evidence that the game normally executes this path.",
    }

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--direct",required=True,type=Path)
    p.add_argument("--buffer",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    data=review(json.loads(a.direct.read_text(encoding="utf-8")),
                json.loads(a.buffer.read_text(encoding="utf-8")))
    a.out.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(data),flush=True)

if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M78 strictly pair original x64 Host M75 and DXVK S3 shutdown receipts.

A file containing only a guessed S3 profile/environment is NOT evidence.
Synthetic self-tests are not actual game captures; no FPS is inferred.
"""
import argparse
import json
import re
from pathlib import Path
from m75_host_attest import parse_raw_log

S3_MARKER=re.compile(r"\bM78_S3_DXVK_SESSION[ \t]+({[^\r\n]+})")
FIELDS=("discard_calls","discard_resource_bytes",
        "attributed_fence_wait_calls","attributed_fence_wait_qpc")
S3_SCHEMA="ldb.m78.s3.host-dxvk.v1"

def check(test,why):
    if not test:raise ValueError("M78 S3 readout: "+why)

def uint(value,label):
    check(type(value) is int and 0 <= value < 1<<64,
          "bad unsigned counter "+label)
    return value

def inspect(text,require_enabled=True):
    host=parse_raw_log(text)
    found=S3_MARKER.findall(text)
    check(len(found)==1,"missing or duplicated REAL S3 Host readout")
    try: d=json.loads(found[0])
    except json.JSONDecodeError as e:raise ValueError("S3 invalid raw receipt JSON") from e
    check(type(d) is dict and d.get("schema")==S3_SCHEMA
          and d.get("source")=="actual_host_loaded_dxvk_export_at_shutdown",
          "not actual loaded DXVK export source")
    check(d.get("session_id")==host["session_id"]
          and d.get("host_pid")==host["host_pid"]
          and d.get("device_id")==host["device_id"],
          "M75 Host and S3 actual DXVK snapshots not one device/session/PID")
    check(d.get("exports_available") is True,
          "loaded DXVK missing real S3 versioned exports")
    check(type(d.get("probe_requested")) is bool,
          "unknown genuine S3 observer setting")
    if require_enabled:check(d["probe_requested"],"S3 original DXVK observer not enabled")
    for k in ("qpc_frequency","v5_ingress","discard_calls","discard_resource_bytes",
              "throttle_calls","soft_flush_requests","hard_execute_flush_calls",
              "hard_execute_flush_qpc","fence_wait_calls","fence_wait_qpc",
              "peak_allocated_including_discard_bytes"):
        uint(d.get(k),k)
    check(d["qpc_frequency"]>0,"no real QPC clock frequency")
    bins=d.get("size_bins")
    check(type(bins) is dict,"missing original DXVK 8-bin DISCARD sizes")
    for field in FIELDS:
        values=bins.get(field)
        check(type(values) is list and len(values)==8,
              "incorrect bounded S3 size classes "+field)
        for v in values:uint(v,field)
    uint(bins.get("max_discard_resource_size_bytes"),"max resource size")
    check(sum(bins["discard_calls"])==d["discard_calls"],
          "real original D3D9 DISCARD count contradicts size-bin snapshot")
    check(sum(bins["discard_resource_bytes"])==d["discard_resource_bytes"],
          "original D3D9 full resource bytes contradict size-bin snapshot")
    check(sum(bins["attributed_fence_wait_calls"])<=d["fence_wait_calls"],
          "attributed fence waits exceed actual original total")
    check(sum(bins["attributed_fence_wait_qpc"])<=d["fence_wait_qpc"],
          "attributed fence QPC exceed total original wait")
    if not d["probe_requested"]:
        check(d["v5_ingress"]==0 and d["discard_calls"]==0
              and d["fence_wait_calls"]==0 and
              all(not any(bins[k]) for k in FIELDS),
              "disabled S3 probe produced nonzero counters")
    return {
        "schema":"ldb.m78.s3.audit.v1",
        "same_real_Host_session":True,
        "session_id":host["session_id"],
        "host_pid":host["host_pid"],
        "device_id":host["device_id"],
        "s3_real_dxvk_exports_available":True,
        "s3_probe_on":d["probe_requested"],
        "s3_v5_ingress_observed":d["v5_ingress"]>0,
        "s3_original_discard_observed":d["discard_calls"]>0,
        "s3_original_fence_wait_observed":d["fence_wait_calls"]>0,
        "v5_ingress":d["v5_ingress"],
        "discard_calls":d["discard_calls"],
        "discard_resource_bytes":d["discard_resource_bytes"],
        "fence_wait_calls":d["fence_wait_calls"],
        "fence_wait_qpc":d["fence_wait_qpc"],
        "qpc_frequency":d["qpc_frequency"],
        "size_bins":bins,
        "attributable_fence_wait_ms":
            1000*sum(bins["attributed_fence_wait_qpc"])/d["qpc_frequency"],
        "unattributed_fence_wait_qpc":
            d["fence_wait_qpc"]-sum(bins["attributed_fence_wait_qpc"]),
        "actual_game_presented_frame_p99_ms":None,
        "actual_game_speedup_percent":None,
        "note":"Host/DXVK CPU QPC only; not GPU completed, actual screen or FPS",
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host-log",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--allow-observer-off",action="store_true")
    a=p.parse_args()
    data=a.host_log.read_text(encoding="utf-8",errors="replace")
    report=inspect(data,require_enabled=not a.allow_observer_off)
    if a.out.exists():raise ValueError("M78 refuses overwriting existing S3 evidence")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("M78_S3_REAL_LOADED_DXVK_SAME_HOST_SESSION_VALIDATED_NO_FPS_CLAIM")

if __name__=="__main__":main()

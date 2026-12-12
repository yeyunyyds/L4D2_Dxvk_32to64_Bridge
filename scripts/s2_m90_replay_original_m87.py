#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay ORIGINAL green M87 FR6 x86 Client log using exact current S2 parser.

Downloaded ONLY from accepted genuine x86->x64->official261 Vulkan CI,
not a fabricated generated fixture. Does not mutate or run game binaries.
"""
import argparse
import hashlib
import json
from pathlib import Path
from s2_m90_source_reduction import summary_mode, FAMILIES, M87_DXVK_SHA256

EXPECTED_M87_RUN=48954535034
EXPECTED_BRIDGE="ldb-pscs-c53-host+533f4412f90eedb3"

def need(ok,why):
    if not ok:
        raise ValueError("S2 M90 original M87 evidence rejected: "+why)

def only(root,glob):
    values=list(root.rglob(glob))
    need(len(values)==1,f"expected one original {glob}, found {len(values)}")
    return values[0]

def source_replay(artifact_root:Path):
    receipt_path=only(artifact_root,"ipc-full-build.json")
    receipt=json.loads(receipt_path.read_text(encoding="utf-8"))
    need(receipt.get("build_id")==EXPECTED_BRIDGE and
         receipt.get("s2_fr6_ready_source_locked") is True and
         receipt.get("s2_fr6_client_runtime_default_on") is False and
         receipt.get("s2_fr6_client_bridge_conf_key")=="client.s2Fr6Counters" and
         receipt.get("s2_fr6_client_log_post_unlock") is True and
         receipt.get("m78_s2_fr3_x86_client_only") is True,
         "source-locked actual x86 Client M87 FR6 build receipt missing")
    dxvk=only(artifact_root,"d3d9.dll")
    need(hashlib.sha256(dxvk.read_bytes()).hexdigest()==M87_DXVK_SHA256,
         "backend is not the original accepted composed official DXVK261 DLL")
    originals=list(artifact_root.rglob("bridge-client.log"))
    selected=[p for p in originals if "a-s2-fr6-on-261" in p.parts]
    need(len(selected)==1,
         "ambiguous/missing actual FR6-ON original game Client logger")
    for p in originals:
        if p==selected[0]:continue
        need("LDB S2 FR3 counts " not in p.read_text(
            encoding="utf-8",errors="replace"),
            "original M87 FR6-off source recorded despite default OFF")
    data=selected[0].read_text(encoding="utf-8",errors="replace")
    result=summary_mode(data,receipt)
    need(result["source_build_id"]==EXPECTED_BRIDGE and
         result["checkpoint_count"]>=1 and
         result["physical_blocks_all_client_writers"]>0 and
         result["client_pid"]>0,
         "actual FR6-ON source checkpoint not proven")
    need(sum(result["family"][k]["raw_original_api"] for k in FAMILIES)>0,
         "actual seven source APIs not exercised")
    need(all(result["family"][k]["additional_provably_elidable"]==0 and
             result["family"][k]["native_queued"] is None and
             result["family"][k]["physically_published_records_for_family"] is None
             for k in FAMILIES),
         "inferred unproven native/physical/suppressed commands")
    return {
        "schema":"ldb.s2.m90.original-m87-replay.v1",
        "source_run":EXPECTED_M87_RUN,
        "source_build_id":EXPECTED_BRIDGE,
        "actual_m87_client_log_sha256":hashlib.sha256(
            selected[0].read_bytes()).hexdigest(),
        "actual_m87_dxvk261_sha256":M87_DXVK_SHA256,
        "source_log_client_pid":result["client_pid"],
        "source_log_path_relative":selected[0].relative_to(artifact_root).as_posix(),
        "other_actual_client_logs_off":len(originals)-1,
        "report":result,
        "new_safe_elision_proven":False,
        "actual_game_fps":None,
        "actual_game_p99":None,
    }

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--artifact-root",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    root=a.artifact_root.resolve()
    need(root.is_dir(),"M87 artifact directory absent")
    report=source_replay(root)
    need(not a.out.exists(),"never overwrite M87 original analysis")
    a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("S2_M90_ORIGINAL_M87_TRUE_PROCESS_FR6_LOG_PARSED_NO_GAME_FPS")
    for family in FAMILIES:
        c=report["report"]["family"][family]
        print("S2_M90_M87_REAL_SOURCE",
              family,
              "raw="+str(c["raw_original_api"]),
              "existing_skip="+str(c["existing_client_filtered"]),
              "queued_generic="+str(c["generic_queued"]),
              "native=UNKNOWN published_family=UNKNOWN new_safe_elision=0")

if __name__=="__main__":
    main()

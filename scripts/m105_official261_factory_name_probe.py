#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Test identical official261 DLL bytes under original vs game-package basename.

This tests process/DXVK factory initialization only. The x86 original game
session, S3 COM lifecycle, actual Reset and displayed pixels are not exercised.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def main():
    if len(sys.argv)!=4:
        raise ValueError("usage: <probe.exe> <official261 DLL> <results.json>")
    executable=Path(sys.argv[1]).resolve()
    source=Path(sys.argv[2]).resolve()
    destination=Path(sys.argv[3]).resolve()
    if not executable.is_file() or not source.is_file():
        raise ValueError("verified standalone probe exe and exact official261 DLL required")
    results=[]
    for subdir,name in (("canonical","d3d9.dll"),("packaged","d3d9vk_x64.dll")):
        folder=destination.parent/subdir
        folder.mkdir(parents=True,exist_ok=True)
        dll=folder/name
        shutil.copyfile(source,dll)
        if hashlib.sha256(dll.read_bytes()).digest()!=hashlib.sha256(source.read_bytes()).digest():
            raise ValueError("comparison DLL bytes differ; no valid experiment")
        try:
            process=subprocess.run([str(executable),str(dll)],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                timeout=20,text=True,check=False)
            output=process.stdout
            status=process.returncode
        except subprocess.TimeoutExpired as ex:
            output=str(ex.stdout or "")
            status=None
        print("M105_FACTORY_NAME_OBSERVATION name="+name+
              " exit="+("timeout" if status is None else hex(status&0xffffffff)),
              flush=True)
        print(output,flush=True)
        results.append({
            "label":subdir,
            "actual_filename":name,
            "exit_hex":"timeout" if status is None else f"0x{status&0xffffffff:08x}",
            "succeeded":status==0,
            "progress_stage_1":"M105_FACTORY_PROBE_STAGE_1_BOUND" in output,
            "progress_stage_2":"M105_FACTORY_PROBE_STAGE_2_BEFORE_CALL" in output,
            "progress_stage_3":"M105_FACTORY_PROBE_STAGE_3_AFTER_CALL" in output,
            "dll_sha256":hashlib.sha256(dll.read_bytes()).hexdigest(),
        })
    record={
        "schema":"ldb.m105.p0.official261-d3d9-name-comparison.v1",
        "provenance_run_id":49190113773,
        "identical_native_dll_bytes":results[0]["dll_sha256"]==results[1]["dll_sha256"],
        "results":results,
        "not_gameplay":True,"not_reset":True,
        "s3_com_epoch_tested":False,"moving_pixels_proven":False,
    }
    destination.write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    if results[0]["succeeded"] and results[1]["succeeded"]:
        print("M105_OFFICIAL261_RENAMED_AND_CANONICAL_FACTORY_PASS"
              " identical_dll_sha=1 both_process_exit0=1"
              " original_game=0",flush=True)
    else:
        print("M105_OFFICIAL261_FACTORY_NAME_COMPARISON_P0_BLOCKED"
              " do_not_claim_real_com_or_reset=1",flush=True)
        raise RuntimeError("one or both real official261 factory process names failed")
if __name__=="__main__":
    main()

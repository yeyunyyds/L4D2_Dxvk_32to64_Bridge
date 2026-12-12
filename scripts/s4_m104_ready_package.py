#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and independently verify one import-ready M104 measurement-only ZIP.

M's M100 source is never copied, altered, re-generated or silently upgraded.
A real original source checkout is REQUIRED at build time.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

import s4_m104_cost_gate as m104
import s4_m104_variant_pairs as phase2

ROOT=Path(__file__).resolve().parents[1]
INDEX="measurement/s4_m104/S4-M104-MODULE-SHA256.json"
RUN="measurement/s4_m104/review.py"
PHASE_RUN="measurement/s4_m104/variant_pairs.py"
PHASE_PLAN="measurement/s4_m104/S4-M104-PHASE2-PUBLIC-VS-INTERNAL-PREREG.json"
PLAN="measurement/s4_m104/S4-M104-3.0.1-PRE-REGISTERED.json"
PIN="measurement/s4_m104/M100-EXACT-ORIGINAL-SOURCE-PIN.json"
DOC="measurement/s4_m104/M104-ACCEPTANCE-AND-FIELD-RULES.md"
STATUS="measurement/s4_m104/M104-RESULTS-NOT-YET-MEASURED.json"

class InvalidModule(ValueError):pass
def require(x,why):
    if not x:raise InvalidModule(why)
def hashof(x):return hashlib.sha256(x).hexdigest()
def dump(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
def files():
    source=ROOT/"scripts/s4_m104_cost_gate.py"
    phase_source=ROOT/"scripts/s4_m104_variant_pairs.py"
    doc=ROOT/"docs/IPC-3.0-S4-M104-M100-COST-GATES.md"
    require(source.is_file() and phase_source.is_file() and doc.is_file(),
            "module sources missing")
    return {RUN:source.read_bytes(),PHASE_RUN:phase_source.read_bytes(),
            DOC:doc.read_bytes(),PLAN:dump(m104.preregistration()),
            PHASE_PLAN:dump(phase2.protocol()),
            STATUS:dump({
              "schema":"ldb.s4.m104.no-unmeasured-FPS-claims.v1",
              "actual_original_M100_run_available":False,
              "native_M105_3_end_integrated":False,
              "actual_M105_original_PSCS_runtime_connected":False,
              "actual_DXVK_private_internal_path_cost":None,
              "original_source_UID_oracle_from_game":False,
              "actual_M100_real_game_P99_ms":None,
              "actual_high_pressure_batch_distribution":None,
              "host_old_route_exclusive_scan_snapshot_cost_ns":None,
              "A_A_same_source_noise_cost":None,
              "A_v5_M100_original_three_end_CPU":None,
              "use_original_M95_M99_PresentMon_for_field":True,
              "game_user_test_required_now":False,
              "release_or_default_enablement_authorized":False,
              "no_experimental_runtime_DLL_or_EXE_in_module":True
            })}

def build(source_checkout,out,source_sha):
    output=Path(out)
    require(not output.exists(),"refuse overwrite existing M104 module")
    require(re.fullmatch("[a-f0-9]{40}",source_sha or "") is not None,
            "S4 actual commit SHA must be provided")
    pinned=m104.verify_m100(source_checkout)
    contents=files()
    contents[PIN]=dump(pinned)
    proof={
       "schema":"ldb.s4.m104.ready-measurement-module.v1",
       "S4_source_commit":source_sha,
       "M100_exact_original_sha":m104.M100_SHA,
       "M100_ABI_header_sha256":m104.HEADER_SHA,
       "M100_golden_sha256":m104.GOLDEN_SHA,
       "M100_original_source_verified_before_packaging":True,
       "module_is_measurement_only":True,
       "M100_header_and_handoff_not_copied_or_modified":True,
       "frozen_M90_M99_and_stable_unchanged":True,
       "actual_game_P99":None,
       "all_payload_sha256":{k:hashof(v) for k,v in sorted(contents.items())},
    }
    contents[INDEX]=dump(proof)
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,"x",zipfile.ZIP_DEFLATED) as z:
        for name,content in sorted(contents.items()):
            z.writestr(name,content)
    return verify(output,source_checkout)

def verify(path,source_checkout):
    m104.verify_m100(source_checkout)
    source=Path(path).read_bytes()
    require(0<len(source)<5_000_000,"module missing/too large")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names))==8 and
                all(name.startswith("measurement/s4_m104/") and
                    not name.endswith("/") and ".." not in Path(name).parts
                    for name in names),"unexpected module files, duplicate or unsafe archive")
        contents={name:z.read(name) for name in names}
    index=json.loads(contents.pop(INDEX))
    require(index.get("schema")=="ldb.s4.m104.ready-measurement-module.v1" and
            index.get("M100_exact_original_sha")==m104.M100_SHA and
            index.get("M100_ABI_header_sha256")==m104.HEADER_SHA and
            index.get("M100_golden_sha256")==m104.GOLDEN_SHA and
            index.get("module_is_measurement_only") is True and
            index.get("frozen_M90_M99_and_stable_unchanged") is True and
            index.get("actual_game_P99") is None and
            index.get("all_payload_sha256")==
                {k:hashof(v) for k,v in sorted(contents.items())},
            "module provenance or full-file digest mismatch")
    require(contents[PLAN]==dump(m104.preregistration()) and
            contents[PHASE_PLAN]==dump(phase2.protocol()) and
            json.loads(contents[PIN])==m104.verify_m100(source_checkout),
            "M104 plan, isolated-layer prereg or M100 source pin changed")
    require(contents[RUN]==(ROOT/"scripts/s4_m104_cost_gate.py").read_bytes() and
            contents[PHASE_RUN]==(ROOT/"scripts/s4_m104_variant_pairs.py").read_bytes(),
            "installed S4 executable differs from exact original S4 sources")
    status=json.loads(contents[STATUS])
    require(status.get("actual_M100_real_game_P99_ms") is None and
            status.get("actual_high_pressure_batch_distribution") is None and
            status.get("actual_M105_original_PSCS_runtime_connected") is False and
            status.get("actual_DXVK_private_internal_path_cost") is None and
            status.get("no_experimental_runtime_DLL_or_EXE_in_module") is True,
            "missing source-null/no-game-claim statement")
    return {"schema":"ldb.s4.m104.module-exact-file-verification.v1",
            "module_zip_sha256":hashof(source),
            "member_count":len(names),"payload_digest_count":len(contents),
            "actual_original_M100_files_rechecked":True,
            "unapproved_game_binaries_included":False,
            "actual_game_performance_P99":None}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for mode in ("build","verify"):
        q=sub.add_parser(mode)
        q.add_argument("--m100-checkout",type=Path,required=True)
        if mode=="build":
            q.add_argument("--s4-sha",required=True)
            q.add_argument("--out",type=Path,required=True)
        else:
            q.add_argument("--zip",type=Path,required=True)
    args=p.parse_args()
    try:
        obj=(build(args.m100_checkout,args.out,args.s4_sha)
             if args.action=="build" else verify(args.zip,args.m100_checkout))
        print(json.dumps(obj,sort_keys=True))
    except (OSError,ValueError,zipfile.BadZipFile) as exc:
        print("S4_M104_MODULE_REJECTED",str(exc),file=sys.stderr)
        raise SystemExit(2)

if __name__=="__main__":main()

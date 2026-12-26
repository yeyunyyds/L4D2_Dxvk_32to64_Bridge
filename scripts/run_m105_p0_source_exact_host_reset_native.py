#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the genuine existing two-PID positive test and require production-source
Reset boolean physically executed inside its Host64 test adapter.

NOT the entire original production server/main.cpp runtime switch.
"""
import contextlib
import io
import json
import hashlib
from pathlib import Path
import run_m105_original_physical_full_hostowner_test as native
import prepare_m105_p0_source_exact_host_reset_native as stage

def main():
    proof=json.loads((stage.OUT/"m105-original-production-fixture.json").read_text("utf-8"))
    mandatory={
      "production_original_host_predicate_executed_in_native_fixture":True,
      "native_test_only_positive_gate_override":True,
      "native_default_gate_false_negative_executed":True,
      "native_missing_source_stop_negative_executed":True,
      "native_pool_busy_negative_executed":True,
      "native_invalid_offer_negative_executed":True,
      "actual_game_host_switch_executed":False,
      "gameplay_activated":False,
      "player_package":False
    }
    if any(proof.get(k) is not v for k,v in mandatory.items()):
        raise RuntimeError("source-exact original Host physical test trust boundary drift")
    if len(proof["original_host_exact_reset_decision_sha256"])!=64:
        raise RuntimeError("missing SHA256 of real original game Host Reset source expression")
    if hashlib.sha256(stage.OUTPUT.read_bytes()).hexdigest()!=proof["native_fixture_sha256"]:
        raise RuntimeError("compiled source-exact original Host test changed")
    recorder=io.StringIO()
    with contextlib.redirect_stdout(recorder):
        native.main()
    output=recorder.getvalue()
    print(output,flush=True)
    if output.count(stage.MARK)!=2:
        raise RuntimeError("original production boolean did not execute in BOTH physical FIFO modes")
    for mark in ("positive_lab_only=1",
                 "false_gate=refused missing_stop=refused",
                 "pool_busy=refused invalid_frame=refused",
                 "owner_detached=1 real_host_switch_runtime=0 game=0"):
        if output.count(mark)!=2:
            raise RuntimeError("source-exact physical original gate negative proof incomplete: "+mark)
    report={"schema":stage.SCHEMA,
       "real_original_host_production_source_sha256":proof["original_host_production_source_sha256"],
       "production_reset_expression_sha256":proof["original_host_exact_reset_decision_sha256"],
       "actual_2x_original_fifo_process_modes":True,
       "source_exact_original_reset_expression_physically_executed":True,
       "actual_production_server_main_switch_executed":False,
       "authentic_hostowner_s3_backend_positive_reused":True,
       "original_4_negative_conditions_refused":True,
       "real_game_session":False,"game_pixels":False,"player_package":False}
    out=stage.OUT/"m105-p0-real-host-reset-source-decision-physical.json"
    out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_ORIGINAL_HOST_RESET_SOURCE_EXACT_DECISION_TWO_PID_PASS"
        " physical_original_fifo=1 default_closed=1 source_stop=1 pool=1"
        " exact_original_owner=1 actual_backend261=1"
        " entire_production_switch_executed=0 game_pixels=0")
if __name__=="__main__":
    main()

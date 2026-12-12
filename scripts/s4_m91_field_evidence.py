#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M91: preserve M-reported M90 real-game pilot facts without inventing P99.

All issued reports come from #53; no original User ZIP is bundled here.
Optional original Host logs upgrade an item from M-reported to S4 independently
corroborated. Never mix historical A with source-matched M90 A/A samples.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys
import uuid

SCHEMA="ldb.s4.m91.observation-index.v1"
RESULT="ldb.s4.m91.game-evidence-matrix.v1"
BUILD="ldb-pscs-c53-host+1f5d9b3893edf05b"
DXVK="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
SCENES=("empty","off","on")
COUNTS=("direct","native_scalar","generic_scalar","executed_draws","duplicate_uid_count","reset_count")
EXPECTED={"m90-C-original-pilot":("C",False),"m90-Cv5-original-pilot":("C",True)}
M53_URL="https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/53"
M90_ORIGINAL="f3246e7e8fbf2312119135060be6c96ae8df5e9d8c354376349ddb9e06c74585"

class InvalidM91(ValueError):pass

def require(x,msg):
    if not x:raise InvalidM91(msg)

def digest(b):return hashlib.sha256(b).hexdigest()
def dumped(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode("utf-8")

def parse_index(raw):
    require(0<len(raw)<200_000,"missing/oversized M-reported evidence index")
    try:doc=json.loads(raw)
    except ValueError as exc:raise InvalidM91("not valid JSON") from exc
    require(doc.get("schema")==SCHEMA and
            doc.get("extra_original_data_available_to_S4") is False,
            "not an original user-game log; evidence provenance missing")
    ref=doc.get("reference",{})
    require(ref.get("id")=="historical-A" and ref.get("build_id") is None and
            ref.get("actual_presented_csv") is None and
            ref.get("session_id") is None and
            ref.get("approx_on_screen_fps")=={"empty":200,"off":50,"on":34},
            "historical A may not be mislabeled as same-build M90")
    obs=doc.get("observations")
    require(isinstance(obs,list) and len(obs)==2 and
            {row.get("id") for row in obs}==set(EXPECTED),
            "exact original two M90 game session summaries required")
    for row in obs:
        key=row["id"]
        prof,shader=EXPECTED[key]
        require(row.get("variant")==("C" if not shader else "C+Shader-v5") and
                row.get("profile")==prof and row.get("shader_v5") is shader and
                row.get("m84_s3") is False and row.get("m85_typed") is False,
                "A/C+Shader-v5 profile or receiver diagnostic drift")
        require(row.get("build_id")==BUILD and
                row.get("source_url","").startswith(M53_URL+"#issuecomment-") and
                row.get("original_upload_name")==row.get("session_id")+".zip",
                "M90 game build and original source link missing")
        try:uuid.UUID(row["session_id"])
        except (TypeError,ValueError) as exc:
            raise InvalidM91("invalid original session GUID") from exc
        require(type(row.get("host_pid")) is int and
                type(row.get("client_pid")) is int and
                row["client_pid"]>0 and row["host_pid"]>0 and
                row["client_pid"]!=row["host_pid"],
                "original x86 Client/x64 Host process identities invalid")
        vals=row.get("m75",{})
        require(all(type(vals.get(n)) is int and vals[n]>=0 for n in COUNTS) and
                vals["executed_draws"]>0 and
                vals["duplicate_uid_count"]==0 and
                vals["reset_count"]==1 and
                sum(vals[k] for k in COUNTS[:3])==vals["executed_draws"],
                "M90 Host M75 executed route values contradict original #53")
        require(row.get("m74_hot_lines")==0 and
                type(row.get("host_log_bytes")) is int and
                row["host_log_bytes"]>0,
                "M90 low-logger original report missing")
        fps=row.get("fps_approx",{})
        require(set(fps)==set(SCENES) and
                all(type(fps[s]) in (int,float) and fps[s]>0 for s in SCENES) and
                row.get("actual_presented_csv") is None and
                row.get("original_zip_sha256") is None and
                row.get("original_host_sha256") is None,
                "on-screen approximate FPS cannot stand in for original shown frames or original file SHA")
        v5=row.get("m80_v5")
        if shader:
            require(type(v5) is dict and
                    all(type(v5.get(k)) is int and v5[k]>0 for k in
                        ("batches","constant_records","direct_draws")) and
                    v5["direct_draws"]<=vals["direct"],
                    "M90 v5 Host aggregate cannot exceed genuine M75 Direct total")
        else:
            require(v5 is None,"ordinary C must not be treated as Shader-v5 execution")
    require(len({r["session_id"] for r in obs})==2 and
            len({r["client_pid"] for r in obs})==2 and
            len({r["host_pid"] for r in obs})==2,
            "different game sessions cannot share original PID/GUID")
    return doc

def row_result(row):
    m=row["m75"]
    v5=row.get("m80_v5")
    direct_v5=v5["direct_draws"] if v5 else None
    # Subtracting the KNOWN v5 count only leaves an unattributed remainder.
    # That remainder is NOT evidence of successful v4 Draws.
    return {
       "id":row["id"],"source_url":row["source_url"],
       "original_user_upload_name":row["original_upload_name"],
       "independent_S4_original_archive_reparsed":False,
       "original_raw_source_SHA256":None,
       "provenance_level":"M_original-log-review_issue53",
       "build_id":row["build_id"],"session_id":row["session_id"],
       "client_pid":row["client_pid"],"host_pid":row["host_pid"],
       "actual_mode_config":row["profile"],
       "actual_shader_v5_config":row["shader_v5"],
       "M85_diagnostic_typed_route_on":False,
       "M74_hot_Draw_log_count":row["m74_hot_lines"],
       "total_executed_draws_M_reported":m["executed_draws"],
       "M75_Direct_total":m["direct"],
       "M75_NativeScalar":m["native_scalar"],
       "M75_GenericScalar":m["generic_scalar"],
       "M80_v5_Host_session_direct_draws":direct_v5,
       "remaining_Direct_not_subtype_attributed":
          m["direct"]-direct_v5 if direct_v5 is not None else m["direct"],
       "confirmed_typed_v4_game_draws":None,
       "unattributed_Direct_is_not_a_v4_receipt":True,
       "user_approx_FPS_display_only":row["fps_approx"],
       "real_display_P99_ms":None,"real_display_long_frames_per_min":None,
       "real_display_1pct_low_fps":None,"real_display_mean_fps":None,
       "real_display_sample_loss":None,"paired_noise_drift":None,
       "timing_eligible":False,
       "timing_ineligibility_reasons":[
           "original PresentMon displayed-frame sequence absent from this S4 index",
           "no same-source M90 A/A and matched AB/BA pairs",
           "only user-estimated scene FPS, no original scene boundary/warmup",
           "C Direct subtype lacks independent M85 executed-v4 receipt in timed session",
       ] if not row["shader_v5"] else [
           "original PresentMon displayed-frame sequence absent from this S4 index",
           "no same-source M90 A/A and matched AB/BA pairs",
           "only user-estimated scene FPS, no original scene boundary/warmup",
           "bounded M80-v5 aggregate does not classify every M75 Direct Draw",
       ],
       "stability":{
           "game_C_exit_execute_AV":row["glitch"].get("client_teardown_execute_AV"),
           "game_DXT1_hresult":row["glitch"].get("create_texture_DXT1_hresult"),
           "AV_root_cause":None,
           "AV_is_a_separate_risk_not_performance_gain":True,
       },
       "original_M91_perf_claim_admissible":False,
    }

def matrix(doc):
    ref=doc["reference"]
    rows=[row_result(r) for r in doc["observations"]]
    return {
       "schema":RESULT,
       "index_sha256":digest(dumped(doc)),
       "source_issue":M53_URL,
       "status":"pilot corroborated by M from genuine original logs; S4 index is not raw-game source",
       "historical_reference":{
           "variant":"A",
           "build_id":None,
           "session_id":None,
           "approx_FPS":ref["approx_on_screen_fps"],
           "source_same_M90_original_binary_proven":False,
           "legal_to_pair_with_M90_C_or_v5":False,
       },
       "same_M90_C_and_Cv5_game_build_id":BUILD,
       "rows":rows,
       "M90_exact_original_DXVK_DLL_SHA256_from_CI":DXVK,
       "original_M90_research_game_zip_sha256_from_CI":M90_ORIGINAL,
       "M90_A_valid_raw_perf_record_available":False,
       "M90_pilot_has_raw_display_sequence_in_this_index":False,
       "valid_A_C_Cv5_paired_performance_claim":False,
       "M74_old_synchronous_Draw_logging_eliminated_in_C_and_v5_game_reports":True,
       "game_av_stability_verified":False,
       "M97_retest_old_M86_C_required":False,
       "decision":"existing M90 pilot supports catastrophic hot-logging fix only; true displayed P99 and stable same-source A/A and ABBA remain unmeasured",
    }

def corroborate(doc,session_id,real_host,mode):
    """Upgrade selected M-reported case ONLY with its own original Host bytes."""
    require(mode in ("C","C-Shader-v5"),"M91 only verifies actual M90 pilot C/C-v5")
    row=next((x for x in doc["observations"] if x["session_id"]==session_id),None)
    require(row is not None,"unknown original M90 game session")
    require(mode==("C-Shader-v5" if row["shader_v5"] else "C"),
            "operator mode cannot mismatch source index")
    data=real_host
    require(0<len(data)<150_000_000,"missing/oversized actual original Host log")
    import importlib.util
    neighbor=Path(__file__).with_name("s4_m90.py")
    if not neighbor.is_file():
        neighbor=Path(__file__).with_name("s4_m90_independent_field_audit.py")
    require(neighbor.is_file(),"original matched S4 M90 raw Host checker missing")
    spec=importlib.util.spec_from_file_location("s4_m90_corroboration",neighbor)
    prior=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    audit=prior.inspect_game_host(data,mode)
    m=row["m75"]
    require(audit["session_id"]==row["session_id"] and
            audit["host_pid"]==row["host_pid"] and
            audit["executed_direct"]==m["direct"] and
            audit["executed_scalar"]==m["native_scalar"]+m["generic_scalar"] and
            audit["executed_draws"]==m["executed_draws"] and
            audit["M74_per_Draw_log_count"]==0 and
            audit["M85_route_record_seen"] is False and
            audit["M84_S3_diagnostics_seen"] is False,
            "real original Host receipt diverges from M #53 original field report")
    # Build ID is client/host greeting rather than an M75 field; verify
    # literal build identity presence before claiming same-source session.
    require(row["build_id"].encode() in data,
            "original loaded Host build ID does not match M90 pilot")
    return {
        "schema":"ldb.s4.m91.original-game-Host-recorroboration.v1",
        "M_reported_session":session_id,
        "S4_original_Host_log_sha256":digest(data),
        "S4_reprocessed_original_actual_Host":True,
        "real_footprint":audit,
        "matched_M_issue53_Host_receipt_and_build":True,
        "original_user_client_zip_available_to_S4":False,
        "game_display_P99_ms":None,
        "validated_performance_gain":False,
        "actual_v4_subtype_of_untyped_Direct":None,
    }

def preregister(doc):
    rows=matrix(doc)["rows"]
    C=rows[0]
    V=rows[1]
    require(C["actual_shader_v5_config"] is False and
            V["actual_shader_v5_config"] is True,
            "M91 source pilot confusion")
    return {
      "schema":"ldb.s4.m97.pre-registered-same-source-game-protocol.v1",
      "plan_version":"Remote-DXVK 2.0",
      "baseline_M90_source_build_id":BUILD,
      "frozen_M90_DXVK261_SHA256":DXVK,
      "do_not_remeasure_stale_M86":True,
      "already_observed_M90_pilots":["m90-C-original-pilot","m90-Cv5-original-pilot"],
      "first_gate":"M91 game launch stability / A map-entry / C teardown AV / DXT1 error, do not mix fixes with performance treatment",
      "priority_after_AA":"central #29 / 2026-12-12 11:43Z: first diagnose high-pressure displayed-frame long tails on frozen M90: matched A and C+Shader-v5, optional C only if attributable; M89/M93/M94 variants are STOP / NOT ELIGIBLE",
      "central_latest_dispatch":"https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7650955238",
      "no_runtime_optimization_candidate_approved":True,
      "do_not_build_or_test_M89_M93_M94_in_current_M97":True,
      "do_not_block_M90_baseline_field_on_subnode_research":True,
      "order":[
         {"phase":"noise", "positions":["A","A"],"minimum_pairs":3,
          "reason":"same-source A/A observer noise and recording effect before candidate timing"},
         {"phase":"main", "positions":["A","C+Shader-v5"],"minimum_pairs":5,
          "alternate":"AB/BA launch order, preserve full game+Host restart and same source binaries",
          "start_only_after":"real displayed collector preflight and same-build A/A noise calibration pass"},
         {"phase":"separate-v5-increment", "positions":["C","C+Shader-v5"],"minimum_pairs":5,
          "optional":True,
          "reason":"only if useful for attribution after main A/v5 displayed-frame comparison; do not demand another game round"},
      ],
      "required_same_run_fields":[
          "original client/Host PID, GUID/session/Reset/UID",
          "identical full PE and official DXVK SHA within comparison",
          "original bridge.conf and exact enabled paths",
          "same map, scene view, model count, flashlight, game resolution and settings",
          "original PresentMon real displayed intervals and 0 lost/NA ETW rows",
          "original capture Client PID equals exact game Client PID; selected SwapChainAddress uniquely identified",
          "DisplayTime or MsBetweenDisplayChange screen-time units; never MsBetweenPresents or synthetic FPS",
          "ETW loss zero independently confirmed by original collector fields, otherwise insufficient evidence",
          "actual scene boundaries, >=10s warmup and >=60s measured per scene",
          "no M73/M74 per Draw, API Wait, M85 or M84 sampling in timed runs",
          "Host executed M75 Direct/Scalar; v5 original executed record separately",
          "exact paired run labels, startup/crash/exit, background/foreground parity",
      ],
      "primary_metrics":["on.P99.ms","on.over50ms_per_min"],
      "secondary_metrics":["on.1pct_low_fps","on.mean_fps",
                           "off.P99.ms","empty.P99.ms","sample_loss","input_latency_if_available"],
      "required_improvement_target":{
          "on_P99_reduction_percent":20,
          "on_long_frames_reduction_percent":30,
          "empty_scene_regression_max_percent":3,
          "consistent_paired_direction_fraction_min":0.8,
      },
      "differential_identity_policy":"frozen M90 A/C/v5 MUST use same actual M90 build and official DXVK261 DLL; never pair historical M86 A; do not bring current M89/M93/M94 into M97",
      "original_presented_frame_data_exists_for_current_M90_pilot":False,
      "auto_stop":["unpaired source or settings","new game hang/AV or missing Direct proof",
                   "ETW lost frames or non-display source","Host debug log alters timed path",
                   "stale original A benchmark substituted for M90 A"],
      "current_user_game_perf_verdict":"insufficient_evidence",
      "next_action":"M + S4 share single capture setup; S4 verifies raw displayed frame PID/SwapChain/ETW metric, conducts A/A and A-v5 ABBA, reports P99 and >50ms/min or evidence insufficient",
      "no_extra_independent_S4_install_or_game_test":True,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for cmd in ("matrix","preregister","corroborate"):
        q=sub.add_parser(cmd)
        q.add_argument("--index",type=Path,required=True)
        q.add_argument("--out",type=Path,required=True)
        if cmd=="corroborate":
            q.add_argument("--host-log",type=Path,required=True)
            q.add_argument("--session-id",required=True)
            q.add_argument("--mode",choices=["C","C-Shader-v5"],required=True)
    a=p.parse_args()
    require(not a.out.exists(),"will not overwrite original S4 evidence output")
    doc=parse_index(a.index.read_bytes())
    if a.command=="matrix":result=matrix(doc)
    elif a.command=="preregister":result=preregister(doc)
    else:result=corroborate(doc,a.session_id,a.host_log.read_bytes(),a.mode)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_bytes(dumped(result))
    print("S4_M91_"+a.command.upper()+"_SOURCE_BOUNDED",
          "scope="+result["schema"],"game_gain_not_established")

if __name__=="__main__":
    try:main()
    except (InvalidM91,OSError,ValueError) as e:
        print("S4_M91_FAIL_CLOSED",e,file=sys.stderr)
        raise SystemExit(2)

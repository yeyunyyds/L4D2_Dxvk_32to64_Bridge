#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M105 single-build single-session reset/display evidence join; source neutral."""
import argparse,json,re,math
from pathlib import Path
SCHEMA="ldb.s4.m105.reset-display-join-input.v1"
class Invalid(ValueError):pass
def check(ok,msg):
    if not ok:raise Invalid(msg)
def nat(v):return type(v) is int and v>=0
def yes(v):return v is True
def audit(data):
    check(type(data)==dict and data.get("schema")==SCHEMA,"schema")
    rows=data.get("runs")
    check(type(rows)==list and 1<=len(rows)<=3,"1-3 runs")
    seen=set();out=[]
    for e in rows:
        check(type(e)==dict,"run object")
        name=e.get("run_id");mode=e.get("mode")
        check(type(name)==str and 0<len(name)<=90 and name not in seen,"unique run id")
        seen.add(name);check(mode in ("off","mode0","mode1"),"mode")
        source=e.get("source");reset=e.get("reset");display=e.get("display")
        check(all(type(x)==dict for x in (source,reset,display)),"evidence sections")
        for label in ("client_build_sha256","host_build_sha256","host_d3d9_sha256","client_session","host_session","source_device","host_device"):
            v=source.get(label)
            check(v is None or (type(v)==str and 0<len(v)<=128),"identity "+label)
        for label in ("client_build_sha256","host_build_sha256","host_d3d9_sha256"):
            v=source.get(label)
            check(v is None or bool(re.fullmatch(r"[0-9a-f]{64}",v)),"digest "+label)
        for label in ("host_present_enter","host_present_return","client_present_enter",
                      "client_present_return","physical_display_samples","physical_digest_changes"):
            v=display.get(label);check(v is None or nat(v),"count "+label)
        for label in ("host_present","client_present"):
            a=display.get(label+"_enter");z=display.get(label+"_return")
            check(a is None or z is None or z<=a,"Present return exceeds enter")
        samples=display.get("physical_display_samples");changes=display.get("physical_digest_changes")
        check(samples is None or changes is None or changes<=max(0,samples-1),"invalid display changes")
        for label in ("offer_seen","host_stop_authenticated","host_pool_drained","s3_owner_retired",
                      "ack_verified","backend_reset_once","backend_success_reply_authenticated",
                      "source_legacy_reopened","user_observed_motion","user_observed_frozen",
                      "display_capture_process_attributed","display_capture_swapchain_attributed",
                      "device_identity_verified","continuous_motion_interval_verified"):
            target=reset if label in ("offer_seen","host_stop_authenticated","host_pool_drained",
                      "s3_owner_retired","ack_verified","backend_reset_once",
                      "backend_success_reply_authenticated","source_legacy_reopened") else display
            check(target.get(label) in (None,True,False),"boolean "+label)
        # Latest original M P0: public table zeros and Host Present-return do NOT
        # prove that source is unfrozen or S3 native callbacks have exited.
        phase=reset.get("source_reset_phase")
        check(phase in (None,"Normal","Frozen","HostRevoked"),"source reset phase")
        for label in ("source_active_resources","host_public_resources",
                      "host_outstanding_original_loans","host_pending_native_com_callbacks"):
            v=reset.get(label)
            check(v is None or nat(v),"outstanding count "+label)
        for label in ("actual_fifo_positive_witness","native_com_callbacks_returned"):
            check(reset.get(label) in (None,True,False),"physical witness "+label)
        check(display.get("s1_present_owner_authenticated") in (None,True,False),
              "S1 owner provenance")
        frozen_empty=(phase in ("Frozen","HostRevoked") and
                      reset.get("source_active_resources")==0 and
                      yes(reset.get("source_legacy_reopened")))
        live_pending=(reset.get("host_public_resources")==0 and
                      ((reset.get("host_outstanding_original_loans") or 0)+
                       (reset.get("host_pending_native_com_callbacks") or 0))>0 and
                      yes(reset.get("s3_owner_retired")))
        check(not (yes(display.get("user_observed_motion")) and yes(display.get("user_observed_frozen"))),
              "contradictory user observation")
        build_pair=all(source.get(k) for k in ("client_build_sha256","host_build_sha256","host_d3d9_sha256"))
        same_session=bool(source.get("client_session")) and source.get("client_session")==source.get("host_session")
        same_device=bool(source.get("source_device")) and source.get("source_device")==source.get("host_device") and yes(display.get("device_identity_verified"))
        reset_proof=(all(yes(reset.get(k)) for k in ("offer_seen","host_stop_authenticated",
          "host_pool_drained","s3_owner_retired","ack_verified","backend_reset_once",
          "backend_success_reply_authenticated","source_legacy_reopened")) and
          same_session and same_device and build_pair and
          not frozen_empty and not live_pending)
        motion_proof=(all(yes(display.get(k)) for k in ("user_observed_motion",
          "display_capture_process_attributed","display_capture_swapchain_attributed",
          "continuous_motion_interval_verified")) and samples is not None and
          samples>=3 and changes is not None and changes>=2 and same_device and
          same_session and build_pair and not yes(display.get("user_observed_frozen")))
        if yes(display.get("user_observed_frozen")):stage="VISIBLE_FREEZE_CONFIRMED"
        elif frozen_empty:stage="FROZEN_EMPTY_PREMATURE_LEGACY_REOPEN"
        elif live_pending:stage="PUBLIC_ZERO_PENDING_RETURN_PREMATURE_S3_RETIRE"
        elif not same_session:stage="SAME_SESSION_NOT_PROVEN"
        elif not build_pair:stage="MATCHED_BINARY_BUILD_UNKNOWN"
        elif not same_device:stage="SAME_DISPLAY_DEVICE_NOT_PROVEN"
        elif not reset_proof:stage="RESET_FULL_CHAIN_NOT_PROVEN"
        elif not motion_proof:stage="PRESENT_OR_ACK_NOT_VISUAL_CONTINUITY"
        else:stage="SUBMITTED_RESET_AND_DISPLAY_EVIDENCE_REQUIRES_INDEPENDENT_REVIEW"
        # No self-reported evidence is an independently authenticated game proof.
        out.append({"run_id":name,"mode":mode,"stage":stage,
            "same_session_claim_consistent":same_session,
            "binary_sha256_present":bool(build_pair),"same_device_claim_consistent":same_device,
            "full_reset_claim_chain_present":bool(reset_proof),
            "frozen_empty_reopen_contradiction":bool(frozen_empty),
            "public_zero_pending_return_contradiction":bool(live_pending),
            "s1_present_owner_authenticated":display.get("s1_present_owner_authenticated"),
            "actual_fifo_positive_witness":reset.get("actual_fifo_positive_witness"),
            "native_com_callbacks_returned":reset.get("native_com_callbacks_returned"),
            "display_motion_claim_chain_present":bool(motion_proof),
            "host_present_return":display.get("host_present_return"),
            "ack_alone_is_reset":False,"host_present_return_proves_pixels":False,
            "reset_in_game_independently_proven":False,
            "visible_motion_independently_proven":False,"fps_eligible":False})
    return {"schema":"ldb.s4.m105.reset-display-join-review.v1","runs":out,
       "current_m_reset_game_verified":False,"current_m_visible_frames_verified":False,
       "mode2_allowed":False,"fps_ranking_allowed":False,"m106_approved":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",required=True,type=Path);p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    try:result=audit(json.loads(a.input.read_text(encoding="utf8")));rc=0
    except (ValueError,OSError) as exc:
        result={"schema":"ldb.s4.m105.reset-display-join-review.v1","error":str(exc),
             "stage":"FAIL_CLOSED","m106_approved":False};rc=2
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print("S4_M105_RESET_DISPLAY_JOIN_"+("PASS_REVIEW_ONLY" if rc==0 else "FAIL_CLOSED"))
    return rc
if __name__=="__main__":raise SystemExit(main())

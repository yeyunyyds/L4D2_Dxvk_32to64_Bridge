#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""IPC1 independent paired displayed-frame A/B gate. Does not generate game observations."""
import argparse,json,math,statistics
from pathlib import Path
SCHEMA="ldb.s4.ipc1.display-ab-input.v1"
SCENES=("empty","horde_lights_off","horde_lights_on")
def good_num(x):return type(x) in (int,float) and math.isfinite(x) and x>=0
def q99(x):
    s=sorted(x);return s[max(0,math.ceil(len(s)*.99)-1)]
def calc(run):
    x=run["display_frame_ms"]
    dur=sum(x)/1000
    return {"display_frames":len(x),"duration_s":dur,
            "mean_display_fps":1000/statistics.mean(x),
            "display_frame_p99_ms":q99(x),
            "over_50ms_per_min":sum(v>50 for v in x)*60/dur,
            "client_cpu_mean_percent":run.get("client_cpu_percent"),
            "host_cpu_mean_percent":run.get("host_cpu_percent"),
            "ipc_wait_mean_ms":run.get("ipc_wait_mean_ms")}
def audit(doc):
    if not isinstance(doc,dict) or doc.get("schema")!=SCHEMA:raise ValueError("schema")
    runs=doc.get("runs")
    if not isinstance(runs,list) or not runs:raise ValueError("runs")
    out=[];grouped={}
    for run in runs:
        if type(run)!=dict:raise ValueError("run")
        id=run.get("run_id");arm=run.get("arm");scene=run.get("scene")
        if type(id)!=str or not id or arm not in ("A_v138","B_ipc1","C_v138_native_off") or scene not in SCENES:
            raise ValueError("run identification")
        required=("dxvk_version","dxvk_git_commit","dxvk_binary_sha256","game_quality_profile","mods_fingerprint",
                  "game_map","game_version","client_build_sha256","host_build_sha256",
                  "host_process_bitness","client_process_bitness","native_fastpath_enabled",
                  "display_continuity_verified","native_command_correctness_verified",
                  "source_provenance_verified","game_stable","frame_capture_clock")
        if any(k not in run for k in required):raise ValueError("missing required identity or proof: "+id)
        for k in ("client_build_sha256","host_build_sha256","dxvk_binary_sha256","mods_fingerprint"):
            import re
            if not isinstance(run[k],str) or not re.fullmatch("[a-f0-9]{64}",run[k]):
                raise ValueError("invalid digest "+k)
        if run["dxvk_version"]!="2.6.1":
            raise ValueError("DXVK2.6.1 fixed control required")
        if run["client_process_bitness"]!=32 or run["host_process_bitness"]!=64:
            raise ValueError("wrong actual game architecture")
        if type(run["native_fastpath_enabled"]) is not bool:raise ValueError("native flag")
        for k in ("display_continuity_verified","native_command_correctness_verified",
                  "source_provenance_verified","game_stable"):
            if type(run[k]) is not bool:raise ValueError(k+" must be explicitly confirmed true/false")
        # Observed path hits from this exact process run, not code-presence
        # markers. IPC1 transport may still feed ordinary D3D9 calls.
        paths=run.get("observed_execution_paths")
        if type(paths)!=dict:raise ValueError("actual execution-path counts required")
        for key in ("legacy_command","public_v2","internal_direct","native_shortcut"):
            count=paths.get(key)
            if type(count) is not int or count<0:
                raise ValueError("missing/invalid observed path count: "+key)
        if sum(paths[key] for key in ("legacy_command","public_v2",
                                      "internal_direct","native_shortcut"))==0:
            raise ValueError("zero traced execution paths cannot attest a game run")
        if not run["native_fastpath_enabled"] and paths["native_shortcut"]!=0:
            raise ValueError("native fastpath disabled but observed shortcut hits")
        # These counters characterize backend renderer routing; they do not
        # themselves authenticate transport, frame motion, or physical pixels.
        frames=run.get("display_frame_ms")
        if type(frames)!=list or not frames or any(not good_num(v) or v<=0 for v in frames):
            raise ValueError("actual display frames required")
        for k in ("client_cpu_percent","host_cpu_percent"):
            v=run.get(k)
            if v is not None and (not good_num(v) or v>100):raise ValueError(k)
        w=run.get("ipc_wait_mean_ms")
        if w is not None and not good_num(w):raise ValueError("ipc wait")
        # No caller-supplied FPS / synthetic generated FPS are used.
        m=calc(run)
        valid=all(run[k] is True for k in ("display_continuity_verified",
          "native_command_correctness_verified","source_provenance_verified","game_stable"))
        m.update({"run_id":id,"arm":arm,"scene":scene,"valid_displayed_run":valid,
                  "execution_path_hits":{k:paths[k] for k in ("legacy_command","public_v2",
                         "internal_direct","native_shortcut")},
                  "internal_direct_path_observed":paths["internal_direct"]>0,
                  "legacy_renderer_only":paths["legacy_command"]>0 and
                        paths["public_v2"]==0 and paths["internal_direct"]==0,
                  "exclusion":None if valid else "FROZEN_OR_UNVERIFIED_OR_INCORRECT"})
        out.append(m);grouped.setdefault(scene,[]).append((run,m))
    scene_results={}
    for scene in SCENES:
        pair=[(a,b) for a,b in grouped.get(scene,[]) if a["arm"] in ("A_v138","B_ipc1")]
        arms=[a["arm"] for a,b in pair]
        res={"scene":scene,"comparison_eligible":False,"reason":"MISSING_ALTERNATED_SAME_CONDITION_PAIR",
             "native_fastpath_confounded":None,"paired_fps_delta_pct":None,
             "paired_p99_delta_ms":None,"paired_longframe_delta_per_min":None}
        if len(pair)<4 or arms[:4] not in (
          ["A_v138","B_ipc1","B_ipc1","A_v138"],
          ["B_ipc1","A_v138","A_v138","B_ipc1"]):
            scene_results[scene]=res;continue
        pair=pair[:4]
        base=pair[0][0]
        condition_keys=("dxvk_version","dxvk_git_commit","dxvk_binary_sha256","game_quality_profile",
                        "mods_fingerprint","game_map","game_version","frame_capture_clock")
        if any(any(row.get(k)!=base.get(k) for k in condition_keys) for row,_ in pair):
            res["reason"]="SCENE_MODS_DXVK_OR_CAPTURE_MISMATCH";scene_results[scene]=res;continue
        # Each of the two repeated A and B runs must truly be the same
        # built binaries. Different A vs B hashes are expected.
        repeated={}
        for row,_ in pair:
            key=(row["client_build_sha256"],row["host_build_sha256"])
            repeated.setdefault(row["arm"],set()).add(key)
        if any(len(builds)!=1 for builds in repeated.values()):
            res["reason"]="SAME_ARM_BUILD_HASH_DRIFT";scene_results[scene]=res;continue
        # Short isolated microtests can never become a 60-second long-frame
        # rate or a high-pressure P99 A/B verdict.
        if any(m["duration_s"]<60 for _,m in pair):
            res["reason"]="INSUFFICIENT_DISPLAY_CAPTURE_DURATION";
            scene_results[scene]=res;continue
        native={row["native_fastpath_enabled"] for row,_ in pair}
        if len(native)!=1:
            res["reason"]="NATIVE_FASTPATH_CONFOUND";res["native_fastpath_confounded"]=True
            scene_results[scene]=res;continue
        res["native_fastpath_confounded"]=False
        res["candidate_internal_direct_observed"]=any(m["internal_direct_path_observed"] for r,m in pair if r["arm"]=="B_ipc1")
        res["candidate_legacy_renderer_only"]=all(m["legacy_renderer_only"] for r,m in pair if r["arm"]=="B_ipc1")
        if not all(metric["valid_displayed_run"] for _,metric in pair):
            res["reason"]="FROZEN_UNSTABLE_OR_COMMAND_MISMATCH";scene_results[scene]=res;continue
        # A vs B use mean of per-run measured display-derived values, not simulated FPS.
        A=[m for row,m in pair if row["arm"]=="A_v138"]
        B=[m for row,m in pair if row["arm"]=="B_ipc1"]
        avg=lambda group,key:statistics.mean(m[key] for m in group)
        res.update({"comparison_eligible":True,"reason":"SOURCE_AND_DISPLAY_CLAIMS_ONLY_NOT_INDEPENDENT_GAME_PROOF",
            "paired_fps_delta_pct":100*(avg(B,"mean_display_fps")/avg(A,"mean_display_fps")-1),
            "paired_p99_delta_ms":avg(B,"display_frame_p99_ms")-avg(A,"display_frame_p99_ms"),
            "paired_longframe_delta_per_min":avg(B,"over_50ms_per_min")-avg(A,"over_50ms_per_min"),
            "native_fastpath_state":next(iter(native)),
            "independent_same_build_game_run_verified":False})
        scene_results[scene]=res
    return {"schema":"ldb.s4.ipc1.display-ab-review.v1","runs":out,"scenes":scene_results,
      "high_pressure_fps_improvement_proven":False,"performance_claim_authorized":False,
      "game_package_validated":False,"s2_build_integration_validated":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    try:out=audit(json.loads(a.input.read_text(encoding="utf8")));rc=0
    except (OSError,ValueError) as e:
        out={"schema":"ldb.s4.ipc1.display-ab-review.v1","status":"FAIL_CLOSED",
             "reason":str(e),"performance_claim_authorized":False};rc=2
    a.out.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print("IPC1_S4_AB_REVIEW_ONLY" if rc==0 else "IPC1_S4_AB_FAIL_CLOSED")
    return rc
if __name__=="__main__":raise SystemExit(main())

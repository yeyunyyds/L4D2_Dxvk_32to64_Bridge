#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M75 independent displayed-frame adjudicator; no runtime hooks or FPS fabrication."""
import argparse
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path
import importlib.util

_HOST_SPEC = importlib.util.spec_from_file_location(
    "m75_host_attest", Path(__file__).with_name("m75_host_attest.py"))
_HOST_MODULE = importlib.util.module_from_spec(_HOST_SPEC)
_HOST_SPEC.loader.exec_module(_HOST_MODULE)

_CAPTURE_SPEC = importlib.util.spec_from_file_location(
    "m75_presentmon_import", Path(__file__).with_name("m75_presentmon_import.py"))
_CAPTURE_MODULE = importlib.util.module_from_spec(_CAPTURE_SPEC)
_CAPTURE_SPEC.loader.exec_module(_CAPTURE_MODULE)

SECTIONS = ("empty", "off", "on")
FIELDS = ("frame_id", "section", "frame_us")
SCHEMA = "ldb.m75.input.v1"
PLAN_SHA = "fa736a3f0573ddff3859efc27d78abd5c29d1c2e"

class InvalidEvidence(ValueError):
    pass

def check(ok, why):
    if not ok:
        raise InvalidEvidence(why)

def percentiles(xs, p):
    check(bool(xs), "missing measured frames")
    xs = sorted(xs)
    k = (len(xs)-1)*p/100
    lo = math.floor(k)
    hi = math.ceil(k)
    return xs[lo] + (xs[hi]-xs[lo])*(k-lo)

def read_samples(path):
    check(path.is_file() and path.stat().st_size < 70_000_000, "missing or oversized samples")
    phases = {k:[] for k in SECTIONS}
    ordered = []
    missing = 0
    prev = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        check(reader.fieldnames and set(FIELDS).issubset(reader.fieldnames),
              "expected frame_id,section,frame_us")
        for row in reader:
            check(len(ordered) < 1_500_000, "too many frames")
            try:
                fid = int(row["frame_id"])
                us = float(row["frame_us"])
            except (ValueError, TypeError) as e:
                raise InvalidEvidence("malformed frame record") from e
            phase = row["section"]
            check(phase in phases, "unknown phase")
            check(math.isfinite(us) and 0 < us < 60_000_000, "invalid frametime")
            check(prev is None or fid > prev, "duplicate or out-of-order frame id")
            missing += fid-prev-1 if prev is not None else 0
            prev = fid
            phases[phase].append(us)
            ordered.append(phase)
    check(all(phases.values()), "missing empty/off/on scene samples")
    collapsed = [p for i,p in enumerate(ordered) if i==0 or ordered[i-1]!=p]
    check(collapsed == list(SECTIONS), "scene order is not empty -> off -> on")
    return phases, missing

def summarize_phase(samples):
    excluded = 0
    skipped_us = 0.0
    # First ten seconds of each scene excluded; no unrecorded warmup claims.
    while excluded < len(samples)-1 and skipped_us < 10_000_000:
        skipped_us += samples[excluded]
        excluded += 1
    data = samples[excluded:]
    secs = sum(data)/1e6
    count_long = sum(x > 50_000 for x in data)
    return {"samples":len(data), "total_samples":len(samples),
            "excluded_warmup_frames":excluded,
            "excluded_warmup_seconds":round(skipped_us/1e6,4),
            "seconds":round(secs,5), "long_count":count_long,
            "long_per_minute":count_long*60/secs,
            "p50_ms":percentiles(data,50)/1000,
            "p95_ms":percentiles(data,95)/1000,
            "p99_ms":percentiles(data,99)/1000,
            "measured_fps":len(data)/secs,
            "confirmatory_duration":secs>=60}

def load_run(run,root):
    for key in ("id","pair","position","variant","purpose","capture_source",
                "capture_tool","collector_version","build_sha","package_sha256",
                "conditions_sha256","dxvk_sha256","session_id","client_pid",
                "host_pid","device_id","observer_mode","samples_csv",
                "sample_loss_reported","route"):
        check(key in run and run[key] not in (None,""), "missing field: "+key)
    check(run["purpose"] in ("treatment","calibration","noise"), "unknown purpose")
    check(run["observer_mode"] in ("summary","off"), "unsupported observer mode")
    check(run["variant"] in ("A","B"), "unknown mode")
    check(type(run["position"]) is int and run["position"] in (1,2), "position must be 1 or 2")
    check(run.get("api_wait") is False and run.get("per_draw_text_log") is False,
          "API Wait or per-Draw text logging changes the measured path")
    check(run.get("same_scene_and_graphics") is True, "unmatched visual workload")
    check(run["client_pid"] != run["host_pid"], "x86 Client and x64 Host must differ")
    for name in ("package_sha256","conditions_sha256","dxvk_sha256"):
        value = run[name]
        check(isinstance(value,str) and len(value)==64 and
              set(value.lower())<=set("0123456789abcdef"), "invalid SHA-256: "+name)
    route=run["route"]
    check(type(route) is dict and route.get("source")=="bounded_session_summary",
          "missing real low-overhead Host route summary")
    keys=("direct","native_scalar","generic_scalar","executed_draws","duplicate_uid_count")
    check(all(type(route.get(k)) is int and route[k]>=0 for k in keys),
          "invalid route counters")
    check(route["executed_draws"]>0 and
          sum(route[k] for k in keys[:3])==route["executed_draws"] and
          route["duplicate_uid_count"]==0, "route lost, duplicated or replayed Draws")
    epochs=route.get("reset_epochs")
    check(isinstance(epochs,list) and epochs and epochs[0]==0 and
          epochs==list(range(len(epochs))) and len(epochs)<=17,
          "reset generations must be a bounded contiguous list starting at zero")
    capture = run["capture_source"]
    check(capture in ("presented_frame","present_api"), "unknown capture source")
    check(type(run["sample_loss_reported"]) is int and run["sample_loss_reported"]>=0,
          "explicit missing-sample count required")
    rel = Path(run["samples_csv"])
    check(not rel.is_absolute() and ".." not in rel.parts, "unsafe CSV path")
    data, gaps=read_samples(root/rel)
    count=sum(len(x) for x in data.values())
    lost=run["sample_loss_reported"]+gaps
    filename=root/rel
    # Human-entered route counts are not proof of executed Host commands.
    # Optional raw Host receipt is validated and matched field-by-field.
    host_attestation=None
    display_provenance=None
    if run.get("presentmon_provenance"):
        try:
            display_provenance=_CAPTURE_MODULE.verify_against_original(run,root)
        except _CAPTURE_MODULE.InvalidCapture as exc:
            raise InvalidEvidence("original Presented-frame provenance invalid: "+str(exc)) from exc
    if run.get("host_log"):
        host_path=Path(run["host_log"])
        check(not host_path.is_absolute() and ".." not in host_path.parts,
              "unsafe raw Host log path")
        host_attestation=_HOST_MODULE.validate_attested_route(run, root/host_path)
    return {"host_attestation":host_attestation,
            "display_provenance":display_provenance,
            "id":run["id"],"pair":run["pair"],"position":run["position"],
            "variant":run["variant"],"purpose":run["purpose"],
            "observer_mode":run["observer_mode"], "capture_source":capture,
            "capture_tool":run["capture_tool"], "collector_version":run["collector_version"],
            "build_sha":run["build_sha"], "session_id":run["session_id"],
            "client_pid":run["client_pid"],"host_pid":run["host_pid"],
            "device_id":run["device_id"],"route":route,
            "route_class":"direct" if route["direct"] else "scalar",
            "route_proportions":{k:route[k]/route["executed_draws"] for k in
                                 ("direct","native_scalar","generic_scalar")},
            "sha256":hashlib.sha256(filename.read_bytes()).hexdigest(),
            "common_fingerprints":{k:run[k] for k in
                ("package_sha256","conditions_sha256","dxvk_sha256")},
            "sample_loss":lost/(count+lost),
            "sections":{k:summarize_phase(data[k]) for k in SECTIONS}}

def groups_of_two(rows, purpose):
    groups={}
    for row in rows:
        groups.setdefault(row["pair"],[]).append(row)
    for pair, records in groups.items():
        check(len(records)==2 and {x["position"] for x in records}=={1,2},
              purpose+" pair requires exactly two launch positions")
    return groups

def reduction(a,b,key):
    return 100*(a-b)/a if a>0 else None

def compare_pairs(a,b):
    return {scene:{"p99_reduction_percent":reduction(a["sections"][scene]["p99_ms"],
                                      b["sections"][scene]["p99_ms"],"p99"),
                    "p50_reduction_percent":reduction(a["sections"][scene]["p50_ms"],
                                      b["sections"][scene]["p50_ms"],"p50"),
                    "long_reduction_percent":reduction(a["sections"][scene]["long_per_minute"],
                                      b["sections"][scene]["long_per_minute"],"long"),
                    "p99_A_ms":a["sections"][scene]["p99_ms"],
                    "p99_B_ms":b["sections"][scene]["p99_ms"],
                    "long_A_per_min":a["sections"][scene]["long_per_minute"],
                    "long_B_per_min":b["sections"][scene]["long_per_minute"]}
            for scene in SECTIONS}

def med(values):
    v=[x for x in values if x is not None]
    return round(statistics.median(v),6) if v else None

def analyze(manifest,root):
    check(manifest.get("schema")==SCHEMA and manifest.get("plan_version")=="2.0",
          "plan 2.0 input schema required")
    check(manifest.get("plan_sha")==PLAN_SHA,
          "plan SHA drift: re-read live integration branch before adjudication")
    check(manifest.get("primary_metric")=="displayed_p99_and_gt50ms_per_minute",
          "incorrect primary outcome")
    input_runs=manifest.get("runs",[])
    check(isinstance(input_runs,list) and bool(input_runs), "no evidence")
    rows=[load_run(item,root) for item in input_runs]
    check(len({x["id"] for x in rows})==len(rows), "duplicate session id")
    treatment=[x for x in rows if x["purpose"]=="treatment"]
    check(bool(treatment), "no A/B treatment evidence")
    groups=groups_of_two(treatment,"treatment")
    pair_results=[]
    for i,pair in enumerate(sorted(groups)):
        records=groups[pair]
        check({x["variant"] for x in records}=={"A","B"},"unmatched A/B pair")
        order="".join(x["variant"] for x in sorted(records,key=lambda x:x["position"]))
        check(order==("AB" if i%2==0 else "BA"),"AB/BA launch order not alternated")
        a=next(x for x in records if x["variant"]=="A")
        b=next(x for x in records if x["variant"]=="B")
        aa=a["sections"];bb=b["sections"]
        # Difference-in-differences: the extra flashlight penalty of each
        # version is ON minus OFF, in the same physically-presented time unit.
        did={"p99_flashlight_penalty_A_ms":aa["on"]["p99_ms"]-aa["off"]["p99_ms"],
             "p99_flashlight_penalty_B_ms":bb["on"]["p99_ms"]-bb["off"]["p99_ms"],
             "p99_excess_removed_ms":(aa["on"]["p99_ms"]-aa["off"]["p99_ms"])-
                                     (bb["on"]["p99_ms"]-bb["off"]["p99_ms"]),
             "long_excess_removed_per_minute":
               (aa["on"]["long_per_minute"]-aa["off"]["long_per_minute"])-
               (bb["on"]["long_per_minute"]-bb["off"]["long_per_minute"])}
        pair_results.append({"pair":pair,"order":order,"scenes":compare_pairs(a,b),
                             "flashlight_difference_in_differences":did})
    check(all(x["observer_mode"]=="summary" for x in treatment),
          "timed A/B must use same bounded summary observer")
    check(len({tuple(sorted(x["common_fingerprints"].items())) for x in treatment})==1,
          "different workload/graphics/DXVK across A/B")
    for variant in ("A","B"):
        selected=[x for x in treatment if x["variant"]==variant]
        check(len({x["build_sha"] for x in selected})==1,
              "build changed within identical mode")
        check(len({x["route_class"] for x in selected})==1,
              "route unexpectedly changed within mode")
    expected=manifest.get("expected_route_class",{})
    actual={v:next(x["route_class"] for x in treatment if x["variant"]==v)
            for v in ("A","B")}
    check(expected==actual,"actual Host path does not match declared A/B route")
    route_variation={}
    for variant in ("A","B"):
        selection=[x["route_proportions"] for x in treatment if x["variant"]==variant]
        route_variation[variant]={
            stage:{"min":round(min(x[stage] for x in selection),6),
                   "max":round(max(x[stage] for x in selection),6),
                   "spread":round(max(x[stage] for x in selection)-
                                  min(x[stage] for x in selection),6)}
            for stage in ("direct","native_scalar","generic_scalar")}
    calibration=[]
    noise=[]
    for purpose in ("calibration","noise"):
        subset=[x for x in rows if x["purpose"]==purpose]
        if not subset: continue
        for pair,records in groups_of_two(subset,purpose).items():
            a,b=sorted(records,key=lambda x:x["position"])
            check(a["build_sha"]==b["build_sha"] and
                  a["variant"]==b["variant"] and
                  a["route_class"]==b["route_class"] and
                  a["common_fingerprints"]==b["common_fingerprints"],
                  purpose+" changed build, variant, route or workload")
            if purpose=="calibration":
                check(all(abs(a["route_proportions"][k]-b["route_proportions"][k])<=.01
                          for k in ("direct","native_scalar","generic_scalar")),
                      "observer changed executed Draw route proportions >1%")
                check({a["observer_mode"],b["observer_mode"]}=={"off","summary"},
                      "calibration requires summary vs off")
                enabled=next(x for x in records if x["observer_mode"]=="summary")
                disabled=next(x for x in records if x["observer_mode"]=="off")
                calibration.append({"pair":pair,"on_p99_overhead_percent":
                     100*(enabled["sections"]["on"]["p99_ms"]/
                           disabled["sections"]["on"]["p99_ms"]-1)})
            else:
                check(a["observer_mode"]==b["observer_mode"]=="summary",
                      "noise A/A requires identical observer")
                noise.append({"pair":pair,"on_p99_drift_absolute_percent":
                     100*abs(b["sections"]["on"]["p99_ms"]/
                             a["sections"]["on"]["p99_ms"]-1)})
    medians={scene:{metric:med([p["scenes"][scene][metric] for p in pair_results])
                    for metric in ("p99_reduction_percent","p50_reduction_percent",
                                   "long_reduction_percent")}
             for scene in SECTIONS}
    reasons=[]
    if len(pair_results)<5: reasons.append("need >=5 paired AB/BA trials")
    if any(x["capture_source"]!="presented_frame" for x in rows):
        reasons.append("Present API is not physically presented frame data")
    if any(x["host_attestation"] is None for x in rows):
        reasons.append("missing independently parsed real Host M75 shutdown log")
    if any(x["display_provenance"] is None for x in rows):
        reasons.append("missing independently SHA-matched original display-tracked collector")
    else:
        display_metrics={x["display_provenance"]["display_metric"] for x in rows}
        collector_versions={x["collector_version"] for x in rows}
        if len(display_metrics)!=1:
            reasons.append("mixed actual display interval semantics across matched runs")
        if len(collector_versions)!=1:
            reasons.append("mixed PresentMon collector versions across matched runs")
        if any(not x["display_provenance"]["actual_collector_etw_zero_loss_verified"]
               for x in rows):
            reasons.append("original display collector has unknown ETW loss status")


    if any(x["sample_loss"]>.005 for x in rows):
        reasons.append("capture sample loss exceeds 0.5%")
    if any(not sec["confirmatory_duration"] for x in rows
           for sec in x["sections"].values()):
        reasons.append("need >=60 seconds AFTER warmup per scene in each run")
    if len(calibration)<3 or any(abs(x["on_p99_overhead_percent"])>3 for x in calibration):
        reasons.append("observer overhead unknown or exceeds 3%")
    if actual["A"]==actual["B"]:
        reasons.append("A/B have the same coarse executed Host route class; "
                       "v3 versus texture-v4 (or other same-route feature) "
                       "needs independently executed feature-specific Host receipt")
    if len(noise)<3: reasons.append("need >=3 same-version A/A noise pairs")
    if any(route_variation[variant][stage]["spread"]>.05
           for variant in ("A","B")
           for stage in ("direct","native_scalar","generic_scalar")):
        reasons.append("within-mode executed Host route fractions drift by >5 percentage points")
    improved=[p["scenes"]["on"]["p99_reduction_percent"] for p in pair_results]
    if sum(x>0 for x in improved)<math.ceil(.8*len(improved)):
        reasons.append("P99 paired direction is unstable")
    if medians["on"]["p99_reduction_percent"] is None or medians["on"]["p99_reduction_percent"]<20:
        reasons.append("high-load P99 target of >=20% not met")
    if medians["on"]["long_reduction_percent"] is None or medians["on"]["long_reduction_percent"]<30:
        reasons.append("long frame >50ms per minute target >=30% not met")
    if any(p["scenes"]["empty"]["p50_reduction_percent"] < -3 for p in pair_results):
        reasons.append("empty scene P50 regression exceeds 3%")
    flashlight_did={metric:med([p["flashlight_difference_in_differences"][metric]
                                 for p in pair_results])
                    for metric in ("p99_excess_removed_ms",
                                   "long_excess_removed_per_minute")}
    drift=med([x["on_p99_drift_absolute_percent"] for x in noise])
    if drift is not None and medians["on"]["p99_reduction_percent"] <= drift:
        reasons.append("measured P99 gain does not exceed same-version drift")
    return {"schema":"ldb.m75.review.v1","plan_version":"2.0","plan_sha":PLAN_SHA,
            "scope":"independent M75 review; game capture source is unverified externally",
            "verdict":"candidate_for_M76_review" if not reasons else "insufficient_evidence",
            "reasons":reasons, "pair_count":len(pair_results),
            "pair_results":pair_results,"median_reductions":medians,
            "flashlight_difference_in_differences":flashlight_did,
            "observer_overhead":calibration,"same_version_noise":noise,
            "run_receipts":rows, "observed_routes":actual,
            "within_mode_route_proportions":route_variation,
            "minimum_improvement_direction_fraction":.8,
            "residual_minimal_route_counter_overhead_unknown":True,
            "source_manifest_sha256":hashlib.sha256(json.dumps(
                manifest,sort_keys=True).encode()).hexdigest(),
            "no_game_FPS_claim_without_presented_capture":True}

def one_page(report):
    fmt=lambda x:"n/a" if x is None else ("%.2f%%"%x)
    lines=["# S4 M75 · independent measurement adjudication",
           "", "Plan 2.0 at "+report["plan_sha"],
           "Verdict: "+report["verdict"], "",
           "| Section | Median P99 reduction | >50ms/min reduction | Median P50 reduction |",
           "|---|---:|---:|---:|"]
    for section in SECTIONS:
        d=report["median_reductions"][section]
        lines.append("| "+section+" | "+fmt(d["p99_reduction_percent"])+" | "+
                     fmt(d["long_reduction_percent"])+" | "+
                     fmt(d["p50_reduction_percent"])+" |")
    lines+=["","Flashlight ON-minus-OFF excess removed: "+
            json.dumps(report["flashlight_difference_in_differences"])+".",
            "Paired trials: "+str(report["pair_count"])+
            "; observer calibration pairs: "+str(len(report["observer_overhead"]))+
            "; same-version repeats: "+str(len(report["same_version_noise"]))+".",
            "Observed Host execution routes: "+json.dumps(report["observed_routes"]), "",
            "## Qualification / unknowns",""]
    lines.extend("- "+r for r in report["reasons"])
    if not report["reasons"]:
        lines.append("- Candidate only: M must independently confirm original capture source and reproducible game conditions.")
    lines+=["","No synthetic benchmark, callback-based Present interval or sum of overlapping CPU/GPU stages is treated as an actual displayed-frame improvement.",""]
    return "\n".join(lines)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--out-json",type=Path,required=True)
    p.add_argument("--out-md",type=Path,required=True)
    args=p.parse_args()
    obj=json.loads(args.manifest.read_text(encoding="utf-8"))
    report=analyze(obj,args.manifest.parent)
    args.out_json.parent.mkdir(parents=True,exist_ok=True)
    args.out_md.parent.mkdir(parents=True,exist_ok=True)
    args.out_json.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    args.out_md.write_text(one_page(report),encoding="utf-8")
    print("M75_EVIDENCE",report["verdict"],"pair_count="+str(report["pair_count"]))

if __name__=="__main__":
    main()

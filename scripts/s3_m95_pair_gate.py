#!/usr/bin/env python3
"""S3 M95 read-only fail-closed same-workload comparison gate. No game hooks."""
import argparse, json
from pathlib import Path
REQUIRED=("build_id","dxvk_sha256","scene_fingerprint","graphics_fingerprint","device_behavior_flags","observer_config","frame_provenance","presented_p99_ms","long_frames_per_min","sample_count")
def gate(a,b,ma,mb):
    reasons=[]
    for label,report,manifest in (("A",a,ma),("B",b,mb)):
        if report.get("schema")!="ldb.s3.m90.path-attribution.v1" or not isinstance(report.get("route"),dict) or report.get("problems"):
            reasons.append(label+": missing valid original Host route receipt")
        if not report.get("session_id") or type(report.get("host_pid")) is not int:
            reasons.append(label+": missing Host identity")
        if report.get("m74_hotpath_text_lines") != 0:
            reasons.append(label+": hot Draw logging present or unknown")
        if not isinstance(manifest,dict):
            reasons.append(label+": missing independent measurement manifest")
            continue
        if manifest.get("host_session_id")!=report.get("session_id") or manifest.get("host_pid")!=report.get("host_pid"):
            reasons.append(label+": mismatched measurement provenance")
        for k in REQUIRED:
            if manifest.get(k) is None or (isinstance(manifest.get(k),str) and not manifest[k].strip()):
                reasons.append(label+": unmeasured "+k)
        for k in ("presented_p99_ms","long_frames_per_min"):
            v=manifest.get(k)
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not 0<=v<float("inf"):
                reasons.append(label+": invalid "+k)
        n=manifest.get("sample_count")
        if type(n) is not int or n<2: reasons.append(label+": insufficient samples")
        if manifest.get("frame_provenance")!="presented-physical": reasons.append(label+": non-physical frame evidence")
    if isinstance(ma,dict) and isinstance(mb,dict):
        for k in REQUIRED[:7]:
            if k not in ma or k not in mb or ma[k]!=mb[k]: reasons.append("pair: unmatched "+k)
    if a.get("session_id")==b.get("session_id"):reasons.append("pair: repeated session")
    return {"schema":"ldb.s3.m95.pair-gate.v1","eligible_for_same_load_comparison":not reasons,
       "reasons":sorted(set(reasons)),
       "p99_delta_ms_b_minus_a":mb["presented_p99_ms"]-ma["presented_p99_ms"] if not reasons else None,
       "long_frames_delta_per_min_b_minus_a":mb["long_frames_per_min"]-ma["long_frames_per_min"] if not reasons else None,
       "causal_speedup_established":False,
       "scope":"Eligibility only; S4 ABBA/A-A noise and regression checks still required."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("report-a","report-b","manifest-a","manifest-b"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    docs=[json.loads(getattr(args,n).read_text(encoding="utf-8")) for n in ("report_a","report_b","manifest_a","manifest_b")]
    out=gate(*docs);s=json.dumps(out,indent=2,sort_keys=True)+"\n"
    if args.out:args.out.write_text(s,encoding="utf-8")
    else:print(s,end="")
    return 0 if out["eligible_for_same_load_comparison"] else 2
if __name__=="__main__":raise SystemExit(main())

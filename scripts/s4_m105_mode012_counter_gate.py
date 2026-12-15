#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M105 Mode0/1/2 independent counter consistency gate.

Reviews immutable source-declared counters. This cannot authenticate the native
emitter, displayed pixels, or gameplay. Nothing in this script emits per-Draw logs.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "ldb.s4.m105.mode012-counters.v1"
REVIEW = "ldb.s4.m105.mode012-review.v1"
MODES = (0, 1, 2)
FIELDS = (
    "client_draw_total", "client_eligible", "client_fast_sent",
    "client_legacy_sent", "client_fallback", "host_fast_received",
    "host_fast_delivered", "dxvk_fast_consumed", "dxvk_fast_executed",
)
REASONS = ("unsupported_state", "resource_invalid", "sync_boundary", "capacity", "capability_mismatch", "other")
SHA = re.compile(r"[a-f0-9]{64}\Z")
GIT_SHA1 = re.compile(r"[a-f0-9]{40}\Z")
RAW_FILES = {
    "client.log":"client_log_sha256",
    "host.log":"host_log_sha256",
    "dxvk.log":"dxvk_log_sha256",
    "client32.dll":"client_pe_sha256",
    "host64.exe":"host_pe_sha256",
    "dxvk-d3d9.dll":"dxvk_pe_sha256",
}
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,128}\\Z")
GUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\Z")

def require(v, reason):
    if not v:
        raise ValueError(reason)

def integer(v):
    return type(v) is int and v >= 0

def check_original_files(raw_root, run_id, row):
    require(SAFE_ID.fullmatch(run_id) is not None, "unsafe run path")
    root = Path(raw_root).resolve()
    base = (root / run_id).resolve()
    require(base.parent == root and base.is_dir(), "missing original run directory")
    for filename, field in RAW_FILES.items():
        file = base / filename
        require(file.is_file() and not file.is_symlink(), "missing/non-native raw: "+filename)
        require(file.stat().st_size > 0, "empty raw: "+filename)
        observed = hashlib.sha256(file.read_bytes()).hexdigest()
        require(observed == row[field], "real original file SHA mismatch: "+field)
    return True

def audit(doc, raw_root=None):
    require(type(doc) is dict and doc.get("schema") == SCHEMA, "schema")
    runs = doc.get("runs")
    require(type(runs) is list and len(runs) > 0, "runs")
    result = []
    identities = {}
    package_identity = None
    for row in runs:
        require(type(row) is dict, "run object")
        mode = row.get("mode")
        require(type(mode) is int and mode in MODES, "mode")
        run_id = row.get("run_id")
        require(type(run_id) is str and run_id and len(run_id) <= 128, "run_id")
        require((mode,run_id) not in identities, "duplicate run")
        identities[(mode,run_id)] = True
        require(SAFE_ID.fullmatch(run_id) is not None, "unsafe run_id")
        require(type(row.get("session_guid")) is str and GUID.fullmatch(row["session_guid"].lower()), "GUID")
        require(type(row.get("source_commit")) is str and
                GIT_SHA1.fullmatch(row["source_commit"]), "invalid source Git SHA-1")
        for k in ("client_pe_sha256","host_pe_sha256","dxvk_pe_sha256",
                  "client_log_sha256","host_log_sha256","dxvk_log_sha256"):
            require(type(row.get(k)) is str and SHA.fullmatch(row[k]), "invalid "+k)
        require(row.get("dxvk_version")=="2.6.1", "only official 2.6.1 candidate")
        current_package = tuple(row[k] for k in (
            "source_commit", "client_pe_sha256", "host_pe_sha256", "dxvk_pe_sha256"))
        if package_identity is None:
            package_identity = current_package
        require(package_identity == current_package,
                "different binaries across Mode0/1/2 cannot be paired")
        require(row.get("client_bits")==32 and row.get("host_bits")==64,"x86/x64 mismatch")
        require(type(row.get("source_path_observed")) is bool, "runtime source flag absent")
        counters=row.get("counters")
        require(type(counters) is dict, "missing three-end counters")
        for field in FIELDS:
            require(integer(counters.get(field)), "missing/invalid count "+field)
        reasons=row.get("fallback_reasons")
        require(type(reasons) is dict and set(reasons)==set(REASONS), "fallback reasons")
        require(all(integer(reasons[k]) for k in REASONS), "bad fallback count")
        total=counters["client_draw_total"]
        eligible=counters["client_eligible"]
        fast=counters["client_fast_sent"]
        legacy=counters["client_legacy_sent"]
        fallback=counters["client_fallback"]
        require(eligible<=total, "eligible > total")
        require(total==fast+legacy, "client draw partition mismatch")
        require(fallback<=eligible-fast, "fallback exceeds eligible unsent")
        require(sum(reasons.values())==fallback, "fallback reason sum mismatch")
        require(fast<=eligible, "fast sent exceeds eligible")
        require(fast==0 or row["source_path_observed"],
                "fast hit counters without observed runtime source route")
        # The real original Client disarms V2 after Reset/ResetEx and its
        # CreateDevice Offer is one-shot. A configured Mode2 is not a
        # post-Reset fastpath proof. Partition counter snapshots by epoch.
        phase=row.get("draw_phase")
        require(phase in ("before_reset", "after_reset", "no_reset"), "draw phase absent")
        boundary=row.get("reset_boundary_observed")
        require(type(boundary) is bool, "Reset boundary observation absent")
        require((phase=="after_reset")==boundary or
                (phase=="before_reset" and boundary),
                "inconsistent Reset epoch partition")
        for name in ("new_original_offer_verified","new_host_owner_epoch_verified",
                     "postreset_client_ready_verified"):
            require(type(row.get(name)) is bool, "missing epoch evidence: "+name)
        if phase=="after_reset" and fast:
            require(row["new_original_offer_verified"] and
                    row["new_host_owner_epoch_verified"] and
                    row["postreset_client_ready_verified"],
                    "post-Reset Fast Draw without new authenticated V2 epoch")
        # Pre-Reset fast counts may only originate from the initial authenticated
        # CreateDevice epoch; after-reset rearm must not inherit old credentials.
        # A host receive can be ahead of retirement, but execution must not
        # exceed delivered count at this bounded snapshot.
        host_in=counters["host_fast_received"]
        delivered=counters["host_fast_delivered"]
        consumed=counters["dxvk_fast_consumed"]
        executed=counters["dxvk_fast_executed"]
        require(executed<=consumed<=delivered<=host_in<=fast,
                "three-end fast monotonic conservation violated")
        # Mode0 is a genuinely inactive route; Mode1 strictly one eligible
        # fast Draw maximum. Mode2 permits continuous, never assumes it.
        require(mode!=0 or fast==host_in==delivered==consumed==executed==0,
                "Mode0 must have zero new path hits")
        require(mode!=1 or fast<=1, "Mode1 sent more than one eligible Draw")
        unretired=fast-executed
        require(unretired==0 or row.get("snapshot_kind")=="inflight",
                "missing completion for terminal snapshot")
        require(row.get("snapshot_kind") in ("inflight","terminal"),"snapshot kind")
        require(type(row.get("counter_sampling_overhead_calibrated")) is bool,
                "sampling overhead must be stated")
        raw_sha_checked = check_original_files(raw_root,run_id,row) if raw_root is not None else False
        result.append({
            "run_id":run_id,"mode":mode, "session_guid":row["session_guid"].lower(),
            "fast_sent":fast,"fast_executed":executed,"unretired_fast":unretired,
            "coverage_pct":(100*fast/total if total else None),
            "path_consistency":"COUNTER_CONSISTENT_SELF_REPORTED",
            "draw_phase":phase,
            "new_authenticated_epoch_declared":phase=="after_reset" and
                all(row[k] for k in ("new_original_offer_verified",
                "new_host_owner_epoch_verified","postreset_client_ready_verified")),
            "mode1_one_hit_observed_in_counters":mode==1 and executed==1,
            "mode2_continuous_hits_observed_in_counters":mode==2 and executed>1,
            "displayed_pixels_independently_verified":False,
            "raw_native_log_hashes_independently_verified":raw_sha_checked,
        })
    return {"schema":REVIEW,"status":"SOURCE_DECLARED_COUNTER_REVIEW_ONLY",
            "runs":result,"new_draw_path_native_execution_proven":False,
            "actual_game_display_proven":False,
            "fps_p99_comparison_eligible":False,"player_ready":False,
            "performance_claim_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--raw-dir",type=Path,default=None,
                   help="Optional source raw files organized as RUN_ID/client.log etc; all six hashes required")
    a=p.parse_args()
    try:
        r=audit(json.loads(a.input.read_text(encoding="utf-8")), raw_root=a.raw_dir)
        rc=0
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:
        r={"schema":REVIEW,"status":"FAIL_CLOSED","reason":str(exc),
           "performance_claim_authorized":False,"player_ready":False}
        rc=2
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(r["status"])
    return rc

if __name__=="__main__":
    raise SystemExit(main())

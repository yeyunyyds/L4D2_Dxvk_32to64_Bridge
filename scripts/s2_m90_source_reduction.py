#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 M90: conservative *offline* source reduction feasibility ledger.

Two distinct evidence tiers:
(1) exact real FR6 summary lines (no per-call correlation);
(2) optional ordered source event JSONL, for adversarial scenario exploration.
Neither tier authorizes deleting an original Client IPC record.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

# Resolve the adjacent existing M87/FR6 parser even when unit-test runners
# load this file with importlib rather than invoking it as a direct script.
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze_s2_fr3_client_log as fr6

SCHEMA = "ldb.s2.m90.source-reduction.v1"
TRACE = "ldb.s2.m90.source-events.v1"
# Exact composed S1+C62+M79+S3 official-2.6.1 DXVK DLL genuinely loaded
# by the M87 CI. A mere marketing version label is not provenance.
M87_DXVK_SHA256 = "21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
FAMILIES = fr6.FAMILIES
SHADERS = frozenset(FAMILIES[:-1])
BARRIERS = frozenset((
    "Draw", "Present", "GetState", "StateBlockCapture", "StateBlockApply",
    "Reset", "DeviceLost", "ResourceDestroy", "ResourceRecreate",
    "Reply", "Unknown", "UIDGap", "PartialCoverage", "ValidationError"
))
OUTCOMES = frozenset(("existing_skipped", "queued", "unknown"))
DISPATCHES = frozenset(("generic", "native"))
SKIP_BRANCHES = frozenset(("VS_FLOAT_EARLY_A", "VS_FLOAT_EARLY_B"))
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
U32 = (1 << 32)-1

def need(ok, message):
    if not ok:
        raise ValueError("S2 M90 fail closed: "+message)

def nonnegative(value):
    return type(value) is int and 0 <= value <= U32

def family_empty():
    return {
        "raw_original_api":0, "existing_client_filtered":0,
        "generic_queued":0, "native_queued":0,
        "physically_published_records_for_family":None,
        "unknown_or_failed":0,
        "confirmed_source_elided":0,
        "conditionally_equal_state_not_proven_elidable":0,
        "additional_provably_elidable":0,
    }

def summary_mode(text, receipt=None):
    source = fr6.analyze(text, receipt)
    result={}
    for family in FAMILIES:
        current=source["source_op"][family]
        result[family]={
            "raw_original_api":current["raw"],
            "existing_client_filtered":current["existingSkipped"],
            "generic_queued":current["queued"],
            "native_queued":None,
            "physically_published_records_for_family":None,
            "unknown_or_failed":None,
            "confirmed_source_elided":current["existingSkipped"],
            "conditionally_equal_state_not_proven_elidable":None,
            "additional_provably_elidable":0,
        }
    return {
        "schema":SCHEMA, "evidence_tier":"real_fr6_cumulative_not_atomic",
        "source_build_id":source["source_build_id"],
        "client_pid":source["last_checkpoint"]["client_pid"],
        "checkpoint_count":source["summary_count"],
        "family":result,
        "sample_delta":source["delta_between_first_and_last"],
        "physical_blocks_all_client_writers":source["last_cumulative"]["physical_blocks"],
        "physical_bytes_all_client_writers":source["last_cumulative"]["physical_bytes"],
        "confirmed_extra_elision_total":0,
        "extra_elision_proven":False,
        "unattributed_residual_is_known":False,
        "observer_self_overhead_ns":None,
        "game_fps":None,
        "note":(
            "Existing VSFloat early return is already filtered, not new savings. "
            "Queued counts are GENERIC only; native texture has no FR6 queued hook. "
            "Raw/filtered/queued/PSCS blocks have different synchronization and "
            "failure domains. Never subtract them to claim safe elision."
        )
    }

def allowed(obj, required, optional=()):
    need(isinstance(obj,dict),"every event must be an object")
    need(set(required)<=set(obj), "missing event keys "+str(sorted(set(required)-set(obj))))
    need(set(obj)<=set(required)|set(optional),
         "unrecognized event keys "+str(sorted(set(obj)-set(required)-set(optional))))

def events_mode(text):
    lines=[(i,json.loads(s)) for i,s in enumerate(text.splitlines(),1) if s.strip()]
    need(bool(lines),"ordered event ledger is empty")
    _,session=lines[0]
    allowed(session,{"kind","schema","client_pid","source_build_id",
                     "backend","dxvk_sha256"})
    need(session["kind"]=="session" and session["schema"]==TRACE,
         "no exact source-events schema header")
    need(nonnegative(session["client_pid"]) and session["client_pid"]>0,
         "Client PID missing")
    need(session["backend"]=="official-dxvk-2.6.1" and
         session["dxvk_sha256"]==M87_DXVK_SHA256,
         "mixed/non-pinned official 2.6.1 DXVK trace refused")
    need(isinstance(session["source_build_id"],str) and
         session["source_build_id"].startswith("ldb-pscs-c53-host+"),
         "M87 compiled build identity missing")
    counts={k:family_empty() for k in FAMILIES}
    windows={} # (device, epoch, family, exact slot/range) -> payload identity
    seq=0
    previous_call_id=-1
    epoch={}
    previous_uid={} # per-device sequence; gaps are hidden commands/barriers
    barriers={name:0 for name in sorted(BARRIERS)}
    candidate_reasons={}
    for line_number,item in lines[1:]:
        kind=item.get("kind") if isinstance(item,dict) else None
        if kind=="barrier":
            allowed(item,{"kind","seq","type","device","reset_epoch"})
            need(item["type"] in BARRIERS,"unknown barrier MUST be Unknown")
        elif kind=="api":
            allowed(item,{"kind","seq","call_id","family","device",
                          "reset_epoch","outcome"},
                          {"start","count","digest","slot","resource_id",
                           "resource_epoch","uid","dispatch","skip_branch",
                           "hresult"})
            need(item["family"] in FAMILIES,"unknown seven-family event")
            need(item["outcome"] in OUTCOMES,"invalid API terminal outcome")
        else:
            raise ValueError(f"S2 M90 fail closed: unknown ledger kind at line {line_number}")
        need(nonnegative(item["seq"]) and item["seq"]==seq+1,
             "missing/duplicate/out-of-order source event sequence")
        seq=item["seq"]
        device=item["device"]
        stage=item["reset_epoch"]
        need(nonnegative(device) and nonnegative(stage),
             "device/Reset epoch invalid")
        old_epoch=epoch.get(device)
        if old_epoch is None:
            epoch[device]=stage
        else:
            need(stage==old_epoch or
                 (kind=="barrier" and item["type"]=="Reset" and stage==old_epoch+1),
                 "Reset epoch changed without explicit Reset barrier")
            epoch[device]=stage
        if kind=="barrier":
            barriers[item["type"]]+=1
            # Even unrelated device operations may alter host/uid ordering:
            # restrict to the same device but reset all witnesses on UID gaps.
            for k in list(windows):
                if k[0]==device:
                    windows.pop(k)
            previous_uid.pop(device,None)
            continue
        call_id=item["call_id"]
        need(nonnegative(call_id) and call_id>previous_call_id,
             "duplicate/regressing original API call_id")
        previous_call_id=call_id
        family=item["family"]
        c=counts[family]
        c["raw_original_api"]+=1
        outcome=item["outcome"]
        if outcome=="existing_skipped":
            need(family=="vsF" and item.get("skip_branch") in SKIP_BRANCHES,
                 "only two SOURCE-CONFIRMED VSFloat existing skips are countable")
            need("uid" not in item and "dispatch" not in item,
                 "already skipped original command cannot possess queued UID")
            c["existing_client_filtered"]+=1
            c["confirmed_source_elided"]+=1
            # An already skipped API never proves a NEW suppression.
            continue
        need("skip_branch" not in item,"non-skip cannot claim existing branch")
        if outcome=="unknown":
            need("uid" not in item and "dispatch" not in item,
                 "unknown/failure cannot claim a successful queued record")
            c["unknown_or_failed"]+=1
            for k in list(windows):
                if k[0]==device:windows.pop(k)
            previous_uid.pop(device,None)
            continue
        need(item.get("dispatch") in DISPATCHES and nonnegative(item.get("uid")),
             "published command requires actual known dispatch and original UID")
        c[item["dispatch"]+"_queued"]+=1
        uid=item["uid"]
        last=previous_uid.get(device)
        if last is not None and uid!=((last+1)&U32):
            barriers["UIDGap"]+=1
            for k in list(windows):
                if k[0]==device:windows.pop(k)
        previous_uid[device]=uid
        key=None
        identity=None
        if family in SHADERS:
            start=item.get("start")
            span=item.get("count")
            digest=item.get("digest")
            if (nonnegative(start) and type(span) is int and 0<span<=4096
                and start+span<=4096 and isinstance(digest,str)
                and SHA256.fullmatch(digest)):
                # Digest equality alone is a *candidate*, never byte proof.
                key=(device,stage,family,start,span)
                identity=digest
        else:
            slot=item.get("slot")
            resource=item.get("resource_id")
            generation=item.get("resource_epoch")
            if (nonnegative(slot) and nonnegative(resource)
                and nonnegative(generation)):
                # An observed stable resource *generation* is essential.
                key=(device,stage,family,slot)
                identity=(resource,generation)
        if key is None:
            c["unknown_or_failed"]+=0 # still queued, identity attribution unknown
            candidate_reasons["missing_exact_state_or_resource_generation"]=(
                candidate_reasons.get("missing_exact_state_or_resource_generation",0)+1)
            for k in list(windows):
                if k[0]==device:windows.pop(k)
            continue
        if key in windows and windows[key]==identity:
            c["conditionally_equal_state_not_proven_elidable"]+=1
        windows[key]=identity
        # A partial Shader register write cannot certify other regions.
        # Preserve other *exact* regions only when they do not overlap.
        if family in SHADERS:
            for other in list(windows):
                if other==key or other[:3]!=(device,stage,family):continue
                a,b=other[3],other[4]
                if max(a,key[3])<min(a+b,key[3]+key[4]):
                    windows.pop(other)
    for family,c in counts.items():
        # Every API has EXACTLY one terminal outcome, including unknown.
        need(c["raw_original_api"]==
             c["existing_client_filtered"]+c["generic_queued"]+
             c["native_queued"]+c["unknown_or_failed"],
             "nonpartitioning source outcomes for "+family)
    return {
        "schema":SCHEMA, "evidence_tier":"ordered_offline_event_ledger_not_live_proof",
        "source_build_id":session["source_build_id"],
        "client_pid":session["client_pid"],
        "family":counts,
        "barriers":{k:v for k,v in barriers.items() if v},
        "uninterpretable_queued_state_records":candidate_reasons,
        "confirmed_extra_elision_total":0,
        "extra_elision_proven":False,
        "physical_bytes_all_client_writers":None,
        "observer_self_overhead_ns":None,
        "game_fps":None,
        "note":(
            "Exact-state candidates remain on the original wire. D3D9 HRESULT, "
            "UID/reply equivalence, StateBlock, Get*, partial writes, resource "
            "lifetime and Reset are NOT certified by an offline event ledger; "
            "additional provably safe deletion is therefore ZERO."
        )
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fr6-log",type=Path)
    p.add_argument("--source-events",type=Path)
    p.add_argument("--build-info",type=Path)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    need(bool(args.fr6_log) != bool(args.source_events),
         "provide exactly one FR6 log or ordered events input")
    if args.fr6_log:
        receipt=json.loads(args.build_info.read_text(encoding="utf-8")) if args.build_info else None
        result=summary_mode(args.fr6_log.read_text(encoding="utf-8",errors="replace"),receipt)
    else:
        need(args.build_info is None,
             "synthetic offline event ledger must not inherit an unrelated compiled build receipt")
        result=events_mode(args.source_events.read_text(encoding="utf-8"))
    output=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if args.out:
        args.out.write_text(output,encoding="utf-8")
    else:
        print(output,end="")

if __name__=="__main__":
    main()

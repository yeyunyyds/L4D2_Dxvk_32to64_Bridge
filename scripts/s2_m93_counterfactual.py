#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 M93 read-only Shader partial-overwrite/Texture slot counterfactual.

No actual command is suppressed. A structural overwrite in an ordered
source-only fixture is NOT sufficient to preserve D3D9 HRESULT, StateBlock,
resource lifetime, UID, Host execution or reply. For real FR6 cumulative logs,
candidate and undecidable counts remain NULL when Native source is missing.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import s2_m90_source_reduction as base

SCHEMA="ldb.s2.m93.counterfactual.v1"
MAX_WINDOW_CALLS=4096
MAX_WINDOW_WRITES=32768

def ledger(text):
    # Existing M90 parser has strict original session provenance, actual UID
    # continuity/barrier/epoch rules and explicit original outcome partition.
    observed=base.events_mode(text)
    data=[json.loads(l) for l in text.splitlines() if l.strip()][1:]
    families=base.FAMILIES
    candidates={k:set() for k in families}
    overwritten={k:set() for k in families}
    stale_count=0
    capacity=0
    # Any local read/StateBlock/Reset/Draw/Present/Reply/unknown kills all
    # structural witnesses; no cross-device alias or resource epoch inference.
    shaders=[]
    textures={}
    last_uid={}
    epoch={}
    writes=0
    def fence():
        nonlocal writes
        shaders.clear();textures.clear();writes=0
    for e in data:
        op=e["kind"]
        if op=="barrier":
            fence()
            last_uid.pop(e["device"],None)
            epoch[e["device"]]=e["reset_epoch"]
            continue
        if e["outcome"]=="existing_skipped":continue
        if e["outcome"]!="queued":
            fence();last_uid.pop(e["device"],None)
            continue
        device=e["device"];uid=e["uid"]
        old=last_uid.get(device)
        if old is not None and uid != ((old+1)&base.U32):
            stale_count+=1
            fence()
        last_uid[device]=uid
        stage=e["reset_epoch"]
        if device in epoch and epoch[device]!=stage:
            fence()
        epoch[device]=stage
        family=e["family"]
        if len(shaders)+len(textures)>=MAX_WINDOW_CALLS:
            capacity+=1;fence()
        if family in base.SHADERS:
            start=e.get("start");count=e.get("count")
            digest=e.get("digest")
            if (not base.nonnegative(start) or
                type(count) is not int or count<=0 or
                start+count>4096 or
                not isinstance(digest,str) or
                base.SHA256.fullmatch(digest) is None):
                fence();continue
            if writes+count>MAX_WINDOW_WRITES:
                capacity+=1;fence()
            current=set(range(start,start+count))
            # Complete register overwrite before a barrier is a structural
            # shadow candidate, never proven to be a safely deleted D3D9 call.
            for prev in shaders:
                if (prev["device"],prev["epoch"],prev["family"])!=(
                    device,stage,family):
                    continue
                if prev["live"]:
                    prev["live"].difference_update(current)
                    if not prev["live"]:
                        overwritten[family].add(prev["call_id"])
                        candidates[family].add(prev["call_id"])
            shaders.append(dict(call_id=e["call_id"],device=device,epoch=stage,
                                family=family,live=current))
            writes+=count
        elif family=="tex":
            slot=e.get("slot")
            rid=e.get("resource_id")
            generation=e.get("resource_epoch")
            if not (base.nonnegative(slot) and
                    base.nonnegative(rid) and
                    base.nonnegative(generation)):
                fence();continue
            key=(device,stage,slot)
            prev=textures.get(key)
            if prev is not None:
                # Identity/epoch are observed by SOURCE only. Even a repeated
                # bind has COM lifetime, GetTexture/StateBlock/HRESULT caveats.
                if prev["resource_epoch"]==generation:
                    overwritten["tex"].add(prev["call_id"])
                    candidates["tex"].add(prev["call_id"])
                else:
                    # Changed resource generation => ambiguous COM lifetime:
                    # never allow cross-generation structural source elision.
                    fence()
            textures[key]=dict(call_id=e["call_id"],
                               resource_id=rid,resource_epoch=generation)
    result={}
    for family in families:
        c=observed["family"][family]
        queued=c["generic_queued"]+c["native_queued"]
        source_unknown=c["unknown_or_failed"]
        own=candidates[family]
        result[family]={
            "raw_api_denominator":c["raw_original_api"],
            "existing_original_skips":c["existing_client_filtered"],
            "queued_denominator":queued,
            "generic_queued":c["generic_queued"],
            "native_queued":c["native_queued"],
            "source_failed_or_unknown":source_unknown,
            "structurally_overwritten_candidates":len(overwritten[family]),
            "conditional_state_candidates_union":len(own),
            "additional_provably_safe_to_delete":0,
            "candidate_semantically_undecidable":len(own),
            "all_queued_safe_to_delete_undecidable":queued,
            "outside_current_structural_candidate":queued-len(own),
            "candidate_fraction_of_queued":len(own)/queued if queued else None,
        }
    return {
       "schema":SCHEMA,
       "provenance":"bounded_offline_source_event_fixture_not_game",
       "backend_sha256":base.M87_DXVK_SHA256,
       "family":result,
       "unknown_missing_original_UID_gap_intervals":stale_count,
       "unknown_capacity_fences":capacity,
       "sum_raw_original_api":sum(v["raw_api_denominator"] for v in result.values()),
       "sum_queued_denominator":sum(v["queued_denominator"] for v in result.values()),
       "sum_conditional_structural_candidates":sum(
           v["conditional_state_candidates_union"] for v in result.values()),
       "new_semantically_proven_deletions":0,
       "truly_correlated_host_consumes":None,
       "game_fps":None,"actual_game_p99":None,
       "note":"A covered/full-overwritten setter is only a structural candidate. "
              "No per-call HRESULT/Host successful reply/StateBlock/COM lifetime "
              "proof => ALL queued records must be preserved, in the exact UID order."
    }

def real_summary(text,receipt=None):
    original=base.summary_mode(text,receipt)
    families={}
    for name,rec in original["family"].items():
        families[name]={
           "raw_api_denominator":rec["raw_original_api"],
           "existing_original_skips":rec["existing_client_filtered"],
           "generic_queued":rec["generic_queued"],
           "native_queued":None,
           "queued_denominator":None,
           "source_failed_or_unknown":None,
           "structurally_overwritten_candidates":None,
           "conditional_state_candidates_union":None,
           "additional_provably_safe_to_delete":0,
           "candidate_semantically_undecidable":None,
           "all_queued_safe_to_delete_undecidable":None,
           "outside_current_structural_candidate":None,
           "candidate_fraction_of_queued":None,
        }
    return {
      "schema":SCHEMA,"provenance":"actual_M87_fr6_aggregate_not_complete_events",
      "source_build_id":original["source_build_id"],
      "client_pid":original["client_pid"],
      "family":families,
      "sum_raw_original_api":sum(v["raw_api_denominator"] for v in families.values()),
      "sum_queued_denominator":None,
      "sum_conditional_structural_candidates":None,
      "new_semantically_proven_deletions":0,
      "truly_correlated_host_consumes":None,
      "game_fps":None,"actual_game_p99":None,
      "note":"FR6 aggregate cannot derive same-session per-call Native publish, "
             "UID/reply, Shader overlap or resource-lifetime state. "
             "All missing quantities remain null, never fabricated zeros.",
    }

def main():
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-events",type=Path)
    group.add_argument("--fr6-log",type=Path)
    p.add_argument("--build-info",type=Path)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    if a.source_events:
        if a.build_info:raise ValueError("synthetic ledger cannot borrow a real Build ID")
        result=ledger(a.source_events.read_text(encoding="utf-8"))
    else:
        receipt=json.loads(a.build_info.read_text(encoding="utf-8")) if a.build_info else None
        result=real_summary(a.fr6_log.read_text(encoding="utf-8"),receipt)
    data=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if a.out:
        if a.out.exists():raise ValueError("refuse overwrite original evidence")
        a.out.write_text(data,encoding="utf-8")
    else:print(data,end="")

if __name__=="__main__":main()

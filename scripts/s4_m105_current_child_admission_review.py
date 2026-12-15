#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 source-bound narrow next-Offer child admission, independent of real display.

The Host prints CURRENT_CHILD_ADMITTED BEFORE S3 install and original 80B ACK.
A green child marker is NOT a game rearm or a successful Present/pixel witness.
"""
import argparse
import hashlib
import json
from pathlib import Path
from s4_m105_real_game_result5_evidence import (
    parse_one, PREFLIGHT, ROOT, SCOPE, CLIENT, require, HEX,
)

SCHEMA="ldb.s4.m105.current-child-admission-input.v1"
OUT="ldb.s4.m105.current-child-admission-review.v1"
MARK="M105_M_GAME_HOST_NEXT_FFFD_CURRENT_CHILD_ADMITTED"

def audit(receipt,client_bytes,host_bytes):
    require(type(receipt) is dict and receipt.get("schema")==SCHEMA, "schema")
    require(receipt.get("mode") == 0 and
            receipt.get("actual_original_game_session") is True,
            "only real-game Mode0 source scope")
    for k,raw in (("client_log_sha256",client_bytes),
                  ("host_log_sha256",host_bytes)):
        x=receipt.get(k)
        require(type(x) is str and HEX.fullmatch(x) and
                x==hashlib.sha256(raw).hexdigest(),"native log SHA mismatch: "+k)
        require(0<len(raw)<=50_000_000,"missing/oversized native log")
    c=client_bytes.decode("utf-8",errors="replace")
    h=host_bytes.decode("utf-8",errors="replace")
    uid=receipt.get("next_offer_uid")
    require(type(uid) is int and 0<uid<2**32,"original UID absent")
    child=parse_one(h,MARK,required=True)
    reject=parse_one(h,ROOT,required=True)
    scope=parse_one(h,SCOPE,required=True)
    pre=parse_one(h,PREFLIGHT,required=True)
    require(all(x.get("uid")==uid for x in (child,reject,scope)) and
            pre.get("real_original_uid")==uid and
            pre.get("expected_epoch")==2,"foreign/incorrect original FIFO UID")
    require(reject.get("snapshot_ready")==1 and
            reject.get("link_uid_order")==1 and
            reject.get("root_result")==2 and
            reject.get("owned_count")==4 and
            reject.get("no_gate_override")==1,
            "not exact source original strict-count rejection")
    expected={"shape_valid":1,"inventory_complete":1,"root_matches":3,
              "root_map_missing":0,"root_map_changed":0,"root_owned_wrong":0,
              "current_chain_child_matches":1,"current_chain_child_wrong":0,
              "extra_unscoped":0,"extra_other_owner":0,"no_gate_override":1}
    require(all(scope.get(k)==v for k,v in expected.items()),
            "different/unsafe owned-root scope admitted")
    require(child.get("roots")==3 and child.get("children")==1 and
            child.get("old_drain_required")==1 and child.get("ack")==0 and
            child.get("pixels")==0,"Host child admission overclaimed")
    require(pre.get("result")==6 and
            pre.get("eligible_for_future_COM_promotion")==1 and
            pre.get("original_host_new_S3")==0 and
            pre.get("fresh_0xfffd_ACK")==0 and pre.get("pixels")==0,
            "child admission did not lead to genuine candidate-only preflight")
    client=parse_one(c,CLIENT)
    if client is not None:
        require(client.get("verified") in (0,1),
                "invalid Client rearm diagnostic")
    return {
        "schema":OUT,"status":"ACTUAL_LOG_SOURCE_CHILD_CANDIDATE_ONLY",
        "same_uid":uid,"expected_epoch":2,
        "strict_global_count_veto":2,"global_owned_references":4,
        "required_roots_source_declared_matching":3,
        "current_chain_children_source_declared_matching":1,
        "new_host_s3_installed_by_this_marker":False,
        "host_new_80b_ack_proven_by_this_marker":False,
        "client_verified_flag_if_present":None if client is None else client["verified"],
        "client_rearm_independently_authenticated":False,
        "actual_game_postreset_pixels_proven":False,
        "user_observed_continuity_independently_proven":False,
        "mode1_allowed":False,"mode2_allowed":False,
        "fps_eligible":False,"performance_claim_authorized":False,
        "specific_freeze_causality_proven":False,"player_ready":False,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--client-log",type=Path,required=True)
    p.add_argument("--host-log",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        require(all(z.is_file() and not z.is_symlink()
                    for z in (a.receipt,a.client_log,a.host_log)),
                "missing or symlink raw source file")
        r=audit(json.loads(a.receipt.read_text("utf-8")),
                a.client_log.read_bytes(),a.host_log.read_bytes())
        rc=0
    except (ValueError,TypeError,KeyError,OSError) as e:
        r={"schema":OUT,"status":"FAIL_CLOSED","reason":str(e),
           "player_ready":False,"mode1_allowed":False,"mode2_allowed":False}
        rc=2
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(r["status"])
    return rc

if __name__=="__main__":
    raise SystemExit(main())

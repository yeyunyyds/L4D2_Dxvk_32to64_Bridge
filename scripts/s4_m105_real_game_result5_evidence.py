#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 private original M105 C53 failed second-Offer forensics (no game hooks).

Reads raw Client/Host logs locally and verifies their exact SHA against a
separate field receipt. Never uploads local logs or infers DWM pixels from
Present HRESULT. Missing new diagnostics stay UNKNOWN, never invented.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "ldb.s4.m105.real-postreset-result5-input.v1"
REPORT = "ldb.s4.m105.real-postreset-result5-review.v1"
PREFLIGHT = "M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY"
ROOT = "M105_M_GAME_HOST_NEXT_FFFD_ROOT_REJECTION"
FINGERPRINT = "M105_M_GAME_HOST_NEXT_FFFD_RESULT5_FINGERPRINT"
SCOPE = "M105_M_GAME_HOST_NEXT_FFFD_ROOT_SCOPE"
CLIENT = "M105_M_REAL_CLIENT32_NEXT_FFFD_REARM"
HEX = re.compile(r"[0-9a-f]{64}\Z")
ATTR = re.compile(r"(?:^|\s)([A-Za-z_][A-Za-z_0-9]*)=(-?\d+)(?=\s|$)")
ROOT_RESULTS = {
    -1:"NOT_REACHED",0:"MATCHED",1:"BAD_SHAPE",
    2:"UNEXPECTED_OWNED_COUNT",3:"MISSING_MAP",
    4:"MAP_IDENTITY_CHANGED",5:"MISSING_OR_WRONG_OWNED_REFERENCE",
}

def require(test, why):
    if not test:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def parse_one(source, marker, required=False):
    lines=[line for line in source.splitlines() if marker in line]
    if not lines:
        if required:raise ValueError("missing native marker: "+marker)
        return None
    require(len(lines)==1, "duplicate native marker: "+marker)
    line=lines[0]
    require(line.count(marker)==1, "replayed marker in same line")
    values={}
    suffix=line.split(marker,1)[1]
    for name,value in ATTR.findall(suffix):
        require(name not in values,"duplicate field in "+marker)
        values[name]=int(value)
    return values

def audit(receipt, client_bytes, host_bytes):
    require(type(receipt) is dict and receipt.get("schema")==SCHEMA,"schema")
    for key,blob in (("client_log_sha256",client_bytes),("host_log_sha256",host_bytes)):
        claimed=receipt.get(key)
        require(type(claimed) is str and HEX.fullmatch(claimed),"bad "+key)
        require(claimed==sha(blob),"original raw log bytes do not match "+key)
    require(len(client_bytes)>0 and len(host_bytes)>0, "empty actual logs")
    require(len(client_bytes)<=50_000_000 and len(host_bytes)<=50_000_000,"oversized evidence")
    c=client_bytes.decode("utf-8",errors="replace")
    h=host_bytes.decode("utf-8",errors="replace")
    require(receipt.get("field_session_kind")=="actual_original_game_Mode0",
            "must isolate actual Mode0 user game, not an adapter or future Mode2")
    require(receipt.get("mode")==0, "wrong mode")
    require(receipt.get("user_observed_frozen") is True,
            "field observer did not affirm frozen display")
    require(receipt.get("user_observed_motion_after_reset") is False,
            "contradictory frozen/moving screen reports")
    require(receipt.get("reset_api") in ("Reset","ResetEx"),"Reset API unknown")
    require(receipt.get("backend_reset_succeeded") is True,
            "original backend Reset success not declared")
    require(receipt.get("present_s_ok_before_reset") is True,
            "prior Present S_OK not independently recorded")
    uid=receipt.get("next_offer_uid")
    require(type(uid) is int and 0<=uid<2**32, "next Offer UID")
    pre=parse_one(h,PREFLIGHT,required=True)
    require(pre.get("result")==5 and pre.get("real_original_uid")==uid and
            pre.get("expected_epoch")==2,
            "not actual original second Offer preflight result=5 UID/epoch")
    require(pre.get("fresh_0xfffd_ACK")==0 and pre.get("original_host_new_S3")==0 and
            pre.get("pixels")==0,"Host cannot claim accepted new S3/pixels")
    cr=parse_one(c,CLIENT,required=True)
    require(cr.get("verified")==0,"Client accepted rejected second Offer")
    fingerprint=parse_one(h,FINGERPRINT)
    root=parse_one(h,ROOT)
    if fingerprint is not None:
        require(fingerprint.get("uid")==uid and
                fingerprint.get("ack")==0 and
                fingerprint.get("no_gate_override")==1,
                "Host result5 fingerprint not same refusing FIFO head")
        for x in ("backend_seen","shadow_unverified","chain","backbuffer",
                  "depth","shadow_poison","mapped_input","phase"):
            require(x in fingerprint, "incomplete Host result5 fingerprint: "+x)
    if root is not None:
        require(root.get("uid")==uid and
                root.get("no_gate_override")==1,
                "owned-root rejection not same original UID")
        for field in ("snapshot_ready","link_uid_order","root_result","owned_count"):
            require(field in root,"incomplete current-owned-root diagnostic: "+field)
        require(root["snapshot_ready"] in (0,1) and
                root["link_uid_order"] in (0,1) and
                root["root_result"] in ROOT_RESULTS and root["owned_count"]>=0,
                "invalid owned-root category")
        require(root["root_result"]!=0 or
                not(root["snapshot_ready"] and root["link_uid_order"]),
                "positive current-owned-root match contradicts root rejection")
    scope=parse_one(h,SCOPE)
    if scope is not None:
        require(root is not None and root.get("root_result") in ROOT_RESULTS,
                "root scope emitted without actual same-UID root rejection")
        require(root.get("snapshot_ready")==1 and
                root.get("link_uid_order")==1 and
                root.get("root_result")!=0,
                "root scope did not follow original rejecting map verification")
        require(scope.get("uid")==uid and scope.get("no_gate_override")==1,
                "foreign root scope UID or changed acceptance gate")
        binary=("shape_valid","inventory_complete")
        fields=("root_matches","root_map_missing","root_map_changed",
                "root_owned_wrong","current_chain_child_matches",
                "current_chain_child_wrong","extra_unscoped","extra_other_owner")
        require(all(scope.get(k) in (0,1) for k in binary),
                "invalid root-scope boolean")
        require(all(type(scope.get(k)) is int and scope[k]>=0 for k in fields),
                "missing or invalid root-scope counts")
        require(scope["root_matches"]<=3 and
                sum(scope[k] for k in
                    ("root_matches","root_map_missing","root_map_changed",
                     "root_owned_wrong"))<=3,
                "inconsistent three-root shape")
        if scope["shape_valid"]==1:
            require(sum(scope[k] for k in
                    ("root_matches","root_map_missing","root_map_changed",
                     "root_owned_wrong"))==3,
                    "valid three-root snapshot did not classify three roots")
        else:
            require(scope["root_matches"]==0 and
                    sum(scope[k] for k in
                        ("root_map_missing","root_map_changed","root_owned_wrong"))==0,
                    "invalid shape cannot attribute individual roots")
        if scope["inventory_complete"]==1:
            total=(sum(scope[k] for k in
                       ("root_matches","root_map_missing","root_map_changed",
                        "root_owned_wrong"))+
                   sum(scope[k] for k in
                       ("current_chain_child_matches","current_chain_child_wrong",
                        "extra_unscoped","extra_other_owner")))
            # A missing/misowned root might remain in owned map; therefore
            # category totals are not a complete map cardinality.
            require(total<=root["owned_count"]+3,
                    "bounded root-scope inventory incompatible with owned count")
    # Logs with new markers can narrow causes; old field archives lack those
    # source additions and must NEVER be retroactively filled in.
    root_class=ROOT_RESULTS[root["root_result"]] if root else "NOT_OBSERVED"
    return {
        "schema":REPORT,
        "status":"REAL_GAME_FROZEN_SECOND_OFFER_RESULT5_CONFIRMED_SOURCE_DECLARED",
        "client_log_sha256":sha(client_bytes),"host_log_sha256":sha(host_bytes),
        "next_original_offer_uid":uid,"expected_epoch":2,
        "host_preflight_result":5,"host_preflight_meaning":
            "MISSING_REAL_BACKEND_OR_MAPPED_IMPLICIT_COMPOSITE",
        "client_new_epoch_rearm_verified":False,
        "new_host_s3_installed":False,"new_0xfffd_ack_proven":False,
        "user_observed_frozen":True,
        "host_fingerprint":fingerprint,
        "owned_root_rejection":root,
        "owned_root_scope":scope,
        "global_owned_count_not_root_identity_proof":True,
        "current_three_roots_independently_authenticated":False,
        "owned_root_diagnostic":root_class,
        "specific_subpredicate_root_cause_proven":False,
        "api_present_s_ok_proves_displayed_pixels":False,
        "backend_reset_s_ok_proves_unfreeze":False,
        "visual_content_independently_captured":False,
        "mode1_allowed":False,"mode2_allowed":False,
        "fps_comparison_allowed":False,"player_ready":False,
        "retest_requested":False,
    }

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--receipt",type=Path,required=True)
    ap.add_argument("--client-log",type=Path,required=True)
    ap.add_argument("--host-log",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    try:
        require(all(x.is_file() and not x.is_symlink()
                    for x in (a.receipt,a.client_log,a.host_log)),
                "missing or linked actual source file")
        result=audit(json.loads(a.receipt.read_text(encoding="utf-8")),
                     a.client_log.read_bytes(),a.host_log.read_bytes())
        rc=0
    except (ValueError,OSError,KeyError,UnicodeDecodeError,TypeError) as exc:
        result={"schema":REPORT,"status":"FAIL_CLOSED","reason":str(exc),
                "mode1_allowed":False,"mode2_allowed":False,"player_ready":False}
        rc=2
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(result["status"])
    return rc

if __name__=="__main__":
    raise SystemExit(main())

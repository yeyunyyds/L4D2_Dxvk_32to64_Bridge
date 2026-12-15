#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 narrow, read-only Client post-rebuild witness for M's ONE capture.

Uses the existing S1 capture manifest and local log chronology. This
checks the new M #145 marker; it does NOT authorize Reset, authenticate a
Host Link, prove actual Ready publication or prove visible pixels.
The marker is BEFORE ClientState::complete's final Ready store.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
import s1_m105_p0_reset_epoch_log_join as s1

MARK="M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE"
FENCE=re.compile(
    r"\b"+MARK+r" method=(Reset|ResetEx)"
    r" local_implicit_built=([01]) source_alive=([01])"
    r" backend_s_ok_not_host_link_ack=1 game_pixels=0(?=\s|$)")
SCHEMA="ldb.s2.m105.client-rebuild-capture-review.v1"

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def rows(text,rx,marker):
    result=s1.events(text,rx)
    require(text.count(marker)==len(result),"MALFORMED_"+marker)
    return result

def audit(client,host,capture):
    s1.capture_contract(client,host,capture)
    report={
        "schema":SCHEMA,"client_rebuild_positive_marker_observed":False,
        "actual_client_ready_store_observed":False,
        "host_link_ack_proven":False,"display_motion_proven":False,
        "release_approved":False,"reset_authorized":False,
        "capture_same_launch_asserted_by_m_not_independently_proven":True
    }
    drains=rows(client,s1.C_OLD_DRAIN,"M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED")
    fences=rows(client,FENCE,MARK)
    backends=rows(host,s1.H_BACKEND,"event=reset_backend_result")
    if len(drains)>1 or len(fences)>1 or len(backends)>1:
        raise ValueError("MULTIPLE_OR_AMBIGUOUS_RESET_CYCLES")
    def done(reason):
        return dict(report,assessment=reason)
    if "M105_GAME_CLIENT_RESET_BLOCKED" in client:
        return done("CLIENT_DRAIN_BLOCKED_OR_MIXED_CAPTURE")
    if not drains:
        return done("CLIENT_DRAIN_SUCCESS_NOT_OBSERVED")
    drain,method=drains[0][0],drains[0][1][0]
    report["method"]=method
    if not backends:
        return done("HOST_BACKEND_RESULT_NOT_OBSERVED")
    _,(hostmethod,backend_uid,hr)=backends[0]
    require(hostmethod==method,"CLIENT_HOST_METHOD_MISMATCH")
    if int(hr,16)!=0:
        return done("HOST_BACKEND_RESET_FAILED")
    if not fences:
        return done("CLIENT_POSTREBUILD_FENCE_NOT_OBSERVED")
    fence,(fmethod,built,alive)=fences[0]
    require(fmethod==method and drain<fence,"FENCE_WRONG_METHOD_OR_ORDER")
    report.update({"client_local_implicit_built":built=="1",
                   "client_bridge_healthy_at_fence":alive=="1"})
    if built!="1" or alive!="1":
        return done("CLIENT_POSTREBUILD_FENCE_REJECTED")
    links=rows(client,s1.C_LINK,"M105_GAME_CLIENT_SWAP_LINK_SOURCE")
    new=[(p,int(fields[0])) for p,fields in links if p>drain]
    require(len(new)<=1,"AMBIGUOUS_POSTDRAIN_LINK")
    if not new:
        return done("CLIENT_NEW_LINK_NOT_OBSERVED")
    link,uid=new[0]
    require(drain<link<fence,"NEW_LINK_NOT_BEFORE_REBUILD_FENCE")
    # Only support a single non-wrapping original UID sequence, like S1.
    require(0<=int(backend_uid)<uid<2**32-1,"STALE_OR_WRAPPED_NEW_LINK_UID")
    report["client_rebuild_positive_marker_observed"]=True
    presents=rows(client,s1.C_PRESENT,"S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE")
    if any(drain<p<fence for p,_ in presents):
        return done("UNEXPECTED_POSTDRAIN_PRESENT_BEFORE_REBUILD_FENCE")
    post=[(p,int(fields[1])) for p,fields in presents if p>fence]
    if not post:
        return done("LOCAL_REBUILD_FENCE_POSITIVE_NO_LATER_PRESENT_WITNESS")
    require(all(uid<puid<2**32-1 for _,puid in post),"STALE_OR_WRAPPED_POSTREBUILD_PRESENT_UID")
    report["client_postrebuild_present_source_scope_observed"]=True
    # A source-scope marker is not delivery or success. S1/S4 own those joins.
    return done("CLIENT_LOCAL_PRE_READY_FENCE_AND_LATER_PRESENT_SOURCE_SCOPE_OBSERVED")

def read(path,max_bytes):
    with path.open("rb") as f:
        raw=f.read(max_bytes+1)
    require(len(raw)<=max_bytes,"OVERSIZE_INPUT")
    # Do not silently normalize newlines before the manifest hash.
    return raw.decode("utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",required=True,type=Path)
    p.add_argument("--host",required=True,type=Path)
    p.add_argument("--capture",required=True,type=Path)
    args=p.parse_args()
    try:
        c=read(args.client,s1.MAX_LOG)
        h=read(args.host,s1.MAX_LOG)
        cap=json.loads(read(args.capture,65536))
        report=audit(c,h,cap)
        print(json.dumps(report,indent=2,sort_keys=True))
    except (OSError,ValueError,TypeError,UnicodeError) as e:
        print("S2_CLIENT_REBUILD_CAPTURE_NOT_ATTESTED "+str(e),file=sys.stderr)
        return 2
    return 0 if report["assessment"]=="CLIENT_LOCAL_PRE_READY_FENCE_AND_LATER_PRESENT_SOURCE_SCOPE_OBSERVED" else 2
if __name__=="__main__":
    sys.exit(main())

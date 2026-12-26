#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 M105 P0: strict read-only single-launch Reset old/new implicit epoch LOG JOIN.

No game execution, COM mutations, IPC, GPU readback, Reset authorization,
or package. Logs are untrusted: source integrity and one launch are ASSERTED
by M's separate capture manifest, not established cryptographically here.
A coherent log is never DWM/display proof or sufficient Reset authorization.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA="ldb.s1.m105.p0.original-reset-old-new-epoch-join.v1"
INPUT_SCHEMA="ldb.s1.m105.p0.original-reset-epoch-capture.v1"
MAX_LOG=8*1024*1024
HEX=re.compile(r"^[a-f0-9]{64}$")
C_LINK=re.compile(
    r"\bM105_GAME_CLIENT_SWAP_LINK_SOURCE\s+uid=(\d+)"
    r"\s+source_scope_closed=1\s+host_delivered=0\b")
C_OLD_DRAIN=re.compile(
    r"\bM105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED\s+method=(Reset|ResetEx)\b")
C_PRESENT=re.compile(
    r"\bS1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE\s+count=(\d+)"
    r"\s+original_uid=(\d+)\s+source_scope_closed=1\s+host_delivered=0\b")
H_IMPLICIT=re.compile(
    r"\bS1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES"
    r"\s+state=(\d+)\s+links=(\d+)\s+releases=(\d+)"
    r"\s+live_chain=(\d+)\s+live_backbuffer=(\d+)\s+live_depth=(\d+)"
    r"\s+original_link_seen=(\d+)\s+reset_authorized=0\s+game_pixels=0\b")
H_PRE=re.compile(
    r"\bM105_P0_GAME_HOST_RESET_FINALIZER_CANARY\s+stage=PRE_FINALIZER"
    r"\s+enabled=(\d+)\s+frame=(\d+)\s+stop=(\d+)"
    r"\s+pool=(\d+)\s+preflight=(\d+)\b")
H_POST=re.compile(
    r"\bM105_P0_GAME_HOST_RESET_FINALIZER_CANARY\s+stage=POST_FINALIZER"
    r"\s+accepted=(\d+)\s+detached=(\d+)\b")
H_BACKEND=re.compile(
    r"\bevent=reset_backend_result\s+api=(Reset|ResetEx)"
    r"\s+object_id=0x[0-9a-fA-F]+\s+uid=(\d+)"
    r"\s+hresult=0x([0-9a-fA-F]{1,8})\b")
H_LINK=re.compile(
    r"\bM105_GAME_HOST_SWAP_LINK\s+path=SWAPCHAIN\s+count=(\d+)"
    r"\s+link_seen=(\d+)\s+preowner_link=(\d+)\s+link_uid=(\d+)"
    r"\s+map_match=(\d+)\s+chain_match=(\d+)"
    r"\s+owner_match=(\d+)\s+authenticated=(\d+)"
    r"\s+phase=BEFORE_PRESENT_ON_ORIGINAL_READER\b")
H_ENTER=re.compile(
    r"\bM105_GAME_HOST_PRESENT_ENTER\s+path=SWAPCHAIN"
    r"\s+count=(\d+)\s+original_uid=(\d+)\b")
H_RETURN=re.compile(
    r"\bM105_GAME_HOST_PRESENT_RETURN\s+path=SWAPCHAIN"
    r"\s+count=(\d+)\s+hr=(\d+)\s+original_uid=(\d+)\b")

def require(good,reason):
    if not good:raise ValueError("S1_RESET_EPOCH_NOT_ATTESTED:"+reason)

def events(text,rx):
    return [(m.start(),m.groups()) for m in rx.finditer(text)]

def exactly_one(text,rx,name):
    rows=events(text,rx)
    require(len(rows)==1,name+"_count")
    return rows[0]

def after(events_list,boundary):
    return [(pos,fields) for pos,fields in events_list if pos>boundary]

def before(events_list,boundary):
    return [(pos,fields) for pos,fields in events_list if pos<boundary]

def exact_marker_coverage(text,rx,marker,name):
    # A malformed extra marker cannot be ignored in favor of one
    # well-formed positive event from another game/session.
    n=text.count(marker)
    parsed=len(events(text,rx))
    require(n==parsed,name+"_malformed_or_duplicate")
    return parsed

def unique_nonzero_sample_count(rows,name):
    nums=[int(fields[0]) for _,fields in rows]
    require(all(n>0 for n in nums) and len(nums)==len(set(nums)),
            name+"_duplicate_count_or_zero")

def capture_contract(c,h,manifest):
    require(isinstance(manifest,dict) and manifest.get("schema")==INPUT_SCHEMA,
            "capture_schema")
    require(manifest.get("same_launch_checked_by_m") is True,
            "m_same_launch_assertion_missing")
    for item in ("client_log_sha256","host_log_sha256",
                 "client_binary_sha256","host_binary_sha256",
                 "dxvk261_binary_sha256","launch_receipt_sha256"):
        s=manifest.get(item)
        require(isinstance(s,str) and bool(HEX.fullmatch(s)),"digest_"+item)
    require(hashlib.sha256(c.encode()).hexdigest()==manifest["client_log_sha256"],
            "client_log_hash_drift")
    require(hashlib.sha256(h.encode()).hexdigest()==manifest["host_log_sha256"],
            "host_log_hash_drift")
    # The binary digests and launch receipt belong to the independent M
    # capture; their presence does not authenticate against live processes.
    require(len(c.encode())<=MAX_LOG and len(h.encode())<=MAX_LOG,
            "oversize")
    return True

def audit(client,host,manifest):
    capture_contract(client,host,manifest)
    require(client.count("M105_GAME_CLIENT_RESET_BLOCKED")==0,
            "failed_or_mixed_client_reset")
    require(host.count("M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN")==0,
            "failed_or_mixed_host_drain")

    for text,rx,mark,name in (
        (client,C_LINK,"M105_GAME_CLIENT_SWAP_LINK_SOURCE","client_link"),
        (client,C_OLD_DRAIN,"M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED","client_drain"),
        (client,C_PRESENT,"S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE","client_present"),
        (host,H_IMPLICIT,"S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES","host_implicit"),
        (host,H_PRE,"M105_P0_GAME_HOST_RESET_FINALIZER_CANARY stage=PRE_FINALIZER","host_canary_pre"),
        (host,H_POST,"M105_P0_GAME_HOST_RESET_FINALIZER_CANARY stage=POST_FINALIZER","host_canary_post"),
        (host,H_BACKEND,"event=reset_backend_result","host_backend"),
        (host,H_LINK,"M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN","host_map"),
        (host,H_ENTER,"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN","host_enter"),
        (host,H_RETURN,"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN","host_return"),
    ):
        exact_marker_coverage(text,rx,mark,name)
    for rows,name in (
        (events(client,C_PRESENT),"client_present"),
        (events(host,H_LINK),"host_map"),
        (events(host,H_ENTER),"host_present_enter"),
        (events(host,H_RETURN),"host_present_return"),
    ):
        unique_nonzero_sample_count(rows,name)

    cdrain,drain_fields=exactly_one(client,C_OLD_DRAIN,"client_source_72b_ack_branch")
    hsample,sample=exactly_one(host,H_IMPLICIT,"real_host_implicit_old_refs")
    hpre,pre=exactly_one(host,H_PRE,"original_host_canary_pre")
    hpost,post=exactly_one(host,H_POST,"original_host_canary_post")
    hbackend,backend=exactly_one(host,H_BACKEND,"backend_reset_result")
    require(hsample<hpre<hpost<hbackend,
            "host_same_fifo_preflight_finalizer_backend_order")

    state,links,releases,chain,backbuffer,depth,seen=map(int,sample)
    require(state==2 and seen==1 and links>=2 and releases>=2
            and releases==links and chain==backbuffer==depth==0,
            "old_original_implicit_refs_not_all_observed_retired")
    enabled,frame,stop,pool,preflight=map(int,pre)
    require((enabled,frame,stop,pool,preflight)==(1,1,1,1,7),
            "old_epoch_host_stop_pool_s3_preflight_not_ready")
    accepted,detached=map(int,post)
    require((accepted,detached)==(1,1),
            "original_host_oneway_finalizer_did_not_accept")
    method,backend_uid,backend_hr=backend
    require(method==drain_fields[0],"client_host_reset_method_mismatch")
    require(int(backend_uid)>=0 and int(backend_hr,16)==0,
            "real_backend_reset_not_s_ok")

    c_links=events(client,C_LINK)
    old_c_links=before(c_links,cdrain)
    new_c_links=after(c_links,cdrain)
    require(len(old_c_links)==1 and len(new_c_links)==1,
            "not_exactly_one_old_and_new_client_implicit_link")
    old_link_uid=int(old_c_links[0][1][0])
    new_link_uid=int(new_c_links[0][1][0])
    require(new_link_uid>old_link_uid,
            "new_link_uid_stale_or_reused")
    c_present=events(client,C_PRESENT)
    require(before(c_present,cdrain) and after(c_present,new_c_links[0][0]),
            "client_pre_and_post_reset_swapchain_present_missing")
    # An exact x86 original Message UID is the provenance key; Client and
    # Host Present local sample COUNTS or timestamps are NOT comparable.
    new_present_uids={int(e[1][1]) for e in after(c_present,new_c_links[0][0])}
    require(len(new_present_uids)>0,"new_client_present_uid_missing")

    h_maps=events(host,H_LINK)
    old_h_maps=before(h_maps,hsample)
    new_h_maps=after(h_maps,hbackend)
    require(old_h_maps and new_h_maps,"real_host_old_new_swapchain_map_missing")
    def valid_map(row,uid):
        count,link_seen,preowner,linked_uid,mapped,chain_mat,owner,authenticated=map(int,row)
        return (linked_uid==uid and link_seen==mapped==chain_mat==
                owner==authenticated==1 and preowner in (0,1)
                and count>0)
    require(any(valid_map(e[1],old_link_uid) for e in old_h_maps),
            "old_link_not_matched_to_real_host_production_map")
    new_candidates=[(pos,int(row[0])) for pos,row in new_h_maps
                    if valid_map(row,new_link_uid)]
    require(len(new_candidates)>0,
            "new_link_not_matched_to_real_host_production_map")
    host_enters=events(host,H_ENTER)
    host_returns=events(host,H_RETURN)
    # Only accept observed real Host Present ENTER -> RETURN S_OK on the
    # SAME new map count and actual original Present FIFO UID, with Client
    # having serialized that exact original UID after its source ACK branch.
    accepted_present=False
    for mappos,count in new_candidates:
        for epos,edata in after(host_enters,mappos):
            enter_count,enter_uid=map(int,edata)
            if enter_count!=count or enter_uid not in new_present_uids:
                continue
            returns=[(rpos,rdata) for rpos,rdata in after(host_returns,epos)
                     if int(rdata[0])==count and int(rdata[2])==enter_uid
                     and int(rdata[1])==0]
            if len(returns)==1:
                accepted_present=True
    require(accepted_present,
            "no_original_post_reset_client_uid_to_real_host_present_s_ok")

    # Same-process local orders verified independently; source capture
    # cross-process association comes ONLY from M's manifest assertion.
    return {
        "schema":SCHEMA,
        "assessment":"ONE_LAUNCH_SOURCE_LOG_COHERENT_REQUIRES_M_INDEPENDENT_ATTESTATION",
        "old_implicit_owned_release_and_map_erasure_observed":True,
        "real_host_source_stop_pool_s3_preflight_ready":True,
        "original_host_finalizer_accepted":True,
        "real_backend_reset_hr_s_ok_observed":True,
        "client_source_reset_drain_success_branch_observed":True,
        "new_client_implicit_link_after_source_drain_observed":True,
        "new_original_host_production_map_matches_client_link_uid":True,
        "postreset_original_client_host_swap_present_uid_return_s_ok":True,
        "source_logs_same_launch_independently_proven":False,
        "entire_d3d9_com_inventory_cleared_independently_proven":False,
        "original_72b_ack_uid_and_challenge_independently_proven":False,
        "real_game_executed_independently_proven":False,
        "host_implicit_trace_new_epoch_rearmed_in_production_proven":False,
        "multiple_reset_cycles_supported_by_this_audit":False,
        "compositor_display_frames_changed_proven":False,
        "game_reset_authorized":False,
        "fps_eligible":False,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--host",type=Path,required=True)
    p.add_argument("--capture",type=Path,required=True)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    try:
        for name,filepath in (("client",a.client),("host",a.host)):
            require(filepath.stat().st_size<=MAX_LOG,"oversize_"+name)
        c=a.client.read_text("utf-8")
        h=a.host.read_text("utf-8")
        m=json.loads(a.capture.read_text("utf-8"))
        report=audit(c,h,m)
    except (ValueError,OSError,UnicodeError,TypeError) as e:
        print("S1_M105_RESET_EPOCH_LOG_JOIN_NOT_ATTESTED reason="+
              str(e).split(":")[-1],file=sys.stderr)
        return 2
    if a.out:
        if a.out.exists():
            print("S1_M105_RESET_EPOCH_LOG_JOIN_NOT_ATTESTED reason=refuse_overwrite",
                  file=sys.stderr)
            return 2
        try:
            a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n",
                             encoding="utf-8")
        except OSError:
            print("S1_M105_RESET_EPOCH_LOG_JOIN_NOT_ATTESTED reason=write_failed",
                  file=sys.stderr)
            return 2
    print("S1_M105_ONE_LAUNCH_OLD_IMPLICIT_REF_TO_NEW_LINK_PRESENT"
          "_SOURCE_LOG_COHERENT_WITH_LIMITS"
          " real_game_proven=0 display_pixels_proven=0 reset_authorized=0")
    return 0

if __name__=="__main__":
    sys.exit(main())

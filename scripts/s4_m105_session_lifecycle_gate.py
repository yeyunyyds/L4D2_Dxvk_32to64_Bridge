#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M105 original-session acceptance: ordered arm, Present, Reset and teardown.
Reads supplied evidence only; never independently certifies a running game.
"""
import argparse
import json
from pathlib import Path

SCHEMA="ldb.s4.m105.original-session-v1"
STAGES=("host_device","host_module","negotiation","fifo_barrier",
        "host_s3_install","source_cursor","authenticated_reply","client_arm")
class Reject(ValueError): pass
def must(cond, reason):
    if not cond: raise Reject(reason)
def nonneg(v): return type(v) is int and 0<=v<=0xffffffffffffffff
def hash256(v): return type(v) is str and len(v)==64 and set(v)<=set("0123456789abcdef")
def run(doc):
    must(type(doc) is dict and doc.get("schema")==SCHEMA,"schema mismatch")
    must(doc.get("source_kind") in ("fixture","original_game_trace"),"source_kind")
    src=doc.get("sources")
    must(type(src) is dict and all(hash256(src.get(k)) for k in
         ("client_pe","host_pe","dxvk_loaded_module","source_commit_digest")),"source identity")
    events=doc.get("events")
    must(type(events) is list and 0<len(events)<=200000,"events")
    stage=-1;armed=False;stopping=False;poison=False
    next_uid=None;last_uid=None;last_ordinal=None;frame=0;epoch=None
    publishes=0;acks=0;fast=0;fallback=0;reset_count=0
    outstanding=set();seen_uids=set()
    for i,e in enumerate(events):
        must(type(e) is dict and e.get("seq")==i,"event sequence gap")
        typ=e.get("event")
        if typ in STAGES:
            want=STAGES.index(typ)
            must(not armed and not stopping and not poison and want==stage+1,
                 "out-of-order activation or reuse")
            if typ=="host_module":
                must(e.get("same_dxvk_module") is True and
                     e.get("verified_actual_host_vtable") is True,
                     "module identity not authenticated")
            if typ=="negotiation":
                must(e.get("capability_accepted") is True and
                     e.get("source_session_bound") is True and
                     e.get("stream_epoch_bound") is True,"capability/session")
            if typ=="fifo_barrier":
                must(e.get("old_queue_drained") is True,"FIFO barrier")
            if typ=="host_s3_install":
                must(e.get("device_registered") is True,"Host S3 not installed")
            if typ=="source_cursor":
                must(nonneg(e.get("next_uid")) and e["next_uid"]<2**32 and
                     nonneg(e.get("next_ordinal")) and
                     nonneg(e.get("epoch")) and e["epoch"]>0,
                     "untrusted original cursor")
                next_uid=e["next_uid"]
                last_ordinal=None
                epoch=e["epoch"]
            if typ=="authenticated_reply":
                must(e.get("old_original_reply_consumed") is True and
                     e.get("uid_matched") is True and e.get("epoch_matched") is True and
                     e.get("host_token_confirmed") is True,"unverified arm ACK")
            if typ=="client_arm":
                must(e.get("under_original_writer_mutex") is True and
                     e.get("cursor_still_matches") is True and
                     e.get("host_ack_complete") is True,"arm race")
                armed=True
            stage=want
            continue
        if typ=="original_command":
            must(armed and not stopping and not poison,"command before arm")
            uid=e.get("uid");ordinal=e.get("ordinal")
            must(nonneg(uid) and uid<2**32 and
                 nonneg(ordinal) and uid not in seen_uids,"bad or duplicate original UID")
            if last_uid is None:
                must(uid==next_uid,"first UID differs from original source cursor")
                must(ordinal==doc_original_ordinal(events),"first ordinal differs from source cursor")
            else:
                must(uid>last_uid,"original UID not monotonic")
                if e.get("present_boundary") is True:
                    must(ordinal==0,"Present frame ordinal not reset")
                    frame+=1
                else:
                    must(last_ordinal is not None and ordinal>last_ordinal,
                         "ordinal not monotonic within original frame")
            last_uid=uid;last_ordinal=ordinal;seen_uids.add(uid)
            kind=e.get("route")
            must(kind in ("mup1_public_v2","original_native"),"unknown dispatch route")
            if kind=="mup1_public_v2":
                must(e.get("original_uid_verified") is True and
                     e.get("dxvk_decode_once") is True and
                     e.get("no_host_body_replay") is True,
                     "unverified MUP1 public UID V2")
                fast+=1
                lease=e.get("lease")
                must(nonneg(lease) and lease>0 and lease not in outstanding,
                     "bad or reused outstanding lease")
                outstanding.add(lease);publishes+=1
            else:
                fallback+=1
                must(e.get("legacy_before_publish") is True and
                     e.get("unknown_publish_replayed") is False,
                     "unsafe native fallback")
        elif typ=="original_pool_ack":
            must(armed and not poison,"ACK outside session")
            lease=e.get("lease")
            must(nonneg(lease) and lease in outstanding and
                 e.get("original_credit_returned") is True,"duplicate/foreign/late pool ACK")
            outstanding.remove(lease);acks+=1
        elif typ=="begin_stop":
            must(armed and not stopping,"unarmed stop")
            must(e.get("client_fenced") is True,"source not fenced")
            stopping=True
        elif typ=="teardown":
            must(stopping and not outstanding and
                 all(e.get(k) is True for k in (
                     "upload_loans_drained","reply_loans_drained",
                     "ledger_retired","source_reply_lane_archived",
                     "old_epoch_pins_drained","old_epoch_pending_drops_drained",
                     "active_registry_ops_drained","old_s3_reset_ok",
                     "host_endpoint_detached","client_disarmed")),
                 "unsafe old epoch teardown")
            armed=False;stopping=False;stage=-1;next_uid=None
            last_uid=None;last_ordinal=None;epoch=None;reset_count+=1
        elif typ=="fault":
            must(e.get("poisoned_old_session") is True and
                 e.get("no_scalar_replay") is True,"unsafe fault fallback")
            poison=True
        else:
            raise Reject("unexpected session event: "+str(typ))
    must(not poison and not stopping and not outstanding,
         "unresolved fault, stop, or UploadPool loan")
    return {"schema":"ldb.s4.m105.original-session-review-v1",
            "result":"SOURCE_EVENT_SEQUENCE_CONSISTENT",
            "source_kind":doc["source_kind"],
            "original_uid_calls":len(seen_uids),"mup1_public_v2_claims":fast,
            "legacy_fallback_claims":fallback,"pool_publishes":publishes,
            "pool_acks":acks,"present_resets":frame,
            "completed_teardowns":reset_count,
            "actual_game_session_independently_attested":False,
            "runtime_frames_verified":False,"m106_approved":False}

def doc_original_ordinal(events):
    for e in events:
        if e.get("event")=="source_cursor": return e["next_ordinal"]
    raise Reject("missing source cursor")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        result=run(json.loads(a.input.read_text(encoding="utf-8")));status=0
    except (OSError,ValueError) as exc:
        result={"schema":"ldb.s4.m105.original-session-review-v1",
                "result":"FAIL_CLOSED","errors":[str(exc)],"m106_approved":False}
        status=2
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(result["result"]);return status
if __name__=="__main__":raise SystemExit(main())

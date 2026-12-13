#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 original PSCS MUP1 PUBLIC V2 queue/UID evidence ledger.
External event claims are not independent proof of loaded game binaries.
"""
import argparse,json
from pathlib import Path
SCHEMA="ldb.s4.m105.original-queue-ledger.v1"
CONTROL={"Query","StateBlock","Lock","Unlock","Present","Reset","Create","Destroy","Reply"}
class Reject(ValueError):pass
def need(x,msg):
    if not x:raise Reject(msg)
def uint(x):return type(x) is int and 0<=x<=2**64-1
def sha(x):return type(x) is str and len(x)==64 and set(x)<=set("0123456789abcdef")
def audit(d):
    need(type(d) is dict and d.get("schema")==SCHEMA,"schema")
    need(d.get("mode") in ("MUP1-public-v2","legacy-A","legacy-v5"),"mode")
    ids=d.get("identity")
    need(type(ids) is dict and all(sha(ids.get(k)) for k in
         ("client_pe","host_pe","dxvk_pe","source_manifest","input_sequence","pixels","reply_state")),"identity SHA")
    need(d.get("origin") in ("fixture","actual_game") and
         d.get("original_queue_source") in ("fixture","original_pscs"),"provenance")
    need(type(d.get("session")) is str and 0<len(d["session"])<=128,"session")
    calls=d.get("calls");q=d.get("queue");receipts=d.get("host_receipts")
    need(type(calls) is list and 0<len(calls)<=100000,"calls")
    need(type(q) is list and 0<len(q)<=100000,"queue")
    need(type(receipts) is list and len(receipts)<=len(q),"receipts")
    cmap={};uids=set();order=[]
    for i,c in enumerate(calls):
        need(type(c) is dict,"call")
        cid=c.get("id");uid=c.get("uid")
        need(type(cid) is str and 0<len(cid)<=128 and cid not in cmap,"duplicate call")
        need(uint(uid) and uid<2**32 and uid not in uids,"reused or missing UID")
        need(c.get("original_order")==i and type(c.get("original_order")) is int,"source order")
        need(type(c.get("kind")) is str and c["kind"],"kind")
        need(c.get("decision") in ("fast","legacy","legacy-before-publish"),"decision")
        need(c.get("original_uid_source") is True,"original UID authority")
        if c["kind"] in CONTROL:need(c["decision"]!="fast","control bypassed barrier")
        if d["mode"]!="MUP1-public-v2":need(c["decision"]=="legacy","legacy mode used fast")
        cmap[cid]=c;uids.add(uid);order.append(cid)
    flattened=[];seen=set();blocks=0;legacy=0
    for i,e in enumerate(q):
        need(type(e) is dict and e.get("type") in ("native","mup1"),"queue type")
        need(type(e.get("queue_seq")) is int and e["queue_seq"]==i,"FIFO seq0/order")
        names=e.get("call_ids")
        need(type(names) is list and 0<len(names)<=64 and
             all(type(n) is str and n in cmap and n not in seen for n in names),"reused/missing calls")
        seen.update(names);flattened.extend(names)
        if e["type"]=="native":
            legacy+=len(names)
            need(all(cmap[n]["decision"] in ("legacy","legacy-before-publish") for n in names),"native lane mismatch")
        else:
            blocks+=1
            need(d["mode"]=="MUP1-public-v2" and
                 all(cmap[n]["decision"]=="fast" for n in names),"fast path mismatch")
            need(uint(e.get("lease")) and e["lease"]>0,"lease")
            need(e.get("metadata_version")=="MUP1" and e.get("v2_receiver") is True,"mixed metadata/receiver")
            need(e.get("uid_receipt")==[cmap[n]["uid"] for n in names],"UID gaps/receipt")
            need(type(e.get("record_count")) is int and e["record_count"]==len(names),"record mismatch")
            need(all(e.get(x)==0 for x in ("host_body_scans","host_snapshot_rebuilds","host_scalar_replays")),"Host replay")
            need(e.get("dxvk_decodes")==len(names),"decode count")
            need(e.get("consume_result") in ("success","rejected-no-effects","faulted-after-publication"),"receiver result")
    need(flattened==order,"lost/reordered/replayed calls")
    ackmap={}
    for a in receipts:
        need(type(a) is dict and uint(a.get("queue_seq")) and a["queue_seq"]<len(q) and
             a["queue_seq"] not in ackmap,"duplicate/orphan ACK")
        need(a.get("disposition") in ("completed","rejected","faulted"),"disposition")
        ackmap[a["queue_seq"]]=a
    need(set(ackmap)==set(range(len(q))),"missing completion/credit")
    for i,e in enumerate(q):
        a=ackmap[i]
        need(a.get("lease")==e.get("lease"),"wrong lease ACK")
        if e["type"]=="mup1":
            expected={"success":"completed","rejected-no-effects":"rejected",
                      "faulted-after-publication":"faulted"}[e["consume_result"]]
            need(a["disposition"]==expected,"wrong completion")
            if expected=="rejected":
                need(e.get("pin_count")==0 and e.get("public_setdraw_count")==0,"side effects on reject")
            if expected=="faulted":need(e.get("scalar_retry") is False,"post-publication replay")
            if expected=="completed":
                need(uint(e.get("pin_count")) and uint(e.get("release_count")) and
                     e["pin_count"]==e["release_count"],"unbalanced pins")
    return {"schema":"ldb.s4.m105.original-queue-ledger-review.v1",
      "result":"STRUCTURAL_CLAIM_CONSISTENT","source_origin":d["origin"],
      "api_calls":len(calls),"original_queue_entries":len(q),"mup1_blocks":blocks,
      "fast_calls":sum(c["decision"]=="fast" for c in calls),"legacy_calls":legacy,
      "uids_gapped":max(uids)-min(uids)+1>len(uids),
      "runtime_pe_independently_attested":False,"real_game_path_proven":False,
      "observed_game_CPU_per_1000_draw":None,"displayed_p99_ms":None,"m106_approved":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:r=audit(json.loads(a.input.read_text(encoding="utf8")));status=0
    except (OSError,ValueError) as exc:
        r={"schema":"ldb.s4.m105.original-queue-ledger-review.v1",
           "result":"FAIL_CLOSED","errors":[str(exc)],"m106_approved":False};status=2
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(r["result"]);return status
if __name__=="__main__":raise SystemExit(main())

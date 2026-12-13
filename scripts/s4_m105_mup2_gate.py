#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 offline MUP1-vs-MUP2 physical upload and isolated CPU reviewer.
Self-reported input is NOT trusted original game raw evidence or displayed P99.
"""
import argparse,json,math
from pathlib import Path
WIRE="1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff"
SCHEMA="ldb.s4.m105.mup2-paired-v1"
class Rejected(ValueError):pass
def need(v,m):
    if not v: raise Rejected(m)
def nat(x):return type(x)==int and x>=0
def num(x):return type(x) in (int,float) and math.isfinite(x) and x>=0
def digest(x):return type(x)==str and len(x)==64 and set(x)<=set("0123456789abcdef")
def run(r,batch):
    need(type(r)==dict and r.get("protocol") in ("MUP1","MUP2"),"protocol")
    hashes=("source_sha","client_sha","host_sha","dxvk_sha","original_inputs_sha",
            "pixels_sha","replies_sha","uid_order_sha","record_layout_sha")
    need(all(digest(r.get(k)) for k in hashes),"source or input SHA")
    need(r.get("origin") in ("isolated_native_fixture","actual_game"),"origin")
    need(r.get("dxvk_entry")=="public-v2" and r.get("registry")=="original"
         and r.get("writer")=="original","unapproved second toggle")
    need(all(r.get(k) is True for k in ("original_queue_ordered",
         "uid_source_authorized","pixels_replies_state_equal","epoch_stable",
         "reply_barriers_ordered")),"original order/UID/pixel/reply")
    need(nat(r.get("draw_count")) and r["draw_count"]>0 and r["draw_count"]%batch==0,"draws")
    need(nat(r.get("record_count")) and r["record_count"]>0,"records")
    nblocks=r.get("blocks")
    need(nat(nblocks) and nblocks>0 and nblocks<=4096,"blocks")
    for field in ("record_counts","block_body_bytes","k_capacity"):
        need(type(r.get(field))==list and len(r[field])==nblocks,"missing "+field)
    need(nat(r.get("granted_bytes")) and r["granted_bytes"]>0,"actual grant")
    physical=0;records=0;padding=0
    for n,body,k in zip(r["record_counts"],r["block_body_bytes"],r["k_capacity"]):
        need(nat(n) and 1<=n<=64 and nat(k) and n<=k<=64,"K/N bounds")
        need(nat(body) and 80<=body<=8192,"M100 body bound")
        if r["protocol"]=="MUP1":need(k==n,"MUP1 dynamic prefix")
        pre=64+4*(n if r["protocol"]=="MUP1" else k)
        need(pre+body<=r["granted_bytes"],"original UploadPool grant exceeded")
        physical+=pre+body;records+=n
        padding+=4*(k-n) if r["protocol"]=="MUP2" else 0
    need(records==r["record_count"] and physical==r.get("physical_bytes"),"physical bytes / records")
    need(r.get("original_queue_publications")==nblocks and r.get("ack_count")==nblocks,"FIFO/ACK count")
    cpu=("client_cpu_ns","host_cpu_ns","dxvk_cpu_ns","registry_cpu_ns")
    aux=("wait_ns","oldest_queue_ns","input_latency_ns","va_largest_free_bytes")
    need(all(r.get(k) is None or num(r[k]) for k in cpu+aux),"invalid CPU/aux fields")
    need(r.get("cpu_disjoint") in (True,False,None),"CPU nesting provenance")
    return {"padding_bytes":padding,"physical_bytes_per_draw":physical/r["draw_count"]}
def audit(doc):
    need(type(doc)==dict and doc.get("schema")==SCHEMA
         and doc.get("m100_header_sha256")==WIRE,"wrong protocol schema/ABI")
    pairs=doc.get("pairs")
    need(type(pairs)==list and 0<len(pairs)<=1000,"pairs")
    rows=[];seen=set()
    for pair in pairs:
        need(type(pair)==dict and pair.get("batch_bin") in (1,2,4,8,16)
             and pair.get("workload") in ("static","churn")
             and type(pair.get("pair_id"))==str and 0<len(pair["pair_id"])<=80,"pair identity")
        key=(pair["batch_bin"],pair["workload"],pair["pair_id"])
        need(key not in seen,"duplicate pair");seen.add(key)
        rr=pair.get("runs")
        need(type(rr)==list and len(rr)==2 and
             {r.get("protocol") for r in rr}=={"MUP1","MUP2"},"pair modes")
        a=next(r for r in rr if r["protocol"]=="MUP1")
        b=next(r for r in rr if r["protocol"]=="MUP2")
        ma=run(a,pair["batch_bin"]);mb=run(b,pair["batch_bin"])
        compare=("source_sha","client_sha","host_sha","dxvk_sha","original_inputs_sha",
                 "pixels_sha","replies_sha","uid_order_sha","record_layout_sha",
                 "draw_count","record_count","origin","granted_bytes")
        need(all(a[k]==b[k] for k in compare),"not a one-variable source/input/pixel comparison")
        actors=("client_cpu_ns","host_cpu_ns","dxvk_cpu_ns","registry_cpu_ns")
        known=all(r["cpu_disjoint"] is True and all(r[k] is not None for k in actors) for r in rr)
        if not known:need(all(r[k] is None for r in rr for k in actors),"overlap/partial CPU must be null")
        saving=sum(a[k]-b[k] for k in actors)*1000/a["draw_count"] if known else None
        rows.append({"pair_id":pair["pair_id"],"batch_bin":pair["batch_bin"],
          "workload":pair["workload"],"source_origin":a["origin"],
          "mup2_padding_bytes":mb["padding_bytes"],
          "physical_bytes_per_draw_mup1":ma["physical_bytes_per_draw"],
          "physical_bytes_per_draw_mup2":mb["physical_bytes_per_draw"],
          "exclusive_cpu_saved_ns_per_1000_draw":saving,
          "game_speedup_proven":False,"displayed_p99_ms":None})
    return {"schema":"ldb.s4.m105.mup2-review-v1","stage":"OFFLINE_ONLY",
      "pairs":rows,"real_pool_credit_wait_ns":None,"actual_scene_batch_histogram":None,
      "physical_display_p99_ms":None,"unattested_source_claims":True,"m106_approved":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:r=audit(json.loads(a.input.read_text(encoding="utf-8")));status=0
    except (ValueError,OSError) as e:
        r={"schema":"ldb.s4.m105.mup2-review-v1","stage":"FAIL_CLOSED","errors":[str(e)],"m106_approved":False};status=2
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(r["stage"]);return status
if __name__=="__main__":raise SystemExit(main())

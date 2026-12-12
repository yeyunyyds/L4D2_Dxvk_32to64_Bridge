#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M104 phase 2: fail-closed one-variable M105 native path and public/API isolation.

Strictly a post-game/offline reviewer; not a profiler, benchmark or GPU reader.
Metric input is an external evidence claim until the original logs/PEs are audited.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

WIRE="1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff"
GOLDEN="fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a"
UPSTREAM="2b1a284f8453baa2bd193709b67e5183074c74ba"
M105_HOST_INTERFACE="1b9f5b076ff465a8b5cb1852fd7d1c244b14f043c7f88a5654d109705e0822a0"
SOURCE_AUDIT="https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49035687502"
PIXEL_PROOF="https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49033624205"
AUDIT_SCHEMA="ldb.s4.m104.m105-one-variable-pairs.v1"
RESULT_SCHEMA="ldb.s4.m104.m105-layer-audit.v1"
PHASES={
    "A-vs-v5":{"control":"A","candidate":"C-v5","isolated":"none","purpose":"frozen old-route reference, NOT an isolated new optimization"},
    "v5-vs-m105-public":{"control":"C-v5","candidate":"M105-public","isolated":"none","purpose":"full stack transition, NOT evidence for a single layer"},
    "public-vs-internal":{"control":"M105-public","candidate":"M105-internal","isolated":"dxvk-entry","purpose":"same actual DLL/source and game workload, switch only public setter to true internal receiver"},
    "s2-writer-only":{"control":"M105-public","candidate":"M105-writer-alt","isolated":"client-writer","purpose":"only S2 source writer ON/OFF; receiver, registry and Host same"},
    "s3-registry-only":{"control":"M105-public","candidate":"M105-registry-alt","isolated":"resource-registry","purpose":"only S3 resource lookup ON/OFF; writer, Host, receiver same"},
}
BATCHES=(1,2,4,8,16)
WORK=("static","churn")
ACTORS=("client","host","dxvk","registry")
COMPONENTS=("client_prevalidate","client_fnv","client_write","client_lockwait",
            "host_header","host_uid_source","host_legacy_scan","dxvk_fnv",
            "dxvk_descriptor","dxvk_uid_oracle","dxvk_public_setdraw",
            "dxvk_internal_apply","dxvk_resource_pin","dxvk_execute",
            "registry_register","registry_acquire","registry_release","registry_destroy")
COUNTERS=("original_uid_verified","host_body_opcode_visits",
          "host_snapshot_rebuilds","host_scalar_replays",
          "dxvk_decode_count","public_d3d9_setdraw_calls",
          "true_dxvk_internal_setdraw_calls","fnv_bytes_client",
          "fnv_bytes_dxvk","copied_payload_bytes","resource_pins",
          "resource_releases","delivered_blocks")
AUX=("elapsed_wall_ns","wait_wall_ns","queue_oldest_ns",
     "input_latency_ns","x86_largest_free_bytes","max_inflight")
class InvalidVariant(ValueError):pass
def check(x,message):
    if not x:raise InvalidVariant(message)
def ishash(s):return type(s) is str and len(s)==64 and set(s)<=set("0123456789abcdef")
def nonnegative(v):return type(v) in (float,int) and math.isfinite(v) and v>=0
def dump(o):return (json.dumps(o,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def median(v):return statistics.median(v) if v else None

def protocol():
    return {
      "schema":"ldb.s4.m104.m105-phase2-prereg.v1",
      "basis":"central #29 7661265811; S4 #24 7661258267",
      "m100_wire_header_sha256":WIRE,
      "original_m100_304B_golden_sha256":GOLDEN,
      "original_m105_host_seam_sha256":M105_HOST_INTERFACE,
      "upstream_dxvk261_source":UPSTREAM,
      "phases":[{"phase":k,**v} for k,v in PHASES.items()],
      "first_fidelity_gate":"full source UID oracle from original PSCS writer/queue, original same-build pixels and default-OFF fallback; fixture UID 500..505 is not production evidence",
      "original_m105_prepared_runtime_hook_present":False,
      "original_m105_V2_full_raster_path_currently_fixture_not_game":True,
      "native_full_raster_fixture_source":PIXEL_PROOF,
      "real_original_pscs_prepared_audit":SOURCE_AUDIT,
      "control":[
          "same map, content, GPU settings, original API count, UID/commands/replies, input and output hashes",
          "identical record boundaries, batch sizes, 1/2/4/8/16+ Draw, static/churn",
          "one PE set and exact official261 DXVK image for public-vs-internal isolation",
          "source-locked actual original writer, UID authorization, original queue/lease and Reset",
          "same monitoring probes; tested observer overhead separately",
      ],
      "each_mode_required":["A","C-v5","M105-public","M105-internal",
                           "M105-writer-alt","M105-registry-alt"],
      "actual_ISOLATED_changes":"only internal DXVK entry, only S2 writer, or only S3 registry; no ABI or render quality change",
      "paired_order":"3 same-route noise pairs, 6 pairs balanced 3 AB / 3 BA per workload and batch",
      "native_process_cpu":"per 1000 real Draws, disjoint x86 Client + exclusive x64 Host + exclusive DXVK + registry/lifecycle; mandatory nested CPU exclusion",
      "component_costs":"keep FNV, UID, fixed Host header, public D3D9 calls, true DXVK internal state/execution, registry Pin, bytes and bytes copied separate; components are subsets, NOT additional whole-process CPU",
      "source_identity_gate":"real original per-run PE hash and producer/receiver evidence, no fixture-to-game promotion",
      "hard_stop":[
          "no full-frame/state/UID/HRESULT parity, source UID gaps guessed or unapproved V1 fallback",
          "M105 successful block scans Host opcode body, rebuilds snapshot or scalar-replays",
          "M105-internal performs any original public D3D9 Set/Draw call or decodes record twice",
          "unmatched original record count, game workload, PE identity, producer queue or observer flags",
      ],
      "no_automatic_stop_if":"small batches slower but truly observed high-pressure high-batch stable whole-chain improvement exceeds noise; publication requires separate approval",
      "presentmon_gate":"M95-M99 physically displayed PresentMon PID/swapchain/ETW loss and 3 A/A + 5 ABBA only after M105 actual game gate",
      "actual_game_P99_ms":None,
      "actual_M105_end_to_end_CPU_ns_per_1k":None,
      "actual_high_pressure_batch_histogram":None,
      "no_request_for_separate_S4_install":True,
    }

def validate_run(r):
    check(type(r) is dict,"run must be a map")
    check(r.get("mode") in {v for p in PHASES.values() for v in
          (p["control"],p["candidate"])},"unknown comparison mode")
    check(r.get("origin") in ("synthetic_fixture","native_multi_process_fixture","actual_game"),
          "source and fixture must be distinguishable")
    ids=r.get("identity")
    check(type(ids) is dict and
          all(ishash(ids.get(x)) for x in ("client","host","dxvk","registry",
                                            "original_inputs","frame_pixels","original_reply_state")),
          "source/full-frame/PE identifiers must be exact SHA256")
    check(ids.get("m100_abi_sha256")==WIRE and ids.get("golden_sha256")==GOLDEN and
          ids.get("official_upstream")==UPSTREAM,"wrong M100/official DXVK identity")
    check(r.get("oracle_provenance") in ("fixture","original-pscs-authorized",
                                         "unknown"),
          "original UID authority must be explicit")
    check(r.get("receiver_path") in ("legacy","m105-public","m105-internal"),
          "receiver path missing")
    if r["mode"]=="M105-internal":
        check(r["receiver_path"]=="m105-internal","internal must actually use internal entry")
    if r["mode"] in ("M105-public","M105-writer-alt","M105-registry-alt"):
        check(r["receiver_path"]=="m105-public","public control must use public route")
    if r["mode"] in ("A","C-v5"):
        check(r["receiver_path"]=="legacy","legacy baseline cannot be M105")
    for key in ("draws","record_count","original_uid_count","original_reply_count"):
        check(type(r.get(key)) is int and r[key]>=0,"original commands/UID denominators missing")
    check(r["draws"]>0 and r["record_count"]>0 and
          r["original_uid_count"]==r["record_count"],
          "logical original UID/record count mismatch")
    for k in ("uid_reply_pixels_state_equal","resource_lifetime_valid",
              "original_execution_order_equal"):
        check(r.get(k) is True,"cannot compare non-equivalent output/UID/lifetime")
    check(r.get("probe_state") in ("off","calibrated"),"unbounded probe overhead invalid")
    check(r.get("cpu_disjoint") in (True,False,None),"CPU nesting provenance required")
    cpu=r.get("actor_thread_cpu_ns")
    check(type(cpu) is dict and set(cpu)==set(ACTORS) and
          all(v is None or nonnegative(v) for v in cpu.values()),
          "actor CPU must be explicit and disjoint or null")
    components=r.get("component_cpu_ns")
    check(type(components) is dict and set(components)==set(COMPONENTS) and
          all(v is None or nonnegative(v) for v in components.values()),
          "named component CPU must be present, missing=null")
    if r.get("component_spans_disjoint") is False:
        check(all(v is None for v in components.values()),"nested component CPU not exclusive")
    counts=r.get("observed_counts")
    check(type(counts) is dict and set(counts)==set(COUNTERS) and
          all(v is None or (type(v) is int and v>=0) for v in counts.values()),
          "original true-path counters missing or fake negative")
    for name in AUX:
        check(r.get(name) is None or nonnegative(r[name]),
              "wall/wait/queue/VA values must be explicit or null")
    if r["receiver_path"].startswith("m105-"):
        # Structure cannot be inferred from a quiet host log.
        check(counts["host_body_opcode_visits"]==0 and
              counts["host_snapshot_rebuilds"]==0 and
              counts["host_scalar_replays"]==0 and
              counts["dxvk_decode_count"]==r["record_count"],
              "M105 requires actual Host zero body/snapshot/replay and DXVK one decode")
        check(counts["original_uid_verified"]==r["original_uid_count"],
              "M105 UID v2 must validate all original recorded UID")
        check(counts["resource_pins"] is not None and
              counts["resource_releases"]==counts["resource_pins"],
              "no unbalanced S3 Pin lifetime")
        if r["receiver_path"]=="m105-internal":
            check(counts["public_d3d9_setdraw_calls"]==0,
                  "internal receiver still uses public D3D9 setters/Draw")
        else:
            check(counts["public_d3d9_setdraw_calls"] is not None and
                  counts["public_d3d9_setdraw_calls"]>0,
                  "public D3D9 M105 control must actually exercise public entry")
    return r

def audit(document):
    check(type(document) is dict and document.get("schema")==AUDIT_SCHEMA and
          document.get("m100_header_sha256")==WIRE and
          document.get("m105_host_interface_sha256")==M105_HOST_INTERFACE and
          document.get("upstream_dxvk261")==UPSTREAM,
          "wrong source-lock/phase2 schema")
    src=document.get("pairs")
    check(type(src) is list and 0<len(src)<=2000,"bounded actual pair entries required")
    groups={}
    for record in src:
        check(type(record) is dict and
              record.get("phase") in PHASES and
              type(record.get("draws_per_batch")) is int and
              record["draws_per_batch"] in BATCHES and
              record.get("workload") in WORK and
              type(record.get("pair_id")) is str and
              0<len(record["pair_id"])<=72,"unknown batch/phase/ID")
        runs=record.get("runs")
        check(type(runs) is list and len(runs)==2,"paired modes require exactly two runs")
        a=validate_run(runs[0]);b=validate_run(runs[1])
        check([a.get("position"),b.get("position")]==[1,2] and
              {a.get("mode"),b.get("mode")}==
              {PHASES[record["phase"]]["control"],PHASES[record["phase"]]["candidate"]},
              "phase must compare exactly planned two modes in known order")
        check(all(r["draws"]%record["draws_per_batch"]==0 for r in (a,b)) and
              a["draws"]==b["draws"] and a["record_count"]==b["record_count"] and
              a["original_reply_count"]==b["original_reply_count"] and
              a["identity"]["original_inputs"]==b["identity"]["original_inputs"] and
              a["identity"]["frame_pixels"]==b["identity"]["frame_pixels"] and
              a["identity"]["original_reply_state"]==b["identity"]["original_reply_state"] and
              a["origin"]==b["origin"],
              "paired original command/output/UID/Draw/capture source mismatch")
        phase=record["phase"]
        isolated=PHASES[phase]["isolated"]
        if isolated!="none":
            # ORDER-BALANCED AB/BA: orient by control vs candidate, never by
            # launch position 1/2 (reversed trials are a first-class case).
            control=next(r for r in (a,b) if r["mode"]==PHASES[phase]["control"])
            candidate=next(r for r in (a,b) if r["mode"]==PHASES[phase]["candidate"])
            xa=control["identity"];xb=candidate["identity"]
            # Same PE set must contain both toggle paths: never swap bits in place
            # or smuggle an alternative client/Host/DXVK renderer into one-variable.
            check(all(xa[field]==xb[field] for field in ("client","host","dxvk",
                                                        "registry")),
                  "one-variable experiment must use identical actual PE/source hashes")
            keys=("writer_enabled","registry_enabled","internal_receiver_enabled")
            before=control.get("toggles");after=candidate.get("toggles")
            check(type(before) is dict and type(after) is dict and
                  set(before)==set(after)==set(keys) and
                  all(type(before[k]) is bool and type(after[k]) is bool for k in keys),
                  "source-locked explicit toggles required")
            changed=[k for k in keys if before[k]!=after[k]]
            expected={"client-writer":"writer_enabled",
                      "resource-registry":"registry_enabled",
                      "dxvk-entry":"internal_receiver_enabled"}[isolated]
            check(changed==[expected] and
                  before[expected] is False and after[expected] is True,
                  "exactly one planned layer must change, from OFF to ON")
            if isolated=="dxvk-entry":
                check(before["internal_receiver_enabled"] is False and
                      after["internal_receiver_enabled"] is True,
                      "true internal entry is not source-isolated")
        key=(phase,record["draws_per_batch"],record["workload"],record["pair_id"])
        check(key not in groups,"duplicate original pair id")
        groups[key]=(a,b)
    result={}
    for phase,batch,work,_ in sorted(groups):
        name=f"{phase}:{batch}:{work}"
        result.setdefault(name,[])
    for (phase,batch,work,pairid),runs in groups.items():
        label=f"{phase}:{batch}:{work}"
        control=next(r for r in runs if r["mode"]==PHASES[phase]["control"])
        candidate=next(r for r in runs if r["mode"]==PHASES[phase]["candidate"])
        cpu_known=all(r["cpu_disjoint"] is True and
                      all(v is not None for v in r["actor_thread_cpu_ns"].values())
                      for r in (control,candidate))
        normalized=(1000/control["draws"])
        by_actor={actor:((control["actor_thread_cpu_ns"][actor]-
                         candidate["actor_thread_cpu_ns"][actor])*normalized
                          if cpu_known else None) for actor in ACTORS}
        savings=sum(by_actor.values()) if cpu_known else None
        component={
           x:((control["component_cpu_ns"][x]-candidate["component_cpu_ns"][x])
              *normalized if control["component_cpu_ns"][x] is not None and
              candidate["component_cpu_ns"][x] is not None and
              all(r.get("component_spans_disjoint") is True for r in
                  (control,candidate)) else None)
           for x in COMPONENTS}
        aux={x:(control[x]-candidate[x])*normalized
             if control.get(x) is not None and candidate.get(x) is not None
             else None for x in AUX}
        result[label].append({
          "pair_id":pairid,
          "control_first":control["position"]==1,
          "source_origin":control["origin"],
          "verified_original_game_uid_authority":all(
              r["oracle_provenance"]=="original-pscs-authorized" and
              r["origin"]=="actual_game" for r in (control,candidate)),
          "cpu_all_endpoints_disjoint":cpu_known,
          "total_thread_CPU_saved_ns_per_1000_Draw":savings,
          "CPU_by_actor_saved_ns_per_1000_Draw":by_actor,
          "CPU_component_saved_ns_per_1000_Draw_SUBSET_NOT_ADDITIVE":component,
          "wall_wait_queue_input_va_deltas":aux,
          "game_displayed_P99":None,
        })
    reports={}
    for label,pairs in sorted(result.items()):
        savings=[x["total_thread_CPU_saved_ns_per_1000_Draw"] for x in pairs]
        complete=len(pairs)>=6
        balanced=complete and sum(x["control_first"] for x in pairs)>=3 and sum(
                not x["control_first"] for x in pairs)>=3
        known=all(x is not None for x in savings)
        native=all(x["source_origin"]=="actual_game" and
                   x["verified_original_game_uid_authority"] for x in pairs)
        reports[label]={
          "pair_count":len(pairs),"balanced_3x3_ABBA":balanced,
          "all_disjoint_CPU_available":known,"actual_original_game_source_declared":native,
          "median_total_CPU_saved_ns_per_1000_Draw":median(savings) if known else None,
          "positive_direction_fraction":sum(x>0 for x in savings)/len(savings) if known else None,
          "valid_for_actual_game_improvement_claim":False,
          "original_raw_capture_and_source_not_independently_attested":True,
          "game_P99_ms":None,
          "separate_per_actor_costs":{
            a:median([p["CPU_by_actor_saved_ns_per_1000_Draw"][a] for p in pairs])
              if known else None for a in ACTORS},
          "separate_per_component_costs":{
            a:median([p["CPU_component_saved_ns_per_1000_Draw_SUBSET_NOT_ADDITIVE"][a]
                      for p in pairs])
              if all(p["CPU_component_saved_ns_per_1000_Draw_SUBSET_NOT_ADDITIVE"][a]
                     is not None for p in pairs) else None
              for a in COMPONENTS},
          "pairs":pairs,
        }
    return {
        "schema":RESULT_SCHEMA,
        "preregistered_protocol":protocol(),
        "source_input_sha256":sha(dump(document)),
        "phase_results":reports,
        "S4_never_claims_game_speedup_without_original_raw_display_and_CPU":True,
        "existing_M105_original_game_runtime_evidence":"NOT_YET_CONNECTED",
        "real_high_pressure_batch_distribution":None,
        "game_P99_ms":None,
        "overall_admission":"STRUCTURAL_ONLY__ORIGINAL_REAL_GAME_PROOF_NOT_AVAILABLE",
        "M100_WIRE_MODIFIED":False,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    cmd=p.add_subparsers(dest="command",required=True)
    a=cmd.add_parser("preregister");a.add_argument("--out",type=Path,required=True)
    a=cmd.add_parser("audit");a.add_argument("--input",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    v=p.parse_args()
    try:
        check(not v.out.exists(),"refuse overwrite original experiment audit")
        result=protocol() if v.command=="preregister" else audit(json.loads(v.input.read_bytes()))
        v.out.parent.mkdir(parents=True,exist_ok=True)
        v.out.write_bytes(dump(result))
        print("S4_M104_PHASE2_NO_UNVERIFIED_GAME_GAIN",v.command,v.out)
    except (InvalidVariant,OSError,ValueError,TypeError) as e:
        print("S4_M104_PHASE2_FAIL_CLOSED",e,file=sys.stderr)
        raise SystemExit(2)
if __name__=="__main__":main()

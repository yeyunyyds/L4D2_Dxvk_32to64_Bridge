#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 original NVIDIA IPC1 transport stress vectors and strict external trace oracle.

This is a SIDE-CAR test. It cannot prove original x86/x64 IPC works unless
S2 replays the generated vectors through its REAL original queues and supplies
a real two-process observed JSONL trace. No changes to NVIDIA IPC sources.
"""
import argparse
import hashlib
import json
import pathlib
import sys

NVIDIA_REV="9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
LDB_BASE="939bf4f102d5339fca0360f2f55a7267a64e2091"
ORIGINAL={
 "util_ipcchannel.h":"462334e4ff77762bab0aaf8c5841a3191bae3821",
 "util_atomiccircularqueue.h":"4be48dacb9e519919f7fe823e411584b656c52b5",
 "util_blockingcircularqueue.h":"3ed228a9889d109c7d867830406cfdc79ed0c542",
 "util_circularqueue.h":"e4a513ffb4c15e75cddcbeddaa5c3375474205c6",
 "util_circularbuffer.h":"79310b6cf624e11fb6974999622a545280fe2dd4",
 "util_bridgecommand.cpp":"a3bed63a88cbff78b5db8b7213b4373ea50bc8ec",
 "util_bridgecommand.h":"a555f8cbb84d5b02e4c93b05b63ca6c50cd92f38",
}
VERSION=1
# Fixed deterministic pseudo-data, intentionally NO random() nondeterminism.
def payload(uid,size,kind):
    if size<0:raise ValueError("negative size")
    seed=hashlib.sha256(f"IPC1-S3:{uid}:{kind}".encode()).digest()
    b=bytearray()
    nonce=0
    while len(b)<size:
        b+=hashlib.sha256(seed+nonce.to_bytes(8,"little")).digest()
        nonce+=1
    return bytes(b[:size])
def transfer(seq,kind,size,*,offset=0,pitch=0,pool="default",resource=0,epoch=1):
    uid=0x5000+seq
    return {
      "seq":seq,"uid":uid,"kind":kind,"size":size,"offset":offset,
      "pitch":pitch,"pool":pool,"resource":resource or seq,"epoch":epoch,
      "sha256":hashlib.sha256(payload(uid,size,kind)).hexdigest()
    }
def build():
    cases=[]
    def add(name,transfers,*,cmd_slots=8,data_words=4096,
            expect_cmd_wrap=False,expect_data_wrap=False,
            pressure="none",terminal="clean",limit_ms=12000):
        cases.append({
          "schema":VERSION,"name":name,"upstream_rev":NVIDIA_REV,
          "cmd_slots":cmd_slots,"data_words":data_words,
          "transfers":transfers,"expect_cmd_wrap":expect_cmd_wrap,
          "expect_data_wrap":expect_data_wrap,"pressure":pressure,
          "terminal":terminal,"limit_ms":limit_ms,
          "constraints":{"uid_order":"strict","host_checksum":"sha256",
                         "two_distinct_processes":True,
                         "replies":"exactly_once","unlock_after_lock":True}
        })
    add("vb_lock_unlock_partial",[
        transfer(i,"vb_lock",sz,offset=(i%4)*48,resource=101)
        for i,sz in enumerate([3,4,7,63,64,127,513],1)
    ],cmd_slots=8)
    add("ib_lock_unlock_unaligned",[
        transfer(20+i,"ib_lock",sz,offset=(i%5)*6,resource=202)
        for i,sz in enumerate([2,6,14,30,62,126,510],1)
    ],cmd_slots=8)
    add("texture_pitch_row_upload",[
        transfer(40+i,"texture_lockrect",pitch*height,pitch=pitch,
                 resource=303,pool=pool)
        for i,(pitch,height,pool) in enumerate([
          (16,1,"default"),(16,9,"managed"),
          (256,4,"default"),(512,5,"managed"),(1024,8,"default")
        ],1)
    ],data_words=8192)
    add("alternating_tiny_and_large",[
        transfer(80+i,("vb_lock","ib_lock","texture_lockrect")[i%3],
                 [1,8192,3,16384,7,64,4097,2,8191,63,1025,5][i],
                 resource=410+(i%3))
        for i in range(12)
    ],cmd_slots=16,data_words=5000,expect_data_wrap=True)
    add("command_queue_wrap_only",[
        transfer(120+i,"vb_lock",4,resource=501) for i in range(52)
    ],cmd_slots=8,data_words=4096,expect_cmd_wrap=True)
    add("data_queue_wrap_only",[
        transfer(200+i,"texture_lockrect",[64,96,128,17,32,80][i%6],
                 resource=602) for i in range(34)
    ],cmd_slots=64,data_words=256,expect_data_wrap=True)
    add("command_and_data_wrap_independent",[
        transfer(250+i,("ib_lock","vb_lock","texture_lockrect")[i%3],
                 [19,37,49,95,113,32,17][i%7],resource=704+(i%3))
        for i in range(67)
    ],cmd_slots=8,data_words=192,
        expect_cmd_wrap=True,expect_data_wrap=True)
    add("command_queue_full_reader_stalled",[
        transfer(400+i,"vb_lock",16,resource=811) for i in range(22)
    ],cmd_slots=8,data_words=2048,
        expect_cmd_wrap=True,pressure="withhold_cmd_reader_then_release")
    add("data_queue_overwrite_reader_stalled",[
        transfer(500+i,"texture_lockrect",[116,60,93,7,31][i%5],
                 resource=912) for i in range(27)
    ],cmd_slots=32,data_words=128,expect_data_wrap=True,
        pressure="withhold_data_reader_then_release")
    add("scene_change_release_then_recreate",[
        transfer(600+i,("vb_lock","ib_lock","texture_lockrect")[i%3],
                 [17,127,1024,33,255,2048][i%6],
                 resource=(1000+i//6 if i<12 else 2000+(i-12)//6),\n                 epoch=(1 if i<12 else 2)) for i in range(24)
    ],cmd_slots=8,data_words=8192,expect_cmd_wrap=True,
        pressure="release_all_then_new_epoch")
    add("nonconsumer_full_queue_watchdog_negative",[
        transfer(700+i,"vb_lock",8,resource=1101) for i in range(18)
    ],cmd_slots=8,data_words=1024,terminal="expected_timeout",
        pressure="never_consume_cmd",limit_ms=2500)
    # Reject overflow-prone oversized blobs and duplicate identifiers.
    for c in cases:
        assert c["cmd_slots"]>=4 and c["data_words"]>64
        assert c["limit_ms"]>0
        uids=[r["uid"] for r in c["transfers"]]
        assert len(uids)==len(set(uids))
        assert all(0 <= t["size"]<c["data_words"]*4 for t in c["transfers"])
    return cases
def jsonl(path):
    with pathlib.Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
def gitblob(path):
    raw=pathlib.Path(path).read_bytes().replace(b"\r\n",b"\n")
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def source_lock(root):
    root=pathlib.Path(root)
    for name,expected in ORIGINAL.items():
        p=root/name
        if not p.is_file():
            raise ValueError(f"UPSTREAM_SOURCE_MISSING {name}")
        actual=gitblob(p)
        if actual!=expected:
            raise ValueError(f"UPSTREAM_SOURCE_DRIFT {name} expected={expected} actual={actual}")
    return {"upstream_rev":NVIDIA_REV,"sha_match_count":len(ORIGINAL)}
def _invalid(message):
    raise ValueError(message)
def validate(case,observed):
    """Only real S2 adapter traces qualify: no fabricated success when absent."""
    expected=case["transfers"]
    if not observed:_invalid("EMPTY_TRACE_NOT_PROOF")
    begins=[e for e in observed if e.get("event")=="begin"]
    if len(begins)!=2 or {x.get("role") for x in begins}!={"client32","host64"}:
        _invalid("MISSING_TRUE_TWO_PROCESS_ROLES")
    by_role={e["role"]:e for e in begins}
    if not all(isinstance(e.get("pid"),int) and e["pid"]>0 for e in begins):
        _invalid("MISSING_NATIVE_PIDS")
    if by_role["host64"]["pid"]==by_role["client32"]["pid"]:
        _invalid("SAME_PID_IS_NOT_CROSS_PROCESS")
    if any(e.get("run")!=case["name"] for e in observed):
        _invalid("TRACE_RUN_MISMATCH")
    # "observed_source" must be reported by S2 from the real instrumented
    # pre-build input and not guessed by the vector generator.
    if any(e.get("source_revision")!=NVIDIA_REV for e in begins):
        _invalid("UPSTREAM_REVISION_NOT_ATTESTED")
    if any(e.get("source_sha_match") is not True for e in begins):
        _invalid("UPSTREAM_BLOBS_NOT_ATTESTED")
    if case["terminal"]=="expected_timeout":
        timeouts=[e for e in observed if e.get("event")=="timeout"]
        if len(timeouts)!=1 or timeouts[0].get("reason") not in (
           "full_command_queue","watchdog_terminated"):
            _invalid("EXPECTED_QUEUE_FULL_TIMEOUT_ABSENT")
        if not 0<int(timeouts[0].get("elapsed_ms",0))<=case["limit_ms"]+1500:
            _invalid("TIMEOUT_NOT_BOUNDED")
        # This is a NEGATIVE counterexample, not a green upload test.
        if any(e.get("event")=="complete" and e.get("status")=="success"
               for e in observed):_invalid("TIMEOUT_FAKED_AS_SUCCESS")
        return "EXPECTED_TIMEOUT_NEGATIVE_NOT_THROUGHPUT_PASS"
    if any(e.get("event")=="timeout" for e in observed):
        _invalid("UNEXPECTED_TIMEOUT")
    phases=("submitted","received","replied","acknowledged")
    bykey={}
    for idx,e in enumerate(observed):
        phase=e.get("event")
        if phase not in phases:continue
        seq=e.get("seq")
        if not isinstance(seq,int):_invalid("UNBOUNDED_SEQ")
        bucket=bykey.setdefault(seq,{})
        if phase in bucket:_invalid(f"DUPLICATE_{phase.upper()}_SEQ_{seq}")
        bucket[phase]=(idx,e)
    if set(bykey)!={t["seq"] for t in expected}:
        _invalid("LOST_OR_FOREIGN_COMMAND")
    uid_previous=-1
    for t in expected:
        entries=bykey[t["seq"]]
        if set(entries)!=set(phases):_invalid(f"MISSING_PHASE_SEQ_{t['seq']}")
        indices=[entries[k][0] for k in phases]
        if indices!=sorted(indices):_invalid(f"ACK_BEFORE_HOST_RECEIVE_SEQ_{t['seq']}")
        if t["uid"]<=uid_previous:_invalid("SOURCE_UID_NOT_MONOTONIC")
        uid_previous=t["uid"]
        for phase in phases:
            _,e=entries[phase]
            for field in ("uid","kind","size","offset","pitch","pool","resource","epoch","sha256"):
                if e.get(field)!=t[field]:
                    _invalid(f"PAYLOAD_OR_METADATA_MISMATCH_{phase}_{field}_SEQ_{t['seq']}")
            role="client32" if phase in ("submitted","acknowledged") else "host64"
            if e.get("role")!=role:_invalid("EVENT_ROLE_FORGED")
    submitted=[bykey[t["seq"]]["submitted"][0] for t in expected]
    received=[bykey[t["seq"]]["received"][0] for t in expected]
    if submitted!=sorted(submitted) or received!=sorted(received):
        _invalid("FIFO_ORDER_BROKEN")
    for queue,key,cap,required in (
       ("command","cmd_pos",case["cmd_slots"],case["expect_cmd_wrap"]),
       ("data","data_pos",case["data_words"],case["expect_data_wrap"])
    ):
        if not required:continue
        events=[e for e in observed if e.get("event")=="cursor"
                and e.get("role")=="client32" and e.get("queue")==queue]
        if not events or any(not isinstance(e.get(key),int) or
                             not 0<=e[key]<cap for e in events):
            _invalid(f"MISSING_GENUINE_{queue.upper()}_CURSORS")
        if not any(x[key]>y[key] for x,y in zip(events,events[1:])):
            _invalid(f"{queue.upper()}_RING_WRAP_NOT_OBSERVED")
    if case["pressure"] in ("withhold_cmd_reader_then_release",
                            "withhold_data_reader_then_release"):
        stall=[e for e in observed if e.get("event")=="blocked"
               and e.get("queue")==(
                 "command" if "cmd" in case["pressure"] else "data")]
        release=[e for e in observed if e.get("event")=="unblocked"]
        if not stall or not release or observed.index(stall[0])>=observed.index(release[0]):
            _invalid("FULL_QUEUE_BACKPRESSURE_NOT_PROVEN")
    if case["pressure"]=="release_all_then_new_epoch":
        x=[e for e in observed if e.get("event")=="resource_release"]
        if len(x)!=1 or x[0].get("all_old_references_returned") is not True:
            _invalid("SCENE_CHANGE_OLD_RESOURCES_NOT_RELEASED")
        old=[t["seq"] for t in expected if t["epoch"]==1]
        new=[t["seq"] for t in expected if t["epoch"]==2]
        if not old or not new or max(bykey[q]["acknowledged"][0] for q in old)>=observed.index(x[0]) or min(bykey[q]["submitted"][0] for q in new)<=observed.index(x[0]):
            _invalid("SCENE_CHANGE_OLD_NEW_EPOCH_ORDER_BROKEN")
    ends=[e for e in observed if e.get("event")=="complete"]
    if len(ends)!=2 or {e.get("role") for e in ends}!={"client32","host64"}:
        _invalid("MISSING_BOTH_PROCESS_COMPLETION")
    if any(e.get("status")!="success" or e.get("exit_code")!=0 for e in ends):
        _invalid("NONZERO_PROCESS_EXIT")
    return "TRACE_REPLAY_CORRECT_NOT_DISPLAY_OR_FPS_PROOF"
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="cmd",required=True)
    gen=s.add_parser("generate");gen.add_argument("--out",required=True)
    lock=s.add_parser("source-lock");lock.add_argument("--root",required=True)
    check=s.add_parser("verify");check.add_argument("--case",required=True)
    check.add_argument("--trace",required=True)
    args=p.parse_args(argv)
    try:
        if args.cmd=="generate":
            pathlib.Path(args.out).parent.mkdir(parents=True,exist_ok=True)
            with open(args.out,"w",encoding="utf-8",newline="\n") as f:
                for c in build():f.write(json.dumps(c,sort_keys=True,separators=(",",":"))+"\n")
            print("IPC1_S3_UPSTREAM_STRESS_VECTORS_GENERATED count=11")
        elif args.cmd=="source-lock":
            result=source_lock(args.root)
            print("IPC1_S3_UPSTREAM_SEVEN_BLOBS_LOCK_PASS "+json.dumps(result))
        else:
            cases=jsonl(args.case)
            if len(cases)!=1:_invalid("EXPECT_ONE_CASE_PER_REPLAY")
            result=validate(cases[0],jsonl(args.trace))
            print("IPC1_S3_"+result)
        return 0
    except (ValueError,KeyError,AssertionError) as err:
        print("IPC1_S3_FAIL_CLOSED "+str(err),file=sys.stderr)
        return 2
if __name__=="__main__":raise SystemExit(main())

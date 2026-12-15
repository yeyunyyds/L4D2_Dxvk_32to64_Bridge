#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compose S2 diagnostics AFTER the real M #180 Client reoffer stage.

No game, packaging, or compiler invocation. M owns the final matching
Client32/Host64/DXVK image. Require --live for the consolidated field build;
no silently missing #178 or disabled diagnostics.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".deps/dxvk-remix/bridge/src"
WORK=ROOT/"work"
M_RECEIPT="m105-m-real-client32-reset-resetex-next-fffd-lab-callsite.json"
SENDER_RECEIPT="m105-m-client32-true-next-fffd-sender-source.json"
OLD_RECEIPT="m105-s2-actual-writer-terminal.json"
NATIVE_RECEIPT="m105-s2-native-draw-accepted.json"
LIVE_RECEIPT="m105-s2-live-draw-coverage.json"
OUT="m105-s2-package-source-composition.json"
DEVICE="client/d3d9_device.cpp"
UTIL="util/util_bridgecommand.h"
OLD="util/ipc_full/m105_original_create_device_client.h"
NEW="util/ipc_full/m105_m_original_client_next_fffd_sender.h"
FLAGS=["LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1",
       "LDB_M105_NEXT_ORIGINAL_CLIENT_REOFFER_LAB=1",
       "LDB_M105_S2_WRITER_EPOCH_COUNTERS=1",
       "LDB_M105_S2_NATIVE_DRAW_COUNTERS=1"]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def load(name):
    return json.loads((WORK/name).read_text("utf-8"))
def run(name):
    subprocess.run([sys.executable,str(ROOT/"scripts"/name)],cwd=ROOT,check=True)
def after(r,path):
    return r["source_sha256"][Path(path).name]["after"]

def compose(live):
    require(not (WORK/OUT).exists(),"duplicate composition")
    if live:
        require((ROOT/"scripts/m105_s2_stage_live_draw_coverage.py").is_file(),
                "#178 live stage not integrated; cannot prepare field diagnostics")
    for name in (OLD_RECEIPT,NATIVE_RECEIPT,LIVE_RECEIPT):
        require(not (WORK/name).exists(),"S2 stage already ran; start from fresh M #180 tree")
    m=load(M_RECEIPT); sender=load(SENDER_RECEIPT)
    require(m["schema"]=="ldb.m105.m.original-C53-Client32-Reset-ResetEx-real-next-fffd-lab-gated.v1" and
            m["original_client_Reset_and_ResetEx_both_true_next_0xfffd_sender_calls"] is True and
            m["original_Mode1_Mode2_from_config_restored_only_after_new_80B_ack"] is True and
            m["shipped_game_default_OFF"] is True and m["real_game_executed"] is False,
            "M #180 actual caller receipt missing")
    device=sha(BASE/DEVICE)
    before={k:sha(BASE/k) for k in (UTIL,OLD,NEW)}
    require(m["source_sha256"]["original_client_cpp_after"]==device and
            m["source_sha256"]["original_client_next_0xfffd_sender"]==before[NEW] and
            sender["source_sha256"]["new_sender_header"]==before[NEW],
            "M #180 original caller/sender digest mismatch")
    run("m105_s2_stage_actual_writer_terminal.py")
    a=load(OLD_RECEIPT)
    require(a["schema"]=="ldb.m105.s2.actual-writer-publication-terminal-source.v1" and
            a["source_sha256"][Path(UTIL).name]["before"]==before[UTIL] and
            a["source_sha256"][Path(OLD).name]["before"]==before[OLD] and
            after(a,UTIL)==sha(BASE/UTIL) and after(a,OLD)==sha(BASE/OLD),
            "#169 source chain mismatch")
    run("m105_s2_stage_native_draw_accepted.py")
    b=load(NATIVE_RECEIPT)
    require(b["schema"]=="ldb.m105.s2.native-draw-accepted-source.v1" and
            b["source_sha256"][Path(UTIL).name]["before"]==after(a,UTIL) and
            b["source_sha256"][Path(OLD).name]["before"]==after(a,OLD) and
            b["source_sha256"][Path(NEW).name]["before"]==before[NEW] and
            all(after(b,k)==sha(BASE/k) for k in (UTIL,OLD,NEW)),
            "#172 source chain mismatch")
    receipts=[M_RECEIPT,SENDER_RECEIPT,OLD_RECEIPT,NATIVE_RECEIPT]
    flags=FLAGS.copy()
    if live:
        run("m105_s2_stage_live_draw_coverage.py")
        c=load(LIVE_RECEIPT)
        require(c["schema"]=="ldb.m105.s2.live-draw-coverage-source.v1" and
                c["source_sha256"][Path(UTIL).name]["before"]==after(b,UTIL) and
                after(c,UTIL)==sha(BASE/UTIL),"#178 source chain mismatch")
        receipts.append(LIVE_RECEIPT);flags.append("LDB_M105_S2_LIVE_COVERAGE=1")
    require(sha(BASE/DEVICE)==device and sha(BASE/OLD)==after(b,OLD) and
            sha(BASE/NEW)==after(b,NEW),"S2 altered M reoffer callsite or prior chain")
    u=(BASE/UTIL).read_text("utf-8")
    require(u.count("originalNativeDrawEpoch().note(")==1 and
            u.count("M105_S2_WRITER_PUBLISHED_LIVE session=")==1,
            "S2 actual hooks missing or duplicated")
    if live:require(u.count("M105_S2_DRAW_LIVE_SOURCE session=")==1,"live hook missing")
    final={k:sha(BASE/k) for k in (DEVICE,UTIL,OLD,NEW)}
    for name in ("m105_s2_writer_epoch_publications.h","m105_s2_native_draw_epoch.h"):
        p="util/ipc_full/"+name;final[p]=sha(BASE/p)
    if live:
        p="util/ipc_full/m105_s2_live_draw_coverage.h";final[p]=sha(BASE/p)
    result={
      "schema":"ldb.m105.s2.package-source-composition.v1",
      "m_reoffer_cpp_unchanged":True,"live_coverage_staged":live,
      "required_client_compile_defines":flags,
      "final_source_sha256":final,
      "predecessor_receipt_sha256":{name:sha(WORK/name) for name in receipts},
      "requires_actual_x86_compile_and_pe_verification":True,
      "game_run":False,"fps_proven":False,"player_package":False,
      "full_draw_denominator":False
    }
    (WORK/OUT).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n","utf-8")
    print("S2_M105_PACKAGE_SOURCE_COMPOSITION_READY live=%d game=0"%live)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true",help="Require merged #178 live diagnostic stage")
    a=p.parse_args();compose(a.live)
if __name__=="__main__":main()

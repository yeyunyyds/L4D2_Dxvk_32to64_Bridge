# SPDX-License-Identifier: MIT
"""Restore exactly the original NVIDIA Host credit loop omitted by the LDB overlay.

Research-only source closure, NOT an algorithmic fix. Keep the existing
incomplete overlay as a named comparison; never edit the seven locked IPC files.
Optional low-rate read-only trace is confined to the test Host translation unit.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
from prepare_ipc1_nvidia_original import assert_bytes, ROOT

SITE = "bridge/src/server/main.cpp"
UPSTREAM_BLOB = "86434ece9002c1e05dea9af65efa97568dc450b9"
BEGIN = "    *DeviceBridge::getReaderChannel().serverDataPos = DeviceBridge::get_data_pos();"
END = "    const auto count = DeviceBridge::end_read_data();"
DECL = "bool gOverwriteConditionAlreadyActive = false;"
PULL = "      PULL_U(currentUID);"
HEADER = "    const Header rpcHeader = DeviceBridge::pop_front();"

def original_block(original):
    if original.count(BEGIN) != 1 or original.count(END) != 1 or original.count(DECL) != 1:
        raise ValueError("original Host credit boundaries drift")
    a, b = original.index(BEGIN), original.index(END)
    if a >= b:
        raise ValueError("original Host credit block disordered")
    block = original[a:b]
    for token in (
        "clientDataExpectedPos != -1",
        "serverResetPosRequired",
        "dataSemaphore->release(1)",
        "clientDataExpectedPos = -1",
    ):
        if block.count(token) != 1:
            raise ValueError("original Host credit operation missing/duplicate: "+token)
    return block

def closure_text(host, original, restore):
    block=original_block(original)
    if host.count(END)!=1 or host.count(HEADER)!=1 or host.count(PULL)!=1:
        raise ValueError("staged Host dispatch anchors missing/duplicate")
    if host.count(DECL)!=1:
        raise ValueError("original Host overwrite-state declaration missing/duplicate")
    # Concurrent S2 restored the production staging adapter. Reuse its
    # already staged PRE/POST observation sites and remove ONLY the exact
    # upstream credit block in the historical-A comparison binary.
    pre='ipc1S2LogCredit("PRE", ipc1S2ObservedUid, rpcHeader);'
    post='ipc1S2LogCredit("POST", ipc1S2ObservedUid, rpcHeader);'
    if host.count(pre)!=1 or host.count(post)!=1:
        raise ValueError("shared S2 PRE/POST observer missing/duplicate")
    if host.count(block)!=1 or host.count(BEGIN)!=1:
        raise ValueError("restored upstream block missing or not byte-identical")
    if not host.index(pre)<host.index(block)<host.index(post)<host.index(END):
        raise ValueError("upstream credit block not bracketed by same observer")
    if not restore:
        host=host.replace(block,"",1)
        if BEGIN in host or "dataSemaphore->release(1)" in host:
            raise ValueError("historical A still has original credit release")
    return host,block

def stage(source, restore):
    source=source.resolve()
    assert_bytes(source)
    blob=subprocess.check_output(["git","rev-parse","HEAD:"+SITE],cwd=source,text=True).strip()
    if blob!=UPSTREAM_BLOB:
        raise ValueError("original Host source Git blob drift")
    original=subprocess.check_output(["git","show","HEAD:"+SITE],cwd=source,text=True)
    target=source/SITE
    host=target.read_text(encoding="utf-8")
    result,block=closure_text(host,original,restore)
    target.write_text(result,encoding="utf-8",newline="\n")
    assert_bytes(source)
    receipt={
        "upstream_host_git_blob":blob,
        "original_host_credit_block_sha256":hashlib.sha256(block.encode()).hexdigest(),
        "historical_overlay_omitted_credit":True,
        "shared_s2_pre_post_observer_reused":True,
        "verbatim_original_host_credit_restored":restore,
        "source_original_seven_unchanged":True,
        "read_only_trace":True,
        "staged_host_sha256":hashlib.sha256(result.encode()).hexdigest(),
        "player_ready":False,
    }
    path=ROOT/"work/ipc1-native"/("credit-source-restored.json" if restore else "credit-source-omitted.json")
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("IPC1_S2_ORIGINAL_HOST_CREDIT_SOURCE_CLOSURE",json.dumps(receipt),flush=True)

def selftest():
    original=DECL+"\n"+BEGIN+"\n    // clientDataExpectedPos != -1\n    // serverResetPosRequired\n    // dataSemaphore->release(1)\n    // clientDataExpectedPos = -1\n"+END
    block=original_block(original)
    restored=DECL+"\n"+HEADER+"\n"+PULL+'\n    ipc1S2LogCredit("PRE", ipc1S2ObservedUid, rpcHeader);\n'+block+'    ipc1S2LogCredit("POST", ipc1S2ObservedUid, rpcHeader);\n'+END
    a,exact=closure_text(restored,original,False)
    b,_=closure_text(restored,original,True)
    assert exact not in a and b==restored and b.replace(exact,"",1)==a
    for h,o in ((restored+END,original),(restored+BEGIN,original),(restored,original.replace("dataSemaphore->release(1)","missing")),(restored.replace(PULL,""),original),(restored.replace(block,""),original)):
        try: closure_text(h,o,True)
        except ValueError: continue
        raise AssertionError("source closure accepted malformed source")
    print("IPC1_S2_HOST_CREDIT_SOURCE_CLOSURE_SELFTEST_PASS",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path)
    parser.add_argument("--restore",action="store_true")
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    if args.self_test:selftest()
    else:
        if not args.source:parser.error("--source required")
        stage(args.source,args.restore)

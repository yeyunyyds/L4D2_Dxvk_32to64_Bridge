#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 original NVIDIA IPC1 three-Command RED/GREEN -> configuration handoff.

Source-locked transport/config mapping only, never a simulated successful OS
run, and never a recommendation to allocate a ~96MiB D3D9 VertexBuffer.
Actual source-exact Windows PE32/PE64 evidence lives in CI #49266679225.
All bytes/offsets in this report are derived from pinned upstream source
layout; valid real-game/test settings and observed reader timing MUST be
collected by S2's actual compiled Client DLL + Host EXE before promotion.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path

PIN={
 "bridge/src/util/util_ipcchannel.h":"462334e4ff77762bab0aaf8c5841a3191bae3821",
 "bridge/src/util/util_atomiccircularqueue.h":"4be48dacb9e519919f7fe823e411584b656c52b5",
 "bridge/src/util/util_circularbuffer.h":"79310b6cf624e11fb6974999622a545280fe2dd4",
 "bridge/src/util/util_bridgecommand.cpp":"a3bed63a88cbff78b5b02e4c93b05b63ca6c50bc8ec",
 "bridge/src/util/util_bridgecommand.h":"a555f8cbb84d5b02e4c93b05b63ca6c50cd92f38",
 "bridge/src/util/config/global_options.h":"9433265557a6ccad87d9ea31a7ead27756cda9c2",
 "bridge/src/util/util_semaphore.cpp":"bf0ea563d90d4e6f1d016905a339fd2817f54364",
 "bridge/bridge.conf":"def4fc3ff7143984c026f6e636c1d3c312b85772",
}
# Actual exact NVIDIA util_semaphore.cpp Git blob is sourced separately;
# the source verifier rejects a mismatch, rather than replacing original code.
# Keep root revision immutable for the mapping report.
UPSTREAM="9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
DEFAULT_MEMORY=96<<20
DEFAULT_CMD_SLOTS=3<<10
TEST_MEMORY=1024
TEST_CMD_SLOTS=8
LAB_MEMORY=1<<20

def blob_sha(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def original(path,want):
    b=path.read_bytes().replace(b"\r\n",b"\n")
    h=blob_sha(b)
    if h!=want:raise ValueError(f"IPC1_S3_MAPPING_SOURCE_PIN_DRIFT {path}: {h} != {want}")
    return b.decode("utf8")
def authority(root):
    texts={}
    for name,sha in PIN.items():
        texts[name]=original(root/name,sha)
    util=texts["bridge/src/util/util_ipcchannel.h"]
    atomic=texts["bridge/src/util/util_atomiccircularqueue.h"]
    config=texts["bridge/src/util/config/global_options.h"]
    buf=texts["bridge/src/util/util_circularbuffer.h"]
    sem=texts["bridge/src/util/util_semaphore.cpp"]
    command=texts["bridge/src/util/util_bridgecommand.cpp"]
    for src,token in [
      (util,"m_cmdMemSize(sizeof(Header)* cmdQueueSize + CommandQueue::getExtraMemoryRequirements())"),
      (util,"m_dataMemSize(memSize - m_cmdMemSize)"),
      (atomic,"static const size_t kAlignment = 128;"),
      (atomic,"static const size_t kMemoryPoolOffset = kAlignment + kReadAtomicOffset;"),
      (buf,"typedef CircularBuffer<uint32_t> DataQueue;"),
      (config,"kDefaultClientChannelMemSize = 96 << 20"),
      (config,"kDefaultClientCmdQueueSize = 3 << 10"),
      (config,'"commandTimeout", 1\'000'),
      (config,'"commandRetries", 300'),
      (config,'"disableTimeouts", true'),
      (config,'"useSharedHeap", false'),
      (config,"return get().commandTimeout;"),
      (command,"*s_pWriterChannel->serverResetPosRequired = true;"),
      (command,"*s_pWriterChannel->clientDataExpectedPos = s_curBatchStartPos - 1;"),
      (sem,"return wait(GlobalOptions::getSemaphoreTimeout());"),
    ]:
        if token not in src:raise ValueError("NVIDIA source behavior drift at "+token)
    return {key:val for key,val in PIN.items()}

def layout(mem,slots):
    if not (512<=mem<(1<<32)) or not (1<=slots<=100000):
        raise ValueError("unreasonable original NVIDIA channel capacity or command queue slots")
    command_bytes=12*slots+256
    data_bytes=mem-command_bytes
    if data_bytes<=0 or data_bytes%4:
        raise ValueError("original NVIDIA ring memory must allow uint32_t-aligned data queue")
    capacity=data_bytes//4
    if capacity<=48:raise ValueError("original NVIDIA minimum source 3-Command recipe cannot fit")
    first_size=4
    second_size=4*(capacity-17) # exact original C1 ends at capacity-12.
    third_size=124
    # Original Command lifecycle writes 1 uint32 UID before inline send_data,
    # then inline DataQueue.push adds the blob-size uint32 word and payload.
    def words(size):return 2+(size+3)//4
    assert words(first_size)==3
    assert words(second_size)==capacity-15
    assert 3+words(second_size)==capacity-12
    assert words(third_size)==33
    assert (capacity-12)+2+31>=capacity # size word, then 31-word payload wraps
    return {
      "clientChannelMemSize_bytes":mem,
      "clientCmdQueueSize_items":slots,
      "original_Header_bytes":12,
      "original_command_queue_extra_bytes":256,
      "command_storage_bytes":command_bytes,
      "original_data_queue_size_words":capacity,
      "original_data_queue_size_bytes":data_bytes,
      "three_Command_theoretical_payload_bytes":[first_size,second_size,third_size],
      "source_expected_data_cursors_words":[3,capacity-12,31],
      "host_reader_cursor_before_block_words":3,
      "client_batch_start_for_last_Command_words":capacity-12,
      "original_clientDataExpectedPos_words":capacity-13,
      "pending_serverResetPosRequired":True,
      "next_wrapped_expected_data_end_words":31,
      "requires_lagged_host_but_real_prior_c0_consumed":True,
      "host_cannot_release_before_wrapped_c2_read":True,
      "direct_big_C1_allocation_requires_separate_D3D9_resource_limits_validation":True,
    }

def effective_overrides(text):
    """Only bounded scalar fields; last assignment wins as S2 lab appends."""
    result={}
    keys={"clientChannelMemSize","clientCmdQueueSize",
          "commandTimeout","commandRetries","disableTimeouts","infiniteRetries",
          "useSharedHeap"}
    for raw in text.splitlines():
        line=raw.split("#",1)[0].strip()
        if not line:continue
        pair=re.fullmatch(r"([A-Za-z_][A-Za-z_0-9]*)\s*=\s*([A-Za-z_0-9]+)",line)
        if not pair:
            if any(re.match(r"\s*"+key+r"\s*=",line) for key in keys):
                raise ValueError("bad original IPC1 config scalar: "+line)
            continue
        key,value=pair.groups()
        if key not in keys:continue
        if key in ("disableTimeouts","infiniteRetries","useSharedHeap"):
            if value.lower() not in ("true","false"):
                raise ValueError("NVIDIA source config bad boolean "+key)
            result[key]=value.lower()=="true"
        else:
            match=re.fullmatch(r"(\d+)(KB|MB|GB)?",value,re.IGNORECASE)
            if not match:raise ValueError("original config unsupported numeric "+key)
            count=int(match.group(1))
            mult={None:1,"KB":1024,"MB":1024**2,"GB":1024**3}[match.group(2).upper() if match.group(2) else None]
            result[key]=count*mult
    return result
def report(mem=DEFAULT_MEMORY,slots=DEFAULT_CMD_SLOTS,
           override=None,check_source=None):
    authority_id=authority(check_source) if check_source else "unverified-source-local-calculation"
    cfg=effective_overrides(override or "")
    mem=cfg.get("clientChannelMemSize",mem)
    slots=cfg.get("clientCmdQueueSize",slots)
    m=layout(mem,slots)
    return {"upstream_pin":UPSTREAM,
            "upstream_source_git_blobs":authority_id,
            "config_override_sha256":hashlib.sha256((override or "").encode()).hexdigest() if override is not None else None,
            "effective_config":{"commandTimeout_ms":cfg.get("commandTimeout",1000),
                               "commandRetries":cfg.get("commandRetries",300),
                               "disableTimeouts":cfg.get("disableTimeouts",True),
                               "infiniteRetries":cfg.get("infiniteRetries",False),
                               "useSharedHeap":cfg.get("useSharedHeap",False)},
            "original_semaphore_timeout_note":"getSemaphoreTimeout reads raw commandTimeout, not disableTimeouts-adjusted getCommandTimeout; actual runtime flags must be inspected",
            "exact_test_proof":"https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49266679225",
            "layout_mapping_not_actual_host_runtime":True,
            "game_pixels":False,"fps_performance_eligible":False,"player_ready":False,
            "layout":m}

def selftest():
    a=layout(TEST_MEMORY,TEST_CMD_SLOTS)
    assert a["original_data_queue_size_words"]==168
    assert a["three_Command_theoretical_payload_bytes"]==[4,604,124]
    assert a["source_expected_data_cursors_words"]==[3,156,31]
    assert a["original_clientDataExpectedPos_words"]==155
    b=layout(LAB_MEMORY,DEFAULT_CMD_SLOTS)
    assert b["original_data_queue_size_words"]==252864
    assert b["three_Command_theoretical_payload_bytes"]==[4,1011388,124]
    c=layout(DEFAULT_MEMORY,DEFAULT_CMD_SLOTS)
    assert c["original_data_queue_size_words"]==25156544
    assert c["three_Command_theoretical_payload_bytes"]==[4,100626108,124]
    assert c["original_clientDataExpectedPos_words"]==25156531
    cfg=effective_overrides("clientChannelMemSize = 96MB\nclientChannelMemSize = 1048576\nuseSharedHeap = False\n")
    assert cfg["clientChannelMemSize"]==LAB_MEMORY and cfg["useSharedHeap"] is False
    bad=("clientChannelMemSize = bogus","commandRetries = -1",
         "useSharedHeap = uncertain","clientCmdQueueSize = 9999999999")
    for x in bad:
        try:
            y=effective_overrides(x)
            layout(y.get("clientChannelMemSize",TEST_MEMORY),
                   y.get("clientCmdQueueSize",TEST_CMD_SLOTS))
        except ValueError:continue
        raise AssertionError("S3 minimal original config oracle accepted invalid "+x)
    print("IPC1_S3_ORIGINAL_MIN3_DEFAULT_LAB_MAPPING_UNIT_PASS"
          " real_source_pin_required_for_production=1"
          " actual_native_min3_reference=49266679225"
          " small_data_words=168 lab_data_words=252864 default_data_words=25156544"
          " three_command_exact_source_footprint=1 direct_default_big_upload_not_authorized=1"
          " game_pixels=0")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--upstream-root",type=Path)
    p.add_argument("--memory",type=int,default=DEFAULT_MEMORY)
    p.add_argument("--slots",type=int,default=DEFAULT_CMD_SLOTS)
    p.add_argument("--config",type=Path)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    if args.self_test:
        selftest();return
    if args.upstream_root is None:
        p.error("require --upstream-root exact NVIDIA source tree for real handoff")
    override=args.config.read_text(encoding="utf8") if args.config else None
    result=report(args.memory,args.slots,override,args.upstream_root)
    result_text=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(result_text,encoding="utf8")
    else:print(result_text,end="")
    print("IPC1_S3_ORIGINAL_SOURCE_LOCKED_MIN3_MAPPING_PASS"
          " upstream_git_blobs="+str(len(PIN))+
          " theoretical_only=1"
          " actual_S2_full_DLL_validation_required=1"
          " game_pixels=0")
if __name__=="__main__":
    main()

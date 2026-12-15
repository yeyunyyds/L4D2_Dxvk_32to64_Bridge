#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-lock M #157 actual original C53 Client32 and add dormant new 0xfffd.
Compiles the genuine original Client32 path, but DOES NOT invoke new sender
from Reset/ResetEx or ship it to a player. Host #159 still disallows new Offer.
"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".deps/dxvk-remix/bridge/src"
DEST=BASE/"util/ipc_full"
CLIENT=BASE/"client/d3d9_device.cpp"
OLD=DEST/"m105_original_create_device_client.h"
GATE=DEST/"m105_m_postreset_rearm_gate.h"
SENDER=ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_client_next_fffd_sender.h"
OUT=ROOT/"work/m105-m-client32-true-next-fffd-sender-source.json"
PREV=ROOT/"work/m105-m-actual-client32-next-epoch-witness.json"
SCHEMA="ldb.m105.m.original-client32-next-fffd-sender-compiled-uninvoked.v1"
GUARD="#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK"

def sha(v):return hashlib.sha256(v).hexdigest()
def once(a,b,c):
    if a.count(b)!=1:
        raise ValueError("original game Client32 anchor changed, n=%d: %s"%(a.count(b),b[:75]))
    return a.replace(b,c,1)

def patch_device(source):
    if "M105_M_REAL_POSTRESET_NEXT_FFFD_SENDER_COMPILED_NOT_CALLED" in source:
        raise ValueError("duplicate source sender stage")
    source=once(source,
       '#include "ipc_full/m105_original_create_device_client.h"',
       '#include "ipc_full/m105_original_create_device_client.h"\n'
       '#include "ipc_full/m105_m_original_client_next_fffd_sender.h"')
    # Real original Reset/ResetEx methods are in this game translation
    # unit, not a separate fixture. Force template codegen at translation
    # unit scope but add NO callsite; no epoch may activate by default.
    anchor='HRESULT Direct3DDevice9Ex_LSS<EnableSync>::Reset('
    begin=source.find(anchor)
    if begin==-1 or source.count(anchor)!=1:
        raise ValueError("actual C53 Reset method not found")
    prior=source.rfind("template<bool EnableSync>",0,begin)
    if prior==-1 or source[prior:begin].strip()!="template<bool EnableSync>":
        raise ValueError("actual C53 Reset immediate template declaration drift")
    if(source.count('M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method=')!=2 or
       source.count('requestResetDrainOnOriginalQueue<DeviceBridge>')!=2 or
       source.count('originalClientPostResetRearmGate()')<4):
        raise ValueError("not the real M original game Reset next-epoch stage")
    injection=(
       GUARD+"\n"
       '// Compile/ODR-use the exact original DeviceBridge next-epoch\n'
       '// 0xfffd sender WITHOUT calling it. The game Reset methods do\n'
       '// not send any new Offer until M has a verified Host new COM map.\n'
       'template ldb_m105_create_device::OriginalNextEpochOpen\n'
       'ldb_m105_create_device::requestNextEpochOnOriginalQueue<DeviceBridge>(\n'
       '    uint32_t);\n'
       '#pragma message("M105_M_REAL_POSTRESET_NEXT_FFFD_SENDER_COMPILED_NOT_CALLED")\n'
       '#endif\n')
    return source[:prior]+injection+source[prior:]

def main():
    prev=json.loads(PREV.read_text("utf-8"))
    source=CLIENT.read_bytes().replace(b"\r\n",b"\n")
    old=OLD.read_bytes().replace(b"\r\n",b"\n")
    gate=GATE.read_bytes().replace(b"\r\n",b"\n")
    header=SENDER.read_bytes().replace(b"\r\n",b"\n")
    if(prev.get("schema")!="ldb.m105.m.actual-original-client32-verified-next-epoch-source.v1" or
       not prev.get("actual_original_x86_Client32_source_staged") or
       prev.get("game_run") or prev.get("new_original_0xfffd_offer_sent") or
       prev.get("new_original_Host_S3_attached") or
       prev.get("source_sha256",{}).get("client/d3d9_device.cpp",{}).get("after")!=sha(source) or
       prev.get("source_sha256",{}).get("m105_original_create_device_client.h",{}).get("after")!=sha(old) or
       prev.get("source_sha256",{}).get("m105_m_postreset_rearm_gate.h")!=sha(gate)):
        raise RuntimeError("M #157 real original Client32 source receipt changed")
    if ((DEST/SENDER.name).exists() or
        b"previousVerifiedKeyForReoffer()" not in gate or
        b"validNextEpoch(current_.epoch,verifiedNextEpoch)" not in gate or
        b"requestNextEpochOnOriginalQueue(" not in header or
        b"m105CommitSourceArmAtOriginalWriterFence(" not in header or
        b"onAuthenticatedNewHostAccept(" not in header or
        b"OriginalBridge::waitForCommand(" not in header or
        b"OriginalBridge::pop_front()" not in header):
        raise RuntimeError("new original UID72/80 responder not complete")
    changed=patch_device(source.decode("utf-8")).encode("utf-8")
    # Keep old verified ACK code byte-identical; the new sender is a
    # separate C++ template and cannot rewrite original active game flows.
    (DEST/SENDER.name).write_bytes(header)
    CLIENT.write_bytes(changed)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
        "schema":SCHEMA,
        "actual_original_game_client32_translation_unit":True,
        "real_original_fifo_offer_opcode":"0xfffd",
        "real_original_uid_ordinal_claim":True,
        "new_80B_host_ack_requires_uid_ordinal_challenge":True,
        "new_host_session_nonce_and_device_id_must_be_distinct":True,
        "real_original_writer_commit_before_source_receipts":True,
        "S_FALSE_after_old_reset_must_stop_no_legacy":True,
        "real_original_second_offer_method_compiled":True,
        "real_original_second_offer_method_called_by_game":False,
        "new_host_s3_installed":False,"new_gpu_draw_proven":False,
        "game_executed":False,"player_package":False,"default_off":True,
        "source_sha256":{
          "game_client_cpp":{"before":sha(source),"after":sha(changed)},
          "new_sender_header":sha(header),
          "existing_original_0xfffd_client_header":sha(old),
          "epoch_guard_header":sha(gate)
        }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_REAL_CLIENT32_NEXT_FFFD_ORIGINAL_FIFO_SENDER_COMPILED_NOT_CALLED"
          " uid_original=1 host_response=80B new_offer_sent=0 game=0")
if __name__=="__main__":main()

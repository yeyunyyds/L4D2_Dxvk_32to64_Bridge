#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed audit of the ACTUAL pinned and prepared M105 Client writer.

The pinned LDB Bridge source in prepare_bridge.py uses dxvk-remix commit
9aa74f8dfad2188efbd0f717c64d9f8fa909787e. Its C53-prepared
util_bridgecommand.cpp/.h do NOT define StateMessage or StatePacket.
Do NOT import a newer upstream StateMessage path into this older code.
This tool reads only already-prepared generated source; no game source
or source snippets are saved in the summary.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

PINNED_BRIDGE_COMMIT="9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
WRITER_GATE="m105OriginalResetWriterBarrier().admitTypedPublicationUnderWriterLock()"
ORDINARY_GATE="m105AdmitOriginalCommandUnderWriterLock(command)"

class AuditFailed(ValueError):
    pass

def require(ok: bool,reason: str):
    if not ok:
        raise AuditFailed("S2 M105 original publication audit fail-closed: "+reason)

def body(source: str,start: str,end: str,label: str) -> str:
    require(source.count(start)==1,label+" start must occur once")
    begin=source.index(start)
    endpos=source.find(end,begin+len(start))
    require(endpos>begin,label+" end marker missing")
    return source[begin:endpos]

def inspect(cpp: str,header: str,source_ino: str) -> dict:
    # The actual old pinned Bridge revision is not latest upstream. A
    # StateMessage ctor does not exist and neither does an open statepacket.
    for name,source in (("Bridge CPP",cpp),("Bridge header",header)):
        require("DECL_STATE_MESSAGE_FUNC" not in source and
                "StateMessage::StateMessage" not in source and
                "class StateMessage" not in source and
                "struct StateMessage" not in source,
                name+" introduced new StateMessage writer: re-audit source")
        require("closeStatePacketLocked" not in source and
                "openStatePacketLocked" not in source,
                name+" introduced a state packet: re-audit source")
    require("closeStatePacketLocked" not in source_ino,
            "old M source fence must not call non-existent StatePacket closer")
    ctor=body(cpp,"DECL_COMMAND_FUNC(, Command,",
              "DECL_COMMAND_FUNC(Result, finish)",
              "actual original C53 Command")
    lock=ctor.find("s_pWriterChannel->m_mutex.lock();")
    check=ctor.find(ORDINARY_GATE)
    reserve=ctor.find("pbCmdInProgress->exchange")
    require(lock>=0 and check>lock and reserve>check,
            "original Command gate is not under actual mutex before UID/batch")
    require(ctor.count(ORDINARY_GATE)==1,
            "original Command gate must occur exactly once")
    for disallowed in ("data->begin_batch(","data->push(","s_cmdUID++","++s_cmdUID"):
        pos=ctor.find(disallowed)
        require(pos<0 or pos>check,
                "original Command publishes before sealing gate: "+disallowed)
    require("abort();" in ctor[check:reserve],
            "C53 denied original Command must abort before original publish")
    # There are two independent original PSCS writer paths, neither uses
    # the ordinary Command constructor.
    typed=body(header,"static Result m105SubmitOriginalTyped(",
               "  static Result m105SubmitOriginalDirect(",
               "actual original typed S2 path")
    direct=body(header,"  static Result m105SubmitOriginalDirect(",
                "  static ", "actual original direct PSCS path") if (
                header.count("  static Result m105SubmitOriginalDirect(")==1 and
                header.find("  static ",header.index("  static Result m105SubmitOriginalDirect(")+20)>=0
                ) else header[header.index("  static Result m105SubmitOriginalDirect("):]
    for label,part in (("typed",typed),("direct",direct)):
        # The actual C53 Typed code is wrapped across lines before the
        # .admitTypedPublicationUnderWriterLock() member call.
        gateMatch=re.search(
            r"m105OriginalResetWriterBarrier\(\)\s*\.\s*"
            r"admitTypedPublicationUnderWriterLock\(\)",part)
        guard=gateMatch.start() if gateMatch else -1
        writerLock=part.find("std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex)")
        require(writerLock>=0 and guard>writerLock,
                label+" original PSCS must check same Writer mutex")
        reserveMarkers=("pbCmdInProgress->compare_exchange_strong",
                        "pbCmdInProgress->exchange",
                        "m105ReserveOriginal(",
                        "s_cmdUID+=")
        reservePositions=[part.find(m) for m in reserveMarkers if part.find(m)>=0]
        require(bool(reservePositions) and min(reservePositions)>guard,
                label+" original PSCS reservation occurs before same Reset gate")
    require("m105SealOriginalWriterForReset(" in source_ino and
            "s_pWriterChannel->m_mutex" in source_ino and
            "q->pending() && !q->flush()" in source_ino and
            "priorOrdinal=uint64_t(s_cmdCounter)" in source_ino,
            "original client reset-stop fence not checking real old cursor and pending FIFO")
    require("m105ApplyOriginalLifecycleReply(" in source_ino and
            "m105FenceOriginalRetire(" in source_ino and
            source_ino.count("m105OriginalResetWriterBarrier().isBlocked()")>=3,
            "source resource reply/retire must stop after Reset seal")
    return {
        "schema":"ldb.m105.s2.pinned-original-publisher-audit.v1",
        "pinned_bridge_commit":PINNED_BRIDGE_COMMIT,
        "real_old_state_message_exists":False,
        "real_old_open_statepacket_exists":False,
        "actual_command_gate_before_uid":True,
        "actual_typed_pscs_gate_before_credit":True,
        "actual_direct_pscs_gate_before_credit":True,
        "same_original_writer_mutex":True,
        "reset_fence_uses_original_uid_and_ordinal":True,
        "receipts_fenced_after_reset_stop":True,
        "actual_game_reset_wired":False,
        "host_source_stop_and_pool_drain_proven":False,
        "game_rendering_or_pixels_proven":False,
        "new_ipc_queues":0,
    }

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--cpp",type=Path,required=True)
    p.add_argument("--header",type=Path,required=True)
    p.add_argument("--source-ino",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    try:
        for src in (args.cpp,args.header,args.source_ino):
            require(src.exists() and src.is_file(),
                    "missing generated pinned original source")
        report=inspect(args.cpp.read_text("utf-8"),
                       args.header.read_text("utf-8"),
                       args.source_ino.read_text("utf-8"))
        report["prepared_source_sha256"]={
           name:hashlib.sha256(path.read_bytes()).hexdigest()
           for name,path in (("cpp",args.cpp),("header",args.header),
                             ("source_fence",args.source_ino))
        }
        require(args.output.resolve() not in {
            args.cpp.resolve(),args.header.resolve(),args.source_ino.resolve()},
            "refuse to overwrite original source")
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",
                               encoding="utf-8")
        print("M105_S2_ACTUAL_PINNED_OLD_WRITER_PUBLISHER_AUDIT_PASS"
              " command=1 typed=1 direct=1 state_message=0 state_packet=0"
              " reset_game_wired=0")
        return 0
    except (OSError,AuditFailed,ValueError) as e:
        print(type(e).__name__+": "+str(e),file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())

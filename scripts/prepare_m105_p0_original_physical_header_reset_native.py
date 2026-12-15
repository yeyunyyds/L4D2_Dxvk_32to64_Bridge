#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 P0: native original C53 header-authoritative pHandle for the
FULL source-extracted production 0xfffc case. Real Host64 original Queue
Header comes from the same m_current reader head that owns original UID;
never substitute untrusted Offer or test hard-coded rpcheader value.

This is test-only disposable C53 source staging. Not actual whole game
Host main.cpp runtime or an authorization to enable gameplay Reset.
"""
import hashlib
import json
from pathlib import Path
import prepare_m105_p0_full_game_host_reset_case_native as prior

ROOT=prior.ROOT
OUT=prior.OUT
OUTPUT=prior.OUTPUT
QUEUE=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full/message_queue.h"
NATIVE_QUEUE=OUT/"ipc_full/message_queue.h"
TRANSPORT=ROOT/"work/m105-original-pscs-transport-overlay.json"
OUT_RECEIPT=OUT/"m105-p0-physical-original-header-handle.json"
SCHEMA="ldb.m105.p0.actual-c53-original-head-phandle-to-full-host-switch-native.v1"
MARK="M105_P0_REAL_ORIGINAL_HEADER_PHANDLE_HOST64_PASS"
ORIGINAL_P_HANDLE="    const M105OriginalRpcHeader rpcHeader{42u};"
ORIGINAL_OPCODE = """  uint16_t m105CurrentOriginalOpcode() const {
    return m_current?static_cast<uint16_t>(m_header.command):0xffffu;
  }"""

def sha(raw):return hashlib.sha256(raw).hexdigest()

def replace_one(code,old,new):
    if code.count(old)!=1:
        raise RuntimeError("original C53 current FIFO Header/Reset source anchor drift "+old[:120])
    return code.replace(old,new,1)

def queue_patch(src):
    # Query the already ACQUIRED host original FIFO record. Read-only;
    # m_current and m_header are the real C53 MessageQueue members,
    # including source pHandle from original parsed physical Header.
    # This does NOT peek another command or advance Queue/Pool credit.
    addition=ORIGINAL_OPCODE+"""
  uint32_t m105CurrentOriginalResetPHandle() const {
    return (!m_writerSide && m_current &&
      static_cast<uint16_t>(m_header.command)==0xfffcu)?
        m_header.pHandle:0u;
  }"""
    if "m105CurrentOriginalResetPHandle" in src:
        raise RuntimeError("native original Header pHandle already extracted")
    output=replace_one(src,ORIGINAL_OPCODE,addition)
    if output.count("m_header.pHandle")!=src.count("m_header.pHandle")+1:
        raise RuntimeError("must read ONLY actual parsed original Queue Header pHandle")
    return output

def fixture_patch(src):
    replacement=r'''    // Unlike older #135 native adapter, this pHandle comes from
    // the REAL original Host Reader's already acquired 0xfffc C53 Header.
    // Wire payload, independent counters and fixed 42u test claims cannot
    // manufacture source authority. The fixture's original 0xfffd
    // CreateDevice used a genuine 42u Source handle in this FIFO.
    const auto& originalReader=M105Device::getReaderChannel();
    m105Check(originalReader.commands!=nullptr,
       "source C53 Host current original reader missing");
    const uint32_t actualOriginalSourceHandle=
        originalReader.commands->m105CurrentOriginalResetPHandle();
    m105Check(actualOriginalSourceHandle==42u &&
       actualOriginalSourceHandle!=0u &&
       M105Device::m105OriginalHeadOpcode()==
         ldb_m105_reset::OriginalDrainOpcode,
       "original Reset source pHandle MUST come from same genuine C53 0xfffc FIFO header");
    const M105OriginalRpcHeader rpcHeader{actualOriginalSourceHandle};
    std::puts("M105_P0_REAL_ORIGINAL_HEADER_PHANDLE_HOST64_PASS"
      " same_real_c53_head=1 source_pHandle_from_header=1"
      " original_uid=1 reset_opcode=0xfffc body_unchanged=1 game=0");
'''
    result=replace_one(src,ORIGINAL_P_HANDLE,replacement.rstrip("\n"))
    if (result.count(MARK)!=1 or ORIGINAL_P_HANDLE in result or
        result.count("m105CurrentOriginalResetPHandle()")!=1 or
        result.count("m105Owner.receiveOriginalResetDrain(")!=1 or
        result.count("ServerMessage reply(Commands::Bridge_Response,currentUID)")!=1 or
        result.count("originalGameOwner<M105Device>()")!=1 or
        result.count("M105_P0_REAL_ORIGINAL_HOST64_FULL_RESET_CASE_PHYSICAL_PASS")!=1):
        raise RuntimeError("authentic header attestation broke original full Host Reset case or UID ACK")
    if src.count(prior.CASE_START)!=result.count(prior.CASE_START) or \
       src.count(prior.CASE_END)!=result.count(prior.CASE_END):
        raise RuntimeError("original full Host source branch changed")
    return result

def main():
    # Prior builds the actual source-locked HostOwner full 0xfffc case
    # from true original server/main.cpp and separate C53 Queue.
    prior.main()
    receipt=json.loads(TRANSPORT.read_text(encoding="utf-8"))
    src=QUEUE.read_bytes()
    key=QUEUE.relative_to(ROOT).as_posix()
    if (receipt.get("schema")!="ldb.ipc3.m105.original-pscs-opt-in-transport.v1" or
        not receipt.get("uses_original_upload_pool") or
        not receipt.get("uses_original_stream_writer_fifo") or
        receipt.get("runtime_hook_compiled_by_default") or
        receipt.get("gameplay_callsites_connected") or
        key not in receipt.get("source_sha",{})):
        raise RuntimeError("untrusted original C53 physical Queue source or non-default-off build")
    # Prior physical FIFO fixture compiles a SECOND, explicit source-pinned
    # extracted copy under work/ipc-full-native/ipc_full/. No verification
    # is valid unless THAT compiled copy gets the same read-only accessor.
    # Do not claim source-header provenance from .deps alone.
    if not NATIVE_QUEUE.is_file():
        raise RuntimeError("real native C53 compiled message_queue.h source missing")
    nativeRaw=NATIVE_QUEUE.read_bytes()
    if nativeRaw!=src:
        raise RuntimeError("compiled original FIFO MessageQueue differs from prepared source; fail closed")
    # Later original overlay stages may add *unrelated* reader utilities, but
    # no duplicate m105CurrentOriginalOpcode is allowed. Bind the exact
    # recognizable queue method and the actual original physical source.
    if src.decode("utf-8").count(ORIGINAL_OPCODE)!=1:
        raise RuntimeError("genuine original PSCS current-head opcode method drift")
    prepared=OUTPUT.read_text(encoding="utf-8")
    adjusted_q=queue_patch(src.decode("utf-8"))
    adjusted_host=fixture_patch(prepared)
    QUEUE.write_text(adjusted_q,encoding="utf-8",newline="\n")
    NATIVE_QUEUE.write_text(adjusted_q,encoding="utf-8",newline="\n")
    OUTPUT.write_text(adjusted_host,encoding="utf-8",newline="\n")
    if QUEUE.read_bytes()!=NATIVE_QUEUE.read_bytes():
        raise RuntimeError("actual native compile source/header pHandle mismatch")
    manifest=OUT/"m105-original-production-fixture.json"
    obj=json.loads(manifest.read_text(encoding="utf-8"))
    if obj.get("schema")!=prior.SCHEMA:
        raise RuntimeError("entire ORIGINAL game Host Reset case native fixture source identity lost")
    obj.update({
      "native_fixture_sha256":sha(OUTPUT.read_bytes()),
      "original_header_source_pHandle_extracted_from_real_fifo":True,
      "original_current_queue_read_no_second_peek":True,
      "source_handle_from_physical_header_not_fixture_constant":True,
      "same_production_original_0xfffc_case_unmodified":True,
      "actual_production_server_main_program_executed":False,
      "real_game_reset":False,
      "gameplay_reset_enabled":False,
      "moving_display_pixels_proven":False,
      "player_binary_built":False
    })
    manifest.write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    OUT_RECEIPT.write_text(json.dumps({
      "schema":SCHEMA,
      "original_transport_receipt_sha256":sha(TRANSPORT.read_bytes()),
      "prepared_original_c53_message_queue_sha256_before":sha(src),
      "prepared_original_c53_message_queue_sha256_after":sha(QUEUE.read_bytes()),
      "native_compiled_c53_message_queue_sha256_before":sha(nativeRaw),
      "native_compiled_c53_message_queue_sha256_after":sha(NATIVE_QUEUE.read_bytes()),
      "complete_original_reset_switch_source_sha256":obj[
        "verbatim_full_original_game_host_reset_case_sha256"],
      "native_source_with_header_attestation_sha256":sha(OUTPUT.read_bytes()),
      "original_host_header_pHandle_read_same_acquired_0xfffc_head":True,
      "no_second_queue_or_reader_lease":True,
      "original_game_host_executable_executed":False,
      "game_pixels_changed":False,
      "gameplay_enabled":False
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_P0_REAL_C53_FIFO_HEADER_TO_FULL_ORIGINAL_HOST_RESET_CASE_STAGED"
          " original_header_phandle=1 no_second_queue=1"
          " exact_full_case=1 whole_game_host_program=0 game_pixels=0")

if __name__=="__main__":main()

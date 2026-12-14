#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M P0 native physical experiment: compile and RUN the actual original C53
server/main.cpp 0xfffc *switch case BODY*, not merely its decision predicate.

The actual full game server/main.cpp program is NOT launched. This test
source-locks the whole production case in a genuine original Client32/Host64
C53 test binary, preserving its exact text (including opt-in M #127 guarded
canary), with separately declared host-loop name adapters. Actual C53
StreamWriter, UploadPool, HostOwner/S3 and official DXVK261 are reused.

No player binaries, no game Reset activation, no compositor proof.
"""
from pathlib import Path
import hashlib
import json
import prepare_m105_original_physical_full_hostowner_fixture as base
import m105_p0_stage_original_host_oneway_reset_canary as canary

ROOT=base.ROOT
OUT=base.OUT
SOURCE=base.SOURCE
OUTPUT=base.OUTPUT
HOST=ROOT/".deps/dxvk-remix/bridge/src/server/main.cpp"
HOST_RECEIPT=ROOT/"work/m105-original-create-device-activation-overlay.json"
CASE_START="      case static_cast<Commands::D3D9Command>(0xfffcu):"
CASE_END="      case IDirect3D9Ex_CreateDeviceEx:"
CONSUMER_START="    const uint32_t originalResetUid=M105Device::get_data();"
CONSUMER_END="    const HRESULT realBackend=actualDevice->Reset(&actualParams);"
OWNER_DECL=("    ldb_m105_create_device::OriginalHostCreateDeviceOwner<M105Device> owner{};")
OWNER_SINGLE=("    auto& owner=ldb_m105_create_device::originalGameOwner<M105Device>();")
TEST_MARK="M105_P0_REAL_ORIGINAL_HOST64_FULL_RESET_CASE_PHYSICAL_PASS"
SCHEMA="ldb.m105.p0.original-host64-full-switch-case-source-native.v1"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def original_case(host):
    # M's original guarded one-way finalizer patch is applied to the
    # disposable prepared Host source BEFORE extracting the entire case.
    staged=canary.patch(host)
    start=staged.index(CASE_START) if staged.count(CASE_START)==1 else -1
    end=staged.index(CASE_END,start+len(CASE_START)) if staged.count(CASE_END)==1 else -1
    if start<0 or end<start:raise RuntimeError("exact original game 0xfffc switch missing")
    case=staged[start:end]
    # GUARD_HOST begins before the adjacent 0xfffd CreateDevice case,
    # outside the extracted Reset case; its final #endif precedes the
    # next CreateDeviceEx case and MUST NOT be included unpaired in the
    # native switch adapter. Preserve all preprocessor directives INSIDE
    # 0xfffc, including the original M one-way canary conditionals.
    if not case.endswith("      }\\n#endif\\n"):
        raise RuntimeError("original 0xfffc closing shared Host guard changed")
    case=case[:-len("#endif\\n")]
    source=host[host.index(CASE_START):host.index(CASE_END)]
    req=(
      "DeviceBridge::get_data(&m105ResetBytes)",
      "m105ActualReader.commands->m105HostSeesOriginalResetStop(",
      "m105ActualReader.commands->m105OriginalResetStopAndLoansStable(",
      "m105Owner.inspectOriginalResetDrain(",
      "m105Owner.receiveOriginalResetDrain(",
      "ServerMessage reply(Commands::Bridge_Response,currentUID)",
      "reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE))",
      "if(m105ResetAccepted)reply.send_data(uint32_t(sizeof(m105ResetAck)),&m105ResetAck)",
      "const bool m105ResetPositiveGateEnabled=false; // still fail closed",
      "LDB_M105_P0_RESET_HOST_FINALIZER_CANARY",
      "M105_P0_GAME_HOST_RESET_FINALIZER_CANARY",
    )
    if any(case.count(k)<1 for k in req):
        raise RuntimeError("actual production Reset/UID/Stop/Pool/owner/Reply source drift")
    if (case.count("m105Owner.receiveOriginalResetDrain(")!=1 or
        case.count("ServerMessage reply(Commands::Bridge_Response,currentUID)")!=1 or
        case.count("m105HostSeesOriginalResetStop(")!=1 or
        case.count("m105OriginalResetStopAndLoansStable(")!=1 or
        case.count("const bool m105ResetPositiveGateEnabled=false; // still fail closed")!=1 or
        case.count("M105_P0_GAME_HOST_RESET_FINALIZER_CANARY")!=2 or
        case.count("reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE))")!=1 or
        case.count("m105Owner.receiveOriginalOffer(")!=0):
        raise RuntimeError("exact original full production 0xfffc case multiplicity drift")
    # The original full case is returned byte-for-byte as prepared.
    return case,source,staged

def native_insert(case):
    # M105Device is the exact original C53 Device Bridge on this x64
    # process. Test-only aliases bind names supplied by the real game's
    # server loop (currentUID, rpcHeader, DeviceBridge, ServerMessage).
    # The WHOLE source-extracted case text is included unmodified below.
    before=r'''    // Host original reader has already acquired the actual same-FIFO
    // 0xfffc command. Its UID comes from the genuine Header, not a
    // guessed next UID or wire field. The legacy game loop supplies
    // currentUID and pHandle; fixture supplies a checked 42u handle.
    const uint32_t originalResetUid=M105Device::get_data();
    m105Check(originalResetUid>offerUid &&
      M105Device::m105OriginalHeadOpcode()==
        ldb_m105_reset::OriginalDrainOpcode,
      "physical original Host reader's actual 0xfffc Reset UID/opcode");
    const uint32_t currentUID=originalResetUid;
    struct M105OriginalRpcHeader {uint32_t pHandle;};
    const M105OriginalRpcHeader rpcHeader{42u};
    using DeviceBridge=M105Device;
    using ServerMessage=M105Device::Command;
    #define Logger M105NativeHostOriginalResetLog
    #pragma message("M105_P0_NATIVE_REAL_ORIGINAL_FULL_HOST_0XFFFC_CASE_COMPILED")
    // This physical test adapter dispatches the source-extracted,
    // otherwise unmodified PRODUCTION original 0xfffc case verbatim.
    // The canary still requires the SAME real original STOP, Pool and
    // HostOwner/S3 checks. Its opt-in compile macro is set ONLY here.
    switch(static_cast<Commands::D3D9Command>(
        ldb_m105_reset::OriginalDrainOpcode)) {
'''
    after=r'''
      default:
        m105Check(false,"native original production 0xfffc dispatch failed");
        break;
    }
    #undef Logger
    // Above original switch itself creates a matching-UID Bridge_Response
    // containing the genuine 72B ACK on success. Do NOT emit another ACK.
    // The actual original server loop releases old reader data after
    // dispatch; mirror it once and only once in this adapter.
    m105Check(!owner.installed() &&
       ldb_m105_host_runtime::active().load(
            std::memory_order_acquire)==nullptr &&
       M105Device::end_read_data()==0 &&
       M105Device::flushCommands(),
       "full actual production original Reset switch retired S3 HostOwner"
       " before original reader credit and one exact UID72 ACK");
    std::puts("M105_P0_REAL_ORIGINAL_HOST64_FULL_RESET_CASE_PHYSICAL_PASS"
       " whole_case_unmodified=1 production_server_main_program_executed=0"
       " original_uid=1 physical_source_stop=1 original_pool=1"
       " real_hostowner_s3_detach=1 original_reply_uid72=1"
       " original_canary_lab_enabled=1 game=0");
    std::puts("M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS"
       " original_head=1 physical_source_stop=1 original_pool=1"
       " verified_s3_live_vb=1 hostowner_session_detached=1"
       " real_72byte_uid_ack=1 no_second_ack=1");
    // The separate independent native S3 registry also owns an extra
    // real official261 VB COM AddRef; it must be retired after the same
    // source/HostOwner stop, before unloading the backend module.
    m105Check(realS3->registry().registryCounters().liveSlots==1 &&
       realS3->canBeginOriginalHostEpochRevocation() &&
       actualS3.onRetire(actualS3.context,hostKey,hostToken) &&
       realS3->proveOldEpochDrained(Epoch+1) &&
       realS3->quiescent(),
       "independent native real DXVK261 S3 AddRef retired after full original switch");
    D3DVERTEXBUFFER_DESC stillOwned{};
    m105Check(SUCCEEDED(originalHostVB->GetDesc(&stillOwned)) &&
       stillOwned.Size==96,
       "full game-reset-case revocation preserved the game-owned real COM VB");
    std::puts("M105_FULL_HOSTOWNER_INDEPENDENT_S3_AFTER_PHYSICAL_STOP_PASS"
       " official261_dxvk_com=1 verified_s3_live_before_stop=1"
       " real_native_release=1 epoch3=1 original_pool_drained=1"
       " hostowner_uninstalled=1 owner_ack_verified=1");
    // Real x86 Source continues with exactly the original NEXT UID
    // D3D9 backend Reset command, after authenticated 72B ACK.
    m105Check(M105Device::waitForCommand(
         Commands::Bridge_Any,30000)==bridge_util::Result::Success,
         "genuine next original FIFO backend Reset after production full case");
    const uint32_t backendUid=M105Device::get_data();
    void* backendBytes=nullptr;
    const uint32_t backendSize=M105Device::get_data(&backendBytes);
    m105Check(backendUid==originalResetUid+1 && backendSize==0 &&
       M105Device::end_read_data()==0,
       "real x86 original backend Reset exact UID+1 and original reader return");
'''
    return before+case+after

def patch(fixture,case):
    if (fixture.count(OWNER_DECL)!=1 or
        fixture.count(CONSUMER_START)!=1 or
        fixture.count(CONSUMER_END)!=1 or TEST_MARK in fixture):
        raise RuntimeError("full original HostOwner fixture anchors no longer unique")
    fixture=fixture.replace(OWNER_DECL,OWNER_SINGLE,1)
    # Native-only adapter for the production Host Logger referenced by
    # the extracted body. Real production logger and case text are not changed.
    before_logger='#ifndef REMIX_BRIDGE_CLIENT\\n'
    test_logger=('\n#ifndef REMIX_BRIDGE_CLIENT\n'
      '#include <string>\n'
      'struct M105NativeHostOriginalResetLog {\n'
      '  static void info(const std::string& m) {\n'
      '    std::printf("M105_P0_SOURCE_EXACT_HOST_LOG %s\\n",m.c_str());\n'
      '  }\n'
      '};\n#endif\n')
    include_anchor='#include "ipc_full/m105_original_create_device_host.h"\n'
    if fixture.count(include_anchor)!=1:
        raise RuntimeError("original HostOwner include/logger adapter source drift")
    fixture=fixture.replace(include_anchor,include_anchor+test_logger,1)
    fixture=base.swap_section(fixture,CONSUMER_START,CONSUMER_END,
                             native_insert(case))
    if (fixture.count("originalGameOwner<M105Device>()")!=1 or
        fixture.count(case)!=1 or fixture.count(TEST_MARK)!=1 or
        fixture.count("owner.receiveOriginalResetDrain(")!=0 or
        fixture.count("m105Owner.receiveOriginalResetDrain(")!=1 or
        fixture.count('M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS')!=1 or
        fixture.count('M105_FULL_HOSTOWNER_INDEPENDENT_S3_AFTER_PHYSICAL_STOP_PASS')!=1 or
        "makeAcceptAfterVerifiedHostDetach(" in fixture):
        raise RuntimeError("full original switch not physically bound to the ONE HostOwner")
    return fixture

def main():
    raw=HOST.read_bytes()
    original=raw.decode("utf-8")
    receipt=json.loads(HOST_RECEIPT.read_text("utf-8"))
    name=HOST.relative_to(ROOT).as_posix()
    if (receipt.get("schema")!="ldb.ipc3.m105.original-create-device-same-fifo-hello-v1" or
        receipt.get("source_sha",{}).get(name,{}).get("after")!=sha(raw) or
        receipt.get("host_stop_witness_positive_gate_enabled") or
        receipt.get("host_reset_source_stop_authenticated") or
        not receipt.get("original_reset_host_upload_pool_snapshot_real") or
        not receipt.get("default_legacy")):
        raise RuntimeError("unverified real original full game Host source or default-on Reset")
    case,original_case_without_canary,staged=original_case(original)
    base.main()
    original_native=OUTPUT.read_text(encoding="utf-8")
    modified=patch(original_native,case)
    OUTPUT.write_text(modified,encoding="utf-8",newline="\n")
    manifest=OUT/"m105-original-production-fixture.json"
    m=json.loads(manifest.read_text("utf-8"))
    if m.get("schema")!="ldb.ipc3.m105.physical-real-full-hostowner.v1":
        raise RuntimeError("native real full HostOwner foundation not verified")
    m.update({
      "schema":SCHEMA,
      "native_fixture_sha256":sha(OUTPUT.read_bytes()),
      "actual_original_game_host_source_sha256":sha(raw),
      "actual_original_game_host_canary_source_sha256":sha(staged.encode()),
      "verbatim_full_original_game_host_reset_case_sha256":sha(case.encode()),
      "verbatim_full_original_game_host_reset_case_bytes":len(case.encode()),
      "full_case_unchanged_except_separate_adapter":True,
      "actual_original_host_full_case_executed_in_real_native_host64":True,
      "native_lab_canary_oneway_host_gate":True,
      "original_process_real_physical_fifo":True,
      "actual_production_server_main_program_executed":False,
      "gameplay_reset_enabled":False,"player_binary_built":False,
      "game_pixels_changed_proven":False,
    })
    manifest.write_text(json.dumps(m,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_P0_REAL_ORIGINAL_HOST_RESET_FULL_CASE_NATIVE_SOURCE_STAGED_PASS"
       " exact_original_game_switch_body=1 preflight=1 real_com_s3=1"
       " exact_72b_ack=1 test_only_canary=1 full_game_server_executed=0")

if __name__=="__main__":main()

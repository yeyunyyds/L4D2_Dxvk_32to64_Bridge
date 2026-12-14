#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""TEST-ONLY: genuine C53 x86->x64 original FIFO through test-supplied S3 ACK.

Reuses exact original game-prepared Native+C53 Bridge, source UID and physical
Producer STOP/Host loan scan. The test Host explicitly ASSUMES S3 was retired;
no real S3, DXVK261 or D3D9 Reset is being executed by this fixture.
Never patch game Host, publish a player ZIP, or enable gameplay Reset from it.
"""
import hashlib
import json
from pathlib import Path
import prepare_m105_original_reply_reset_fenced_process_fixture as base

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/ipc-full-native"
SOURCE=ROOT/"tests/ipc-3.0/m105_original_reply_reset_fenced_x86_x64_queue.h"
OUTPUT=OUT/SOURCE.name
EXPECTED_BLOB="f8f4ebccff54a6a0e240d72bc3d481ed9c7b842f"

def replace_section(content,start,end,replacement):
    if content.count(start)!=1 or content.count(end)!=1:
        raise ValueError("M105 actual C53 original STOP fixture anchor drift")
    a=content.index(start)
    z=content.index(end,a+len(start))
    if z<=a:raise ValueError("M105 positive C53 fixture order drift")
    return content[:a]+replacement+content[z:]

CLIENT_START="    const HRESULT resetStatus=HRESULT(M105Device::get_data());\n"
CLIENT_END="    // An ordinary C53 PSCS native Draw/State command bypasses Command\n"
CLIENT_REPLACEMENT=r'''    const HRESULT resetStatus=HRESULT(M105Device::get_data());
    void* resetAckBytes=nullptr;
    const uint32_t resetAckSize=M105Device::get_data(&resetAckBytes);
    ldb_m105_reset::OriginalDrainAccept resetAck{};
    if(resetAckBytes && resetAckSize==sizeof(resetAck))
      std::memcpy(&resetAck,resetAckBytes,sizeof(resetAck));
    M105Device::pop_front();
    uint32_t nextEpoch=0;
    m105Check(resetStatus==S_OK && resetAckSize==72 &&
       ldb_m105_reset::verifyAccept(originalDrainOffer,resetAck,resetUid,
           true,oldHostKey,&nextEpoch) && nextEpoch==Epoch+1 &&
       !ldb_m105_reset::verifyAccept(originalDrainOffer,resetAck,resetUid+1,
           true,oldHostKey,&nextEpoch) &&
       M105Device::m105FinishOriginalResetAfterAck(
           42u,resetUid,true,[&](){
             return receipts.acknowledgeHostEpochRevocation(trust,true,true);
           }) &&
       receipts.resetFrozen() && !receipts.quiescent() &&
       receipts.resetSnapshot().active==3 &&
       M105Device::m105OriginalResetWriterSealedForDevice(42u),
       "test-supplied S3 ACK validates exact original UID and keeps live "
       "source in HostRevoked + BackendResetOnly (NOT real S3 approval)");
'''
CLIENT_NATIVE_NEG_START="    // An ordinary C53 PSCS native Draw/State command bypasses Command\\n"
CLIENT_NATIVE_NEG_END='    std::printf("M105_ORIGINAL_RESET_POSTSEAL_NATIVE_DENIED_CLIENT32_PASS"'
CLIENT_NATIVE_NONMUTATING=r'''    // The old negative fixture deliberately calls illegal Native here,
    // which faults the actual original Bridge and MUST stop a later Reset.
    // This positive case checks the same original barrier WITHOUT attempting
    // an illegal publication or poisoning its physical queue.
    const uint32_t nativeUidBefore=uint32_t(M105Device::Command::get_uid());
    m105Check(M105Device::m105OriginalResetWriterSealedForDevice(42u) &&
       nativeUidBefore==resetUid+1,
       "original Source remains sealed after test S3 ACK until backend Reset");
'''
CLIENT_TAIL_START=CLIENT_NATIVE_NEG_END
CLIENT_TAIL_END='    std::printf("M105_ORIGINAL_CREATEDEVICE_INBAND_CLIENT32_DECLINE_PASS"'
CLIENT_TAIL_REPLACEMENT=r'''    std::printf("M105_ORIGINAL_RESET_POSTACK_SOURCE_SEALED_CLIENT32_PASS"
       " backend_reset_only=1 uid_unchanged=1 live_source_host_revoked=3\n");
    uint32_t backendUid=UINT32_MAX;
    {
      M105Device::Command backend(
          Commands::IDirect3DDevice9Ex_Reset,42u);
      backendUid=uint32_t(backend.get_uid());
      m105Check(backend.status()==bridge_util::Result::Success &&
         backendUid==resetUid+1,
         "after test-only S3 ACK allow exactly one original backend Reset UID");
      backend.send_data(uint32_t(0),nullptr);
    }
    m105Check(M105Device::flushCommands(),
       "actual C53 writer publishes one backend Reset command");
    m105Check(M105Device::waitForCommand(
          Commands::Bridge_Response,30000,nullptr,true,backendUid)
          ==bridge_util::Result::Success,
       "real C53 backend Reset exact UID reply returned");
    const HRESULT backendStatus=HRESULT(M105Device::get_data());
    M105Device::pop_front();
    m105Check(backendStatus==S_OK &&
       M105Device::m105CompleteOriginalBackendResetAfterReply(
          42u,backendUid,true,[&](){
            return receipts.finishAfterBackendReset(trust,true,true);
          }) &&
       !receipts.resetFrozen() && !receipts.quiescent() &&
       !M105Device::m105OriginalResetWriterSealedForDevice(42u),
       "test-supplied backend S_OK permits exact source quarantine cleanup"
       " physical Producer STOP clear and original Writer reopen");
    uint32_t resumedNativeUid=UINT32_MAX;
    m105Check(M105Device::submitNativeScalar(
        Commands::IDirect3DDevice9Ex_SetRenderState,42u,
        std::array<uint32_t,2>{{27,28}},resumedNativeUid)
          ==bridge_util::Result::Success &&
        resumedNativeUid==backendUid+1 &&
        M105Device::flushCommands(),
        "original Native source only resumes AFTER backend UID/S_OK");
    std::printf("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_CLIENT32_PASS"
      " real_original_fifo=1 physical_stop=1 live_source_tokens=3"
      " exact_uid_ack=1 backend_reset_original_uid=1"
      " source_frozen_then_hostrevoked_then_clear=1 writer_reopened=1"
      " s3_revoke_test_supplied=1 game_reset=0\n");
'''
HOST_START='    m105Check(M105Device::end_read_data()==0,\n       "Host finished only the original Reset control, not a surrogate queue");\n'
HOST_END='    std::printf("M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS"'
HOST_REPLACEMENT=r'''    ldb_m105_reset::OriginalDrainAccept testAck{};
    m105Check(ldb_m105_reset::makeAcceptAfterVerifiedHostDetach(
          originalResetOffer,originalResetUid,42u,hostKey,
          originalResetStopProved,true,testAck),
       "TEST-ONLY S3 detach=true; genuine Host physical STOP and Pool "
       "independently checked, S3 COM is NOT installed in this fixture");
    m105Check(M105Device::end_read_data()==0,
       "original Host releases same FIFO 0xfffc read before returning ACK");
    {
      M105Device::Command reply(Commands::Bridge_Response,originalResetUid);
      reply.send_data(uint32_t(S_OK));
      reply.send_data(uint32_t(sizeof(testAck)),&testAck);
    }
    m105Check(M105Device::flushCommands(),
       "real Host64 original UID-correlated HRESULT+72B test ACK");
    m105Check(M105Device::waitForCommand(
          Commands::Bridge_Any,30000)==bridge_util::Result::Success,
       "real original Host64 FIFO receives subsequent backend Reset");
    const uint32_t backendUid=M105Device::get_data();
    void* backendBytes=nullptr;
    const uint32_t backendSize=M105Device::get_data(&backendBytes);
    m105Check(backendUid==originalResetUid+1 && backendSize==0,
       "actual original backend Reset is immediate next UID and one command");
    m105Check(M105Device::end_read_data()==0,
       "real original Host64 ends owned Reset read before same-UID response");
    {
      M105Device::Command reply(Commands::Bridge_Response,backendUid);
      reply.send_data(uint32_t(S_OK)); // TEST-SUPPLIED backend result, not D3D9
    }
    m105Check(M105Device::flushCommands(),
       "real original backend Reset UID S_OK fixture response");
    m105Check(M105Device::waitForCommand(
          Commands::Bridge_Any,30000)==bridge_util::Result::Success,
       "real original Host64 FIFO receives resumed Native only after Reset");
    const int resumed=M105Device::drainNativeScalar(
       [&](const pscs_core::Header& h,const uint8_t* data){
         uint32_t v[2]{};
         if(h.bytes!=8)return false;
         std::memcpy(v,data,8);
         return h.uid==backendUid+1 &&
            h.opcode==Commands::IDirect3DDevice9Ex_SetRenderState &&
            v[0]==27 && v[1]==28;
       },1);
    m105Check(resumed==1,
       "actual original Host sees ONE post-Reset Native at next ordered UID");
    std::printf("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_HOST64_PASS"
      " original_head=1 real_pool_loan_scan=1 source_stop_physical=1"
      " host_ack_uid72=1 backend_reset_uid=1 native_after_reset_uid=1"
      " actual_s3_com=0 actual_dxvk_reset=0 game_pixels=0\n");
'''

def patch(source):
    result=replace_section(source,CLIENT_START,CLIENT_END,CLIENT_REPLACEMENT)
    result=replace_section(result,CLIENT_NATIVE_NEG_START,
                           CLIENT_NATIVE_NEG_END,CLIENT_NATIVE_NONMUTATING)
    result=replace_section(result,CLIENT_TAIL_START,CLIENT_TAIL_END,
                           CLIENT_TAIL_REPLACEMENT)
    result=replace_section(result,HOST_START,HOST_END,HOST_REPLACEMENT)
    if "M105_ORIGINAL_RESET_HEAD_CLIENT32_FAILCLOSED_PASS" in result or \
       "M105_REAL_ORIGINAL_RESET_S2_STOP_POOL_NEGATIVE_ACK_HOST64_PASS" in result:
        raise ValueError("old original negative-ACK receipts cannot certify test ACK")
    if result.count("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_CLIENT32_PASS")!=1 or \
       result.count("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_HOST64_PASS")!=1:
        raise ValueError("M105 exact one test-only S3 positive chain per role")
    return result

def main():
    src=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    blob=hashlib.sha1(b"blob "+str(len(src)).encode()+b"\0"+src).hexdigest()
    if blob!=EXPECTED_BLOB:
        raise RuntimeError("original real C53 STOP+S_FALSE parent source drift")
    base.main()
    staged=OUTPUT.read_text(encoding="utf-8")
    if staged.encode("utf-8").replace(b"\r\n",b"\n")!=src:
        raise RuntimeError("extracted source differs from pinned real C53 fixture")
    body=patch(staged)
    OUTPUT.write_text(body,encoding="utf-8",newline="\n")
    manifest=OUT/"m105-original-production-fixture.json"
    data=json.loads(manifest.read_text("utf-8"))
    data.update({
      "schema":"ldb.ipc3.m105.source-postack-test-supplied-S3.v1",
      "native_fixture_sha256":hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
      "real_original_client32_to_host64_fifo":True,
      "real_original_source_stop_and_pool":True,
      "original_backend_reset_command_after_ack":True,
      "host_S3_COM_success_test_supplied":True,
      "backend_D3D9_reset_SOK_test_supplied":True,
      "real_game_reset":False,"real_game_pixels":False,
    })
    manifest.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print("M105_ORIGINAL_SOURCE_POSTACK_SYNTHETIC_S3_FIXTURE_SOURCE_PASS"
          " original_fifo=1 physical_stop=1 s3_com_positive=0"
          " backend_d3d9_positive=0 game=0")

if __name__=="__main__":
    main()

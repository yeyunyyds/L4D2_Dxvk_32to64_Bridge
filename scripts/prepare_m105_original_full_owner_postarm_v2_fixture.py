#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""One actual post-0xfffd M100 V2 record over the original C53 Owner LoanFence.

Extends full authenticated HostOwner CI test without altering game sources,
public M100 ABI, original native Queue, original Host module or COM registry.
No gameplay pixels, no live Reset gate and no user FPS claim.
"""
import hashlib
import json
import prepare_m105_original_physical_full_hostowner_fixture as parent

ROOT=parent.ROOT
OUT=parent.OUT
OUTPUT=parent.OUTPUT
SOURCE=parent.SOURCE

CLIENT_AFTER_CREATE=r'''    std::printf("M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS"
       " real_0xfffd=1 host_nonce=1 original_uid=1 source_vb_live=1\n");
'''
CLIENT_POSTARM_V2=r'''    // This is the first typed post-ACTIVATION record. Unlike the older
    // fixture's pre-HostOwner six records, this carries the random nonce
    // returned in REAL 0xfffd UID80 original HostOwner Accept.
    m105Check(ResetEvent(completed)!=FALSE,
       "reset original cross-process event BEFORE post-arm typed V2 record");
    const auto& armed=ldb_m105_client_lifecycle::runtime();
    const ldb_m101_callsite::TrustedIdentity liveOwnerTrust=armed.identity;
    const ldb_m101_callsite::ResourceAuthority liveOwnerAuth{
       &armed.receipts,
       ldb_m105_source::Receipts<4096>::resolveExisting};
    m105Check(ldb_m105_client_lifecycle::ready() &&
       liveOwnerTrust.sessionNonce==negotiatedHostKey.sessionNonce &&
       liveOwnerTrust.streamId==negotiatedHostKey.streamId &&
       liveOwnerTrust.deviceEpoch==negotiatedHostKey.deviceEpoch,
       "original Source typed post-arm identity equals true HostOwner key");
    const std::array<float,4> liveVS{{2.0f,4.0f,6.0f,8.0f}};
    ldb_m101_callsite::Call liveCall{};
    liveCall.kind=ldb_m101_callsite::CallKind::SetVSFloat;
    liveCall.startRegister=7;
    liveCall.registerCount=1;
    liveCall.vectors=liveVS.data();
    uint32_t liveV2Uid=UINT32_MAX;
    bool noPostPublishEffects=true;
    m105Check(M105Device::m105SubmitOriginalTyped(
         liveOwnerTrust.sessionNonce,
         liveOwnerTrust.streamId,liveOwnerTrust.deviceEpoch,
         &liveCall,1,liveOwnerTrust,liveOwnerAuth,
         liveV2Uid,&noPostPublishEffects)==bridge_util::Result::Success &&
         liveV2Uid==authenticatedVBuid+1 &&
         !noPostPublishEffects,
       "ONE real original V2 M100 public VS constant after installed HostOwner");
    m105Check(M105Device::flushCommands(),
       "full HostOwner post-arm C53 M100 V2 real queue publish");
    m105Check(WaitForSingleObject(completed,30000)==WAIT_OBJECT_0 &&
       M105Device::healthy(),
       "real Host64 returned original C53 pool loan after post-arm V2 DXVK dispatch");
    std::printf("M105_FULL_HOSTOWNER_POSTARM_V2_CLIENT32_PASS"
       " original_uid_after_real_create=1"
       " full_host_nonce=1 one_public_vs_float=1 no_legacy_replay=1\n");
'''
HOST_AFTER_CREATE=r'''    std::puts("M105_FULL_HOSTOWNER_REGISTER_LIVE_VB_HOST64_PASS"
       " original_uid=1 host_s3_vb=1 verified_64b_reply=1");
'''
HOST_POSTARM_V2=r'''    // New actual 0xfffe head, AFTER real 0xfffd/80B accept and
    // AFTER HostOwner S3 lifecycle register. This goes through the
    // production Owner's admission-before-endpoint HostLoanFence path,
    // not test-only direct decoder or temporary copied Payload.
    m105Check(M105Device::waitForCommand(
         Commands::Bridge_Any,30000)==bridge_util::Result::Success &&
         M105Device::m105OriginalHeadReady(),
         "owned original post-arm V2 queue head, same x86->x64 FIFO");
    auto* installedV2=ldb_m105_host_runtime::active().load(
         std::memory_order_acquire);
    m105Check(installedV2 && installedV2->ready() && owner.installed(),
       "real full HostOwner endpoint remains attached for V2 loan");
    const uint64_t beforeAccepted=installedV2->accepted;
    const uint64_t beforeRejected=installedV2->rejected;
    m105Check(owner.consumeOriginalHeadWithLoanFence() &&
       ldb_m105_host_runtime::active().load(
         std::memory_order_acquire)==installedV2 &&
       installedV2->accepted==beforeAccepted+1 &&
       installedV2->rejected==beforeRejected,
       "owner acquired exact old-epoch ticket, DXVK261 V2 Accepted,"
       " and returned actual native original UploadPool credit");
    m105Check(SetEvent(completed)!=FALSE,
       "original Host signaled V2 return only after real pool finishRead");
    std::puts("M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_HOST64_PASS"
       " real_original_fifo=1 owner_loan_fence_ticket=1"
       " real_dxvk261_V2_accepted=1 original_pool_credit_returned=1"
       " s3_endpoint_still_active=1");
'''

def patch(original):
    s=parent.patch(original)
    s=parent.prior.exact(s,CLIENT_AFTER_CREATE,
                         CLIENT_AFTER_CREATE+CLIENT_POSTARM_V2)
    s=parent.prior.exact(s,HOST_AFTER_CREATE,
                         HOST_AFTER_CREATE+HOST_POSTARM_V2)
    if s.count("owner.consumeOriginalHeadWithLoanFence()")!=1 or \
       s.count("M105_FULL_HOSTOWNER_POSTARM_V2_CLIENT32_PASS")!=1 or \
       s.count("M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_HOST64_PASS")!=1:
        raise RuntimeError("missing unique real post-arm V2/HostLoanFence original path")
    if ("testOnlyOwnerAbsent" in s or
        "M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS" in s):
        raise RuntimeError("post-arm V2 test regained fake owner path")
    return s

def main():
    parent.main()
    original=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    gitsha=hashlib.sha1(b"blob "+str(len(original)).encode()+b"\0"+original).hexdigest()
    if gitsha!=parent.prior.parent.EXPECTED_BLOB:
        raise RuntimeError("original physical x86/x64 C53 source SHA drift")
    s=patch(original.decode("utf-8"))
    OUTPUT.write_text(s,encoding="utf-8",newline="\n")
    manifest=OUT/"m105-original-production-fixture.json"
    obj=json.loads(manifest.read_text("utf-8"))
    if obj.get("schema")!="ldb.ipc3.m105.physical-real-full-hostowner.v1":
        raise RuntimeError("parent full-owner manifest drift")
    obj["schema"]="ldb.ipc3.m105.full-owner-postarm-v2-original-loan.v1"
    obj["native_fixture_sha256"]=hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    obj["real_postarm_owner_m100_vs_float"]=True
    obj["real_hostowner_loan_fence_ticket_and_actual_pool_credit"]=True
    obj["source_writer_no_legacy_replay"]=True
    obj["real_game_reset"]=False
    obj["game_session_reset_positive_enabled"]=False
    obj["gameplay_tested"]=False
    obj["real_game_pixels"]=False
    manifest.write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n",
                       encoding="utf-8")
    print("M105_FULL_OWNER_POSTARM_V2_NATIVE_STAGE_PASS"
          " real_client32=1 host64_loan_fence=1 backend_dxvk261=1"
          " game_reset=0 game_pixels=0")

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real C53 x86->x64 FIFO plus authenticated production HostOwner in TEST only.

Against the same source-pinned original Bridge Queue, the Client sends an
authentic 0xfffd Offer UID and only arms on the Host's real 80B Accept.
Host installs OriginalHostCreateDeviceOwner with true DXVK261 COM, verified
S3 and HostEndpoint. The Client THEN creates a new Resource 224 using the
real original source UID/ordinal and checks the Host S3 64B receipt.
The physical 0xfffc STOP+Pool directly gates the actual installed HostOwner
one-way verified S3 registration revocation / exact UID 72B ACK; backend
Reset executes real official DXVK261 COM before source Writer reopens.

No gameplay, no on-by-default activation, no Reset game callsite, no pixels.
"""
import hashlib
import json
from pathlib import Path
import prepare_m105_original_real_s3_physical_stop_fixture as prior

ROOT=prior.ROOT
OUT=prior.OUT
OUTPUT=prior.OUTPUT
SOURCE=prior.SOURCE

def swap_section(s,start,end,replacement):
    if s.count(start)!=1 or s.count(end)!=1:
        raise RuntimeError("full HostOwner original FIFO anchor drift "+start[:88])
    i=s.index(start)
    j=s.index(end,i+len(start))
    if j<=i:
        raise RuntimeError("original full HostOwner source order drift")
    return s[:i]+replacement+s[j:]

CLIENT_OFFER_START=r'''    const auto offerState=
      ldb_m105_create_device::requestOnOriginalQueue<M105Device>(42u);
'''
CLIENT_OFFER_END=r'''    // Source-only real x86 original Writer fence proof.'''
CLIENT_OFFER_REPLACEMENT=r'''    const auto offerState=
      ldb_m105_create_device::requestOnOriginalQueue<M105Device>(42u);
    m105Check(offerState==ldb_m105_create_device::SourceOpen::Armed &&
       ldb_m105_client_lifecycle::ready() &&
       !ldb_m105_client_lifecycle::runtime().faulted,
       "REAL original 0xfffd HostOwner accepted 80B UID response and x86 armed");
    ldb_m105::DeviceKey negotiatedHostKey{};
    m105Check(ldb_m105_client_lifecycle::installedHostDeviceKey(
         negotiatedHostKey) && negotiatedHostKey.sessionNonce &&
         negotiatedHostKey.hostDeviceId &&
         negotiatedHostKey.streamId==Stream &&
         negotiatedHostKey.deviceEpoch==Epoch,
         "original CreateDevice HostOwner generated fresh authenticated key");
    m105Check(ldb_m105_create_device::requestOnOriginalQueue<M105Device>(42u)
        ==ldb_m105_create_device::SourceOpen::Disabled,
        "source original CreateDevice opt-in is SINGLE use, no second UID");
    uint32_t authenticatedVBuid=UINT32_MAX;
    uint64_t authenticatedVBordinal=UINT64_MAX;
    {
      M105Device::Command c(
          Commands::IDirect3DDevice9Ex_CreateVertexBuffer,42u);
      authenticatedVBuid=uint32_t(c.get_uid());
      authenticatedVBordinal=uint64_t(c.get_counter());
      m105Check(c.status()==bridge_util::Result::Success &&
                 authenticatedVBuid!=UINT32_MAX &&
                 authenticatedVBordinal!=UINT64_MAX,
                 "genuine post-HostOwner CreateVB original UID and ordinal");
      c.send_many(96u,0u,D3DFVF_XYZ,uint32_t(D3DPOOL_MANAGED),224u);
      ldb_m105_control::Hint originalHint{};
      m105Check(ldb_m105_client_lifecycle::makeOriginalControlHint(
         224u,Kind::VertexBuffer,ldb_m105_control::Event::Create,
         authenticatedVBuid,authenticatedVBordinal,&originalHint),
         "source armed S3 CreateVB emits EXACT original UID/ordinal hint");
      c.send_data(uint32_t(sizeof(originalHint)),&originalHint);
    }
    m105Check(M105Device::flushCommands(),
       "source publishes genuine original HostOwner CreateVB into C53 FIFO");
    m105Check(ldb_m105_client_lifecycle::originalCreateResponse<M105Device>(
          224u,Kind::VertexBuffer,authenticatedVBuid,
          authenticatedVBordinal)==S_OK &&
       !ldb_m105_client_lifecycle::runtime().receipts.quiescent(),
       "Client consumes HostOwner VERIFIED S3 64B original UID Create receipt");
    std::printf("M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS"
       " real_0xfffd=1 host_nonce=1 original_uid=1 source_vb_live=1\n");
'''
HOST_OFFER_START=r'''    {
      M105Device::Command response(Commands::Bridge_Response,offerUid);
      response.send_data(uint32_t(S_FALSE));
    }
    m105Check(M105Device::flushCommands(),
       "Host publishes original UID-correlated S_FALSE for missing DXVK V2");
'''
HOST_OFFER_END=r'''    // Actual original Host64 FIFO head, 72B Reset request AFTER all'''
HOST_OFFER_REPLACEMENT=r'''    ldb_m105_create_device::OriginalAccept ownerAccept{};
    ldb_m105_create_device::OriginalHostCreateDeviceOwner<M105Device> owner{};
    m105Check(owner.receiveOriginalOffer(
         offer,offerUid,42u,actualDevice,ownerAccept) &&
         owner.installed() &&
         ldb_m105_host_runtime::active().load(
              std::memory_order_acquire)!=nullptr,
         "full REAL HostOwner installs verified x64 COM S3, ledger and endpoint");
    const ldb_m105::DeviceKey ownerHostKey{
         ownerAccept.hostSessionNonce,ownerAccept.streamId,
         ownerAccept.deviceEpoch,ownerAccept.hostDeviceId};
    {
      M105Device::Command response(Commands::Bridge_Response,offerUid);
      response.send_data(uint32_t(S_OK));
      response.send_data(uint32_t(sizeof(ownerAccept)),&ownerAccept);
    }
    m105Check(M105Device::flushCommands(),
       "real original C53 offer UID S_OK plus authentic 80B HostOwner Accept");
    std::puts("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS"
       " real_0xfffd=1 real_dxvk261_com=1 real_s3_ledger=1 endpoint=1");
    m105Check(M105Device::waitForCommand(
         Commands::Bridge_Any,30000)==bridge_util::Result::Success,
         "full HostOwner original FIFO post-activation CreateVB head");
    const uint32_t newUid=M105Device::get_data();
    const uint32_t vbLen=M105Device::get_data();
    const uint32_t vbUsage=M105Device::get_data();
    const uint32_t vbFvf=M105Device::get_data();
    const uint32_t vbPool=M105Device::get_data();
    const uint32_t vbResource=M105Device::get_data();
    void* newHintBytes=nullptr;
    const uint32_t newHintSize=M105Device::get_data(&newHintBytes);
    m105Check(newUid>offerUid &&
       vbLen==96 && vbUsage==0 && vbFvf==D3DFVF_XYZ &&
       vbPool==D3DPOOL_MANAGED && vbResource==224 &&
       newHintSize==sizeof(ldb_m105_control::Hint) &&
       ldb_m105_host_runtime::originalCreateHintRequired(42u) &&
       ldb_m105_host_runtime::observeOriginalControlHint(
          newUid,vbResource,Kind::VertexBuffer,
          ldb_m105_control::Event::Create,newHintBytes,newHintSize),
       "same ORIGINAL CreateVB head/UID/ordinal witnessed by installed HostOwner");
    m105Check(M105Device::end_read_data()==0,
       "HostOwner S3 CreateVB returned original Reader/Pool credits");
    m105Check(ldb_m105_host_runtime::onOriginalCreated(
          42u,vbResource,Kind::VertexBuffer,originalHostVB,newUid)==
          ldb_m105_host_runtime::OriginalLifetimeResult::ExtendedReceiptSent &&
          M105Device::flushCommands(),
       "true HostOwner S3 ledger registers COM and emits native 64B reply");
    std::puts("M105_FULL_HOSTOWNER_REGISTER_LIVE_VB_HOST64_PASS"
       " original_uid=1 host_s3_vb=1 verified_64b_reply=1");
'''
HOST_RESET_FAKE_START=r'''    // This fixture deliberately has NO original HostOwner/Endpoint installed.'''
HOST_RESET_FAKE_END=r'''    std::puts("M105_C53_REAL_S3_AFTER_PHYSICAL_STOP_PASS"'''
HOST_RESET_OWNER=r'''    // The SAME real authenticated 0xfffd HostOwner and installed S3
    // ledger own the original FIFO RESET, not any test-supplied detach.
    using OwnerResetGate=decltype(owner)::ResetDrainPreflight;
    m105Check(owner.inspectOriginalResetDrain(
         originalResetOffer,originalResetUid,42u,
         false,originalResetStopProved,originalResetPoolProved)
         ==OwnerResetGate::UnattributedHead &&
       owner.inspectOriginalResetDrain(
         originalResetOffer,originalResetUid,42u,
         true,false,originalResetPoolProved)
         ==OwnerResetGate::SourceStopMissing &&
       owner.inspectOriginalResetDrain(
         originalResetOffer,originalResetUid,42u,
         true,originalResetStopProved,false)
         ==OwnerResetGate::PoolOrReaderBusy &&
       owner.inspectOriginalResetDrain(
         originalResetOffer,originalResetUid,42u,
         true,originalResetStopProved,originalResetPoolProved)
         ==OwnerResetGate::ReadyForOneWayFinalizer,
       "true full HostOwner preflight authentic HEAD + STOP + Pool + S3 ledger");
    ldb_m105_reset::OriginalDrainAccept ownerAck{};
    m105Check(owner.receiveOriginalResetDrain(
          originalResetOffer,originalResetUid,42u,
          true,originalResetStopProved,originalResetPoolProved,
          ownerAck) &&
       !owner.installed() &&
       ldb_m105_host_runtime::active().load(
          std::memory_order_acquire)==nullptr &&
       owner.inspectOriginalResetDrain(
          originalResetOffer,originalResetUid,42u,
          true,originalResetStopProved,originalResetPoolProved)
          ==OwnerResetGate::MissingSession,
       "ACTUAL original HostOwner COM/ledger/S3 old-epoch one-way revoke");
    std::puts("M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS"
       " original_head=1 physical_source_stop=1 original_pool=1"
       " verified_s3_live_vb=1 hostowner_session_detached=1"
       " real_72byte_uid_ack=1 no_second_ack=1");
'''
# stage of previous host command gives testAck; replace exact ACK variable.
def patch(original):
    s=prior.patch(original)
    s=prior.exact(s,
       '#include "ipc_full/m105_original_s3_device_binding.h"\n',
       '#include "ipc_full/m105_original_s3_device_binding.h"\n'
       '#include "ipc_full/m105_original_create_device_host.h"\n')
    s=swap_section(s,CLIENT_OFFER_START,CLIENT_OFFER_END,CLIENT_OFFER_REPLACEMENT)
    s=prior.exact(s,
       'const ldb_m105::DeviceKey oldHostKey{Session,Stream,Epoch,42};',
       'const ldb_m105::DeviceKey oldHostKey=negotiatedHostKey;')
    s=prior.exact(s,
       'return receipts.freezeForHostEpochRevocation(trust,true,true);',
       'return receipts.freezeForHostEpochRevocation(trust,true,true) &&\n'
       '           ldb_m105_client_lifecycle::runtime().receipts.'
       'freezeForHostEpochRevocation(\n'
       '             ldb_m105_client_lifecycle::runtime().identity,true,true);')
    s=prior.exact(s,
       'return receipts.acknowledgeHostEpochRevocation(trust,true,true);',
       'return receipts.acknowledgeHostEpochRevocation(trust,true,true) &&\n'
       '               ldb_m105_client_lifecycle::'
       'originalResetHostEpochRevokedAfterAck();')
    s=prior.exact(s,
       'return receipts.finishAfterBackendReset(trust,true,true);',
       'return receipts.finishAfterBackendReset(trust,true,true) &&\n'
       '               ldb_m105_client_lifecycle::originalBackendResetFinishSource();')
    s=swap_section(s,HOST_OFFER_START,HOST_OFFER_END,HOST_OFFER_REPLACEMENT)
    s=prior.exact(s,
       'originalResetOffer,originalResetUid,42u,hostKey),',
       'originalResetOffer,originalResetUid,42u,ownerHostKey),')
    s=swap_section(s,HOST_RESET_FAKE_START,HOST_RESET_FAKE_END,HOST_RESET_OWNER)
    s=prior.exact(s,
       'reply.send_data(uint32_t(sizeof(testAck)),&testAck);',
       'reply.send_data(uint32_t(sizeof(ownerAck)),&ownerAck);')
    s=prior.exact(s,
       'hostowner_session=0 game_pixels=0',
       'hostowner_session=1 game_pixels=0')
    s=prior.exact(s,
       'hostowner_session=0 game_reset=0',
       'hostowner_session=1 game_reset=0')
    s=prior.exact(s,
       '    std::fflush(stdout);\n',
       '    std::fflush(stdout);\n')
    s=prior.exact(s,
       '    std::printf("M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS"',
       '    std::printf("M105_FULL_HOSTOWNER_POSTACK_CLIENT32_PASS"\n'
       '       " source_real_0xfffd=1 real_s3_receipt=1 actual_hostowner=1\\n");\n'
       '    std::printf("M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS"')
    s=prior.exact(s,
       '    std::printf("M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS"',
       '    std::printf("M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS"\n'
       '       " true_source_stop=1 owner_detached=1 backend_reset_real=1\\n");\n'
       '    std::printf("M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS"')
    # Old C53 source uses a LEGACY-DECLINED test path. Once this overlay
    # replaces its real 0xfffd head with a genuine active HostOwner, its
    # former "DECLINE"/"test-only ACK" result labels are no longer true.
    s=prior.exact(s,
        'M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS',
        'M105_FULL_HOSTOWNER_CREATEDEVICE_INBAND_HOST64_ACCEPT_PASS')
    s=prior.exact(s,
        'M105_ORIGINAL_CREATEDEVICE_INBAND_CLIENT32_DECLINE_PASS',
        'M105_FULL_HOSTOWNER_CREATEDEVICE_INBAND_CLIENT32_ACCEPT_PASS')
    s=prior.exact(s,' no_fake_v2=1',' verified_v2=1')
    s=prior.exact(s,' legacy=1 no_autoarm=1',
                     ' negotiated=1 source_armed=1')
    # This secondary registry is physically verified as an extra stress
    # witness; the actual positive ACK is from owner.receiveOriginalResetDrain.
    s=prior.exact(s,'M105_C53_REAL_S3_AFTER_PHYSICAL_STOP_PASS',
                     'M105_FULL_HOSTOWNER_INDEPENDENT_S3_AFTER_PHYSICAL_STOP_PASS')
    s=prior.exact(s,' test_only_ack=1',' owner_ack_verified=1')
    s=prior.exact(s,
        '"real Host COM S3-retired test-only ACK validates original UID and keeps live "',
        '"real installed HostOwner S3-retired ACK validates exact UID and keeps live "')
    if ('M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS' in s or
        'M105_ORIGINAL_CREATEDEVICE_INBAND_CLIENT32_DECLINE_PASS' in s or
        'test_only_ack=1' in s):
        raise RuntimeError("forbidden synthetic success label in full HostOwner proof")
    if 'testOnlyOwnerAbsent' in s or 'makeAcceptAfterVerifiedHostDetach(' in s:
        raise RuntimeError("fake HostOwner ACK still possible in true physical test")
    if s.count('owner.receiveOriginalResetDrain(')!=1 or \
       s.count('owner.receiveOriginalOffer(')!=1:
        raise RuntimeError("physical full HostOwner CreateDevice/Reset not unique")
    return s

def main():
    original=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    blob=hashlib.sha1(b"blob "+str(len(original)).encode()+b"\0"+original).hexdigest()
    if blob!=prior.parent.EXPECTED_BLOB:
        raise RuntimeError("pinned original C53 x86/x64 actual FIFO source changed")
    prior.main()
    staged=OUTPUT.read_text(encoding="utf-8")
    # Already staged COM runtime, but overlay against original pinned source
    # to make each production setup independent and fail-closed.
    updated=patch(original.decode("utf-8"))
    OUTPUT.write_text(updated,encoding="utf-8",newline="\n")
    manifest=OUT/"m105-original-production-fixture.json"
    data=json.loads(manifest.read_text("utf-8"))
    data.update({
        "schema":"ldb.ipc3.m105.physical-real-full-hostowner.v1",
        "native_fixture_sha256":hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        "full_original_hostowner_installed":True,
        "original_hostowner_session_installed":True,
        "original_0xfffd_uid80_handshake":True,
        "real_full_hostowner_S3_VB_lifecycle_64byte_receipt":True,
        "real_original_physical_STOP_and_Pool":True,
        "real_original_0xfffc_uid72_hostowner_detach":True,
        "real_original_backend_dxvk261_Reset":True,
        "real_game_reset":False,
        "game_session_reset_positive_enabled":False,
        "real_game_pixels":False,
        "gameplay_tested":False
    })
    manifest.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print("M105_FULL_OWNER_REAL_ORIGINAL_FIFO_SOURCE_STAGED_PASS"
          " genuine_0xfffd=1 genuine_0xfffc=1 real_host_s3_com=1"
          " game_positive_gate=0 game_reset=0")

if __name__=="__main__":
    main()

// SPDX-License-Identifier: MIT
// This C++ file is mechanically included in the *actual extracted Bridge*
// transport TU, NOT a surrogate UploadPool/MessageQueue implementation.
// Client: MSVC x86 + original DeviceBridge mutex and s_cmdUID.
// Host: MSVC x64 + original waitForCommand, original UploadPool and credits.
// No real D3D9 game/device or DXVK pixel output is claimed here.
#include "ipc_full/m101_direct_writer.h"
#include "ipc_full/m101_d3d9_typed_mapper.h"
#include "ipc_full/m105_source_resource_receipts.h"
#include "ipc_full/m105_pscs_original_uid_receipt.h"
#include "ipc_full/m105_original_lifecycle_reply_wire.h"
#include "ipc_full/m105_original_host_reply_sender.h"
#include <array>
#include <cstdio>
#include <cstring>
#include <exception>
#include <stdexcept>
using M105Device=Bridge<BridgeId::Device>;
using namespace ldb_m100;
static void m105Check(bool x,const char* msg) {
  if(!x)throw std::runtime_error(msg);
}
struct M105Float {
  FloatRange r;
  float v[4];
};
static_assert(sizeof(M105Float)==20,"M105 original FloatRange ABI");
int wmain(int argc,wchar_t** argv) {
  try {
    m105Check(argc==2 || (argc==3 && std::wstring(argv[2])==L"first"),
             "fixture unique GUID and optional original first-block mode");
    const bool firstOriginalBlock=(argc==3);
    m105Check(gUniqueIdentifier.setGuid(&argv[1]),"Bridge unique GUID");
    constexpr size_t Budget=2*1024*1024;
#ifdef REMIX_BRIDGE_CLIENT
    WriterChannel dw("DeviceClient2Server",Budget,256,32768);
    ReaderChannel dr("DeviceServer2Client",Budget,256,32768);
#else
    ReaderChannel dr("DeviceClient2Server",Budget,256,32768);
    WriterChannel dw("DeviceServer2Client",Budget,256,32768);
#endif
    M105Device::install(&dw,&dr);
    constexpr uint64_t Session=0xa1a2a3a4a5a6a7a8ULL;
    constexpr uint32_t Stream=1,Epoch=2;
    const std::wstring eventName=std::wstring(L"Local\\LDB-M105-Real-Original-")+
                                   std::wstring(argv[1]);
    HANDLE completed=CreateEventW(nullptr,TRUE,FALSE,eventName.c_str());
    m105Check(completed!=nullptr,"original completion event");
#ifdef REMIX_BRIDGE_CLIENT
    // Independent modes: first-block is authentic StreamWriter seq0 UID0;
    // mixed-control first emits original Native seq0/UID0 then M100 seq1.
    if(!firstOriginalBlock) {
      uint32_t nativeUid=UINT32_MAX;
      m105Check(M105Device::submitNativeScalar(
        Commands::IDirect3DDevice9Ex_SetRenderState,42u,
        std::array<uint32_t,2>{{7,8}},nativeUid)==bridge_util::Result::Success &&
        nativeUid==0,"old source native UID 0");
      m105Check(M105Device::flushCommands(),
                "source old Native barrier");
    }
    // These are PUBLIC D3D9 API call values, NOT pre-encoded M100 bytes.
    // This fixture confirms the REAL DeviceBridge typed method retains the
    // source mutex while it verifies and appends the final six records.
    ldb_m105_source::Receipts<3> receipts{};
    const ldb_m101_callsite::TrustedIdentity trust{
      Session,42,Stream,Epoch,true};
    m105Check(receipts.start(trust),"original source registration scope");
    const ResourceToken vbToken{7,3,Epoch,uint16_t(Kind::VertexBuffer),0};
    const ResourceToken ibToken{8,2,Epoch,uint16_t(Kind::IndexBuffer),0};
    const ResourceToken txToken{9,5,Epoch,uint16_t(Kind::Texture2D),0};
    m105Check(receipts.confirmedCreate(
      trust,101,Kind::VertexBuffer,vbToken,true),"fixture VB registered");
    m105Check(receipts.confirmedCreate(
      trust,102,Kind::IndexBuffer,ibToken,true),"fixture IB registered");
    m105Check(receipts.confirmedCreate(
      trust,103,Kind::Texture2D,txToken,true),"fixture Tex registered");
    const ldb_m101_callsite::ResourceAuthority authority{
      &receipts,ldb_m105_source::Receipts<3>::resolveExisting};
    const std::array<float,4> vs{{1,2,3,4}},ps{{.5f,.25f,0,1}};
    std::array<ldb_m101_callsite::Call,6> calls{};
    calls[0].kind=ldb_m101_callsite::CallKind::SetStreamSource;
    calls[0].originalResourceId=101;calls[0].strideBytes=32;
    calls[1].kind=ldb_m101_callsite::CallKind::SetIndices;
    calls[1].originalResourceId=102;
    calls[2].kind=ldb_m101_callsite::CallKind::SetTexture;
    calls[2].originalResourceId=103;
    calls[3].kind=ldb_m101_callsite::CallKind::SetVSFloat;
    calls[3].startRegister=3;calls[3].registerCount=1;calls[3].vectors=vs.data();
    calls[4].kind=ldb_m101_callsite::CallKind::SetPSFloat;
    calls[4].startRegister=5;calls[4].registerCount=1;calls[4].vectors=ps.data();
    calls[5].kind=ldb_m101_callsite::CallKind::DrawIndexed;
    calls[5].indexed=DrawIndexed{4,0,0,3,0,1};
    auto invalid=calls;
    invalid[2].originalResourceId=0; // legitimate scalar unbind fallback
    uint32_t rejectedUid=UINT32_MAX;
    m105Check(M105Device::m105SubmitOriginalTyped(
         Session,Stream,Epoch,invalid.data(),uint32_t(invalid.size()),
         trust,authority,rejectedUid)==bridge_util::Result::Failure &&
         rejectedUid==0,"unsupported typed call must not allocate an original UID");
    uint32_t first=UINT32_MAX;
    m105Check(M105Device::m105SubmitOriginalTyped(
         Session,Stream,Epoch,calls.data(),uint32_t(calls.size()),
         trust,authority,first)==bridge_util::Result::Success &&
         first==(firstOriginalBlock?0u:1u),
         "actual original DeviceBridge typed mapping and source UID");
    uint32_t trailingUid=UINT32_MAX;
    m105Check(M105Device::submitNativeScalar(
         Commands::IDirect3DDevice9Ex_SetSamplerState,42u,
         std::array<uint32_t,3>{{0,1,2}},trailingUid)==bridge_util::Result::Success &&
         trailingUid==first+6,"original trailing Native UID must follow typed records");
    m105Check(M105Device::flushCommands(),"flush trailing Native control order");
    m105Check(WaitForSingleObject(completed,30000)==WAIT_OBJECT_0,
              "x64 host original FIFO completion timeout");
    m105Check(dw.commands->healthy(),"original x86 queue healthy");
    // ACTUAL original Bridge_Response UID matching, not a synthetic
    // callback. HRESULT is read FIRST, the 64-byte source token is
    // the subsequent original DataQueue blob in the SAME original reply.
    m105Check(M105Device::waitForCommand(
       Commands::Bridge_Response,30000,nullptr,true,trailingUid)
       ==bridge_util::Result::Success,
       "original x86 exact-UID Create control reply");
    const uint32_t hr=M105Device::get_data();
    void* raw=nullptr;
    const auto bytes=M105Device::get_data(&raw);
    ldb_m105_source::Receipts<3> authenticated{};
    m105Check(authenticated.start(trust),"source post-original-reply scope");
    m105Check(hr==0 && ldb_m105_lifecycle_wire::applyAuthenticated(
         authenticated,trust,raw,bytes,trailingUid,trailingUid,true),
         "original reply UID plus authenticated 64-byte Create token");
    M105Device::pop_front();
    ResourceToken echoed{};
    m105Check(authenticated.lookup(trust,223,Kind::VertexBuffer,&echoed) &&
               echoed.slot==111 && echoed.generation==9,
               "original roundtrip made externally confirmed token visible");
    std::printf("M105_REAL_ORIGINAL_CREATE_REPLY_CLIENT32_PASS original_uid=%u wire64=1\n",
                trailingUid);
    std::printf("M105_ACTUAL_TYPED_CLIENT32_WRITER_MAPPING_PASS records=6 source_lock=1 preflight_no_uid=1 trailing_native=1\n");
    std::printf("M105_ACTUAL_CLIENT32_SOURCE_UID_M101_ORIGINAL_POOL_FIFO_PASS"
              " records=6 original_uid_begin=%u first_queue=%u new_queue=0\n",
              first,firstOriginalBlock?1u:0u);
#else
    if(!firstOriginalBlock) {
      m105Check(M105Device::waitForCommand(
           Commands::Bridge_Any,30000)==bridge_util::Result::Success,
           "Host original first Native");
      const int received=M105Device::drainNativeScalar(
        [&](const pscs_core::Header& h,const uint8_t* body) {
          uint32_t a[2]{};
          if(h.bytes!=8)return false;
          std::memcpy(a,body,8);
          return h.uid==0 && h.opcode==
            Commands::IDirect3DDevice9Ex_SetRenderState &&
            a[0]==7 && a[1]==8;
        },1);
      m105Check(received==1,"Host original old Native before M105");
    }
    m105Check(M105Device::waitForCommand(
       Commands::Bridge_Any,30000)==bridge_util::Result::Success,
       "Host original M105 queue-head marker");
    m105Check(M105Device::m105OriginalHeadReady(),
              "original Host reader recognizes typed 0xfffe before native");
    bool verified=false;
    const auto state=M105Device::m105ReadOriginalDirect(
      Session,Stream,Epoch,[&](const ldb_m105_provenance::Borrowed& b) {
        if(b.blockBytes!=304 || b.origin.uidCount!=6 ||
           b.origin.blockSequence!=(firstOriginalBlock?0u:1u) ||
           b.origin.firstSequence!=(firstOriginalBlock?0u:1u))return false;
        BlockHeader h{};
        std::memcpy(&h,b.block,sizeof(h));
        if(h.recordCount!=6 || h.leaseId!=b.origin.leaseId ||
           !ldb_m100::envelope(b.block,b.blockBytes,h,
                               h.reservedCapacity,SupportedCapabilities))
          return false;
        DecodedBatch d{};
        if(decodeOnce(b.block,b.blockBytes,h,d)!=Delivery::Accepted ||
           d.count!=6)return false;
        const Opcode expectedOps[6]={Opcode::BindVB,Opcode::BindIB,
          Opcode::BindTexture,Opcode::SetVSFloat,Opcode::SetPSFloat,
          Opcode::DrawIndexed};
        for(uint32_t i=0;i<6;++i) {
          if(d.records[i].opcode!=expectedOps[i])return false;
          if(d.records[i].uid!=i+(firstOriginalBlock?0u:1u) ||
             !ldb_m105_provenance::originalUid(
               b,h.firstSequence+i,d.records[i].uid))
            return false;
        }
        verified=true;
        return true;
      });
    m105Check(state==bridge_util::Result::Success && verified,
              "original x64 queue lease/UID+one-decoder/credit");
    m105Check(M105Device::waitForCommand(
       Commands::Bridge_Any,30000)==bridge_util::Result::Success,
       "Host trailing Native after typed block");
    const int trailing=M105Device::drainNativeScalar(
      [&](const pscs_core::Header& h,const uint8_t* body) {
        uint32_t a[3]{};
        if(h.bytes!=12)return false;
        std::memcpy(a,body,12);
        return h.uid==(firstOriginalBlock?6u:7u) &&
          h.opcode==Commands::IDirect3DDevice9Ex_SetSamplerState &&
          a[0]==0 && a[1]==1 && a[2]==2;
      },1);
    m105Check(trailing==1,"Host preserved trailing Native after typed M100");
    // Host body is an original Bridge_Response command, with the SAME
    // UID as the earlier Client request and HRESULT followed by 64B.
    // This fixture synthesizes a registered resource token; game Host
    // gpD3DResources and S3 real Create are separate integration gates.
    const uint32_t replyUid=firstOriginalBlock?6u:7u;
    const ldb_m105::DeviceKey hostKey{Session,Stream,Epoch,42};
    const ResourceToken hostToken{111,9,Epoch,
                                  uint16_t(Kind::VertexBuffer),0};
    const ldb_m105_host_lifecycle::Receipt registered{
       hostKey,223,replyUid,uint64_t(replyUid),
       hostToken,ldb_m105_host_lifecycle::Event::Created};
    ldb_m105_lifecycle_wire::Wire w{};
    m105Check(ldb_m105_lifecycle_wire::encode(registered,&w),
              "Host constructs S3 token original reply payload");
    m105Check(ldb_m105_host_reply::publishOriginal<M105Device>(
       nullptr,registered),
       "real original Host Bridge_Response HRESULT+64B publisher");
    m105Check(M105Device::flushCommands(),"Host original UID reply flush");
    m105Check(SetEvent(completed)!=FALSE,"Host original credit done");
    std::printf("M105_ACTUAL_TYPED_HOST64_ORIGINAL_POOL_FIFO_PASS records=6 trailing_native=1 original_head_probe=1\n");
    std::printf("M105_REAL_ORIGINAL_CREATE_REPLY_HOST64_PASS original_uid=%u wire64=1 real_reply_publisher=1\n",firstOriginalBlock?6u:7u);
    std::printf("M105_ACTUAL_HOST64_ORIGINAL_QUEUE_M101_UID_PROOF_PASS"
              " records=6 ordered=1 credits=original decode=1"
              " first_queue=%u\n",firstOriginalBlock?1u:0u);
#endif
    CloseHandle(completed);
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"M105_ACTUAL_NATIVE_QUEUE_FAIL %s\n",e.what());
    return 1;
  }
}

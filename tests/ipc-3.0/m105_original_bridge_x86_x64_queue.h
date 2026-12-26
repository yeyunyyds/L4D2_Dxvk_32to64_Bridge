// SPDX-License-Identifier: MIT
// This C++ file is mechanically included in the *actual extracted Bridge*
// transport TU, NOT a surrogate UploadPool/MessageQueue implementation.
// Client: MSVC x86 + original DeviceBridge mutex and s_cmdUID.
// Host: MSVC x64 + original waitForCommand, original UploadPool and credits.
// No real D3D9 game/device or DXVK pixel output is claimed here.
#include "ipc_full/m101_direct_writer.h"
#include "ipc_full/m105_pscs_original_uid_receipt.h"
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
// Source/Host witness uses real prepared original Channel and ProducerState,
// not synthetic queue primitives or an invented second UID.
struct M105StopProbe {
  uint32_t uid=0,device=0;
  uint64_t ordinal=0,session=0,challenge=0;
  uint32_t epoch=0,reserved=0;
};
static_assert(sizeof(M105StopProbe)==40,"original-stop fixture payload");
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
    BindVB vb{{7,3,Epoch,uint16_t(Kind::VertexBuffer),0},0,0,32};
    BindIB ib{{8,2,Epoch,uint16_t(Kind::IndexBuffer),0}};
    BindTexture tx{{9,5,Epoch,uint16_t(Kind::Texture2D),0},0};
    M105Float vs{{3,1},{1,2,3,4}};
    M105Float ps{{5,1},{.5f,.25f,0,1}};
    DrawIndexed draw{4,0,0,3,0,1};
    std::array<M105Device::M105OriginalCall,6> calls{{
      {Opcode::BindVB,&vb,sizeof(vb)},
      {Opcode::BindIB,&ib,sizeof(ib)},
      {Opcode::BindTexture,&tx,sizeof(tx)},
      {Opcode::SetVSFloat,&vs,sizeof(vs)},
      {Opcode::SetPSFloat,&ps,sizeof(ps)},
      {Opcode::DrawIndexed,&draw,sizeof(draw)}}};
    uint32_t first=UINT32_MAX;
    m105Check(M105Device::m105SubmitOriginalDirect(
         Session,Stream,Epoch,calls.data(),uint32_t(calls.size()),first)==
         bridge_util::Result::Success &&
         first==(firstOriginalBlock?0u:1u),
         "actual original DeviceBridge s_cmdUID/M101 original queue publication");
    // New source-stop transport proof ONLY: this standalone fixture has
    // no M105 resource Session/COM and does not authorize game Reset.
    // The real game uses the gated DeviceBridge helper instead.
    constexpr uint64_t Challenge=0x9182736455463728ULL;
    M105StopProbe stop{};
    {
      M105Device::Command c(
        static_cast<Commands::D3D9Command>(0xfffcu),42u);
      stop.uid=uint32_t(c.get_uid());
      stop.device=42u;
      stop.ordinal=uint64_t(c.get_counter());
      stop.session=Session;
      stop.challenge=Challenge;
      stop.epoch=Epoch;
      c.send_data(uint32_t(sizeof(stop)),&stop);
      m105Check(dw.commands->m105StampOriginalResetStop(
          stop.uid,stop.device,stop.ordinal,stop.session,
          stop.epoch,stop.challenge),
          "physical original ProducerState stamp under same Command mutex");
    }
    m105Check(dw.commands->flush(),"source original STOP fixture flush");
    m105Check(WaitForSingleObject(completed,30000)==WAIT_OBJECT_0,
              "x64 host original FIFO completion timeout");
    m105Check(dw.commands->healthy(),"original x86 queue healthy");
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
        for(uint32_t i=0;i<6;++i) {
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
    // Host reads the exact existing original 0xfffc FIFO record. The
    // observer must reject absent/wrong UID/device/nonce/epoch/challenge,
    // even though the shared ProducerState witness was independently set.
    m105Check(M105Device::waitForCommand(
        Commands::Bridge_Any,30000)==bridge_util::Result::Success,
        "x64 Host original 0xfffc FIFO stop head");
    // Actual LDB ProcessDeviceCommandQueue consumes PULL_U(currentUID)
    // BEFORE dispatching the original opcode handler. This source
    // fixture intentionally bypasses the game switch, so it must consume
    // the SAME original scalar UID before the size-prefixed stop body.
    const uint32_t dispatchedUid=M105Device::get_data();
    M105StopProbe seen{};
    void* bytes=nullptr;
    const auto size=M105Device::get_data(&bytes);
    m105Check(bytes && size==sizeof(seen),"Host stop fixture body");
    std::memcpy(&seen,bytes,sizeof(seen));
    m105Check(seen.uid==dispatchedUid,
              "Host STOP original scalar UID must match size-prefixed body");
    auto& channel=M105Device::getReaderChannel();
    m105Check(channel.commands &&
        channel.commands->m105HostSeesOriginalResetStop(
          seen.uid,seen.device,seen.ordinal,seen.session,
          seen.epoch,seen.challenge),
        "Host actual ProducerState cross-process stop witness");
    m105Check(channel.commands->m105OriginalResetStopAndLoansStable(
          seen.uid,seen.device,seen.ordinal,seen.session,
          seen.epoch,seen.challenge),
          "Host real same-head physical STOP twice around original UploadPool");
    m105Check(!channel.commands->m105OriginalResetStopAndLoansStable(
          seen.uid+1,seen.device,seen.ordinal,seen.session,
          seen.epoch,seen.challenge),
          "host double-source check rejects wrong original UID");
    m105Check(!channel.commands->m105HostSeesOriginalResetStop(
          seen.uid,seen.device,seen.ordinal,seen.session+1,
          seen.epoch,seen.challenge) &&
        !channel.commands->m105HostSeesOriginalResetStop(
          seen.uid+1,seen.device,seen.ordinal,seen.session,
          seen.epoch,seen.challenge) &&
        !channel.commands->m105HostSeesOriginalResetStop(
          seen.uid,seen.device+1,seen.ordinal,seen.session,
          seen.epoch,seen.challenge) &&
        !channel.commands->m105HostSeesOriginalResetStop(
          seen.uid,seen.device,seen.ordinal,seen.session,
          seen.epoch,seen.challenge+1) &&
        !channel.commands->m105HostSeesOriginalResetStop(
          seen.uid,seen.device,seen.ordinal,seen.session,
          seen.epoch+1,seen.challenge),
        "wrong UID/device/challenge/epoch cannot forge real stop witness");
    M105Device::pop_front();
    std::printf("M105_PHYSICAL_ORIGINAL_X86_TO_HOST64_STOP_WITNESS_PASS"
                " owned_head=1 shared_cacheline=1 original_fifo=1"
                " wrong_uid_device_nonce_epoch_rejected=1 double_snapshot_pool=1 reset_game=0\n");
    m105Check(SetEvent(completed)!=FALSE,"Host original credit done");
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

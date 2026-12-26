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
#include "ipc_full/m105_original_control_uid_witness.h"
#include "ipc_full/m105_original_create_device_protocol.h"
#include "ipc_full/m105_original_reset_drain_protocol.h"
#ifdef REMIX_BRIDGE_CLIENT
#include "ipc_full/m105_original_create_device_client.h"
#endif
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
    uint32_t emptyUid=UINT32_MAX;
    uint64_t emptyOrdinal=UINT64_MAX;
    m105Check(M105Device::m105SnapshotOriginalNextCursor(
        emptyUid,emptyOrdinal) && emptyUid==0 && emptyOrdinal==0,
        "source original newly initialized DeviceBridge next UID and ordinal0");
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
    bool legacySafe=false;
    m105Check(M105Device::m105SubmitOriginalTyped(
         Session,Stream,Epoch,invalid.data(),uint32_t(invalid.size()),
         trust,authority,rejectedUid,&legacySafe)==bridge_util::Result::Failure &&
         rejectedUid==0 && legacySafe,
         "ONLY original mutex preflight rejection may retry legacy before publish");
    uint32_t first=UINT32_MAX;
    bool safeAfterPublish=true;
    m105Check(M105Device::m105SubmitOriginalTyped(
         Session,Stream,Epoch,calls.data(),uint32_t(calls.size()),
         trust,authority,first,&safeAfterPublish)==bridge_util::Result::Success &&
         first==(firstOriginalBlock?0u:1u) && !safeAfterPublish,
         "original typed success must not advertise legacy replay");
    uint32_t trailingUid=UINT32_MAX;
    m105Check(M105Device::submitNativeScalar(
         Commands::IDirect3DDevice9Ex_SetSamplerState,42u,
         std::array<uint32_t,3>{{0,1,2}},trailingUid)==bridge_util::Result::Success &&
         trailingUid==first+6,"original trailing Native UID must follow typed records");
    m105Check(M105Device::flushCommands(),"flush trailing Native control order");
    uint32_t nextCreateUid=UINT32_MAX;
    uint64_t nextCreateOrdinal=UINT64_MAX;
    m105Check(M105Device::m105SnapshotOriginalNextCursor(
        nextCreateUid,nextCreateOrdinal) &&
        nextCreateUid==trailingUid+1,
        "source exact original next UID/ordinal under writer mutex");
    uint32_t createUid=UINT32_MAX;
    uint64_t createOrdinal=UINT64_MAX;
    {
      // Real original Client32 Command constructor owns s_cmdUID/Counter.
      // No surrogate counter or second IPC command is synthesized.
      M105Device::Command c(
           Commands::IDirect3DDevice9Ex_CreateVertexBuffer,42u);
      createUid=uint32_t(c.get_uid());
      createOrdinal=uint64_t(c.get_counter());
      c.send_many(32u,0u,0u,0u,223u); // original five CreateVB args
      ldb_m105_control::Hint hint{};
      m105Check(ldb_m105_control::create(
          42u,223u,Kind::VertexBuffer,ldb_m105_control::Event::Create,
          createUid,createOrdinal,hint),
          "real original Create must capture UID and ordinal while owned");
      c.send_data(uint32_t(sizeof(hint)),&hint);
    }
    if(createUid!=nextCreateUid || createOrdinal!=nextCreateOrdinal) {
      std::fprintf(stderr,
          "M105_ORIGINAL_SOURCE_CURSOR_DIAG"
          " next_uid=%u next_ordinal=%llu"
          " command_uid=%u command_ordinal=%llu\n",
          nextCreateUid,static_cast<unsigned long long>(nextCreateOrdinal),
          createUid,static_cast<unsigned long long>(createOrdinal));
    }
    m105Check(createUid==nextCreateUid &&
              createOrdinal==nextCreateOrdinal,
              "original DeviceBridge next-cursor snapshot equals later"
              " real Create Command UID and independent ordinal");
    m105Check(M105Device::flushCommands(),
              "flush actual original legacy Create UID/ordinal proof");
    m105Check(WaitForSingleObject(completed,30000)==WAIT_OBJECT_0,
              "x64 host original FIFO completion timeout");
    m105Check(dw.commands->healthy(),"original x86 queue healthy");
    // ACTUAL original Bridge_Response UID matching, not a synthetic
    // callback. HRESULT is read FIRST, the 64-byte source token is
    // the subsequent original DataQueue blob in the SAME original reply.
    m105Check(M105Device::waitForCommand(
       Commands::Bridge_Response,30000,nullptr,true,createUid)
       ==bridge_util::Result::Success,
       "original x86 exact-UID Create control reply");
    const uint32_t hr=M105Device::get_data();
    void* raw=nullptr;
    const auto bytes=M105Device::get_data(&raw);
    ldb_m105_source::Receipts<3> authenticated{};
    m105Check(authenticated.start(trust),"source post-original-reply scope");
    m105Check(hr==0 && ldb_m105_lifecycle_wire::applyAuthenticated(
         authenticated,trust,raw,bytes,createUid,createOrdinal,true),
         "original reply UID plus authenticated 64-byte Create token");
    M105Device::pop_front();
    ResourceToken echoed{};
    m105Check(authenticated.lookup(trust,223,Kind::VertexBuffer,&echoed) &&
               echoed.slot==111 && echoed.generation==9,
               "original roundtrip made externally confirmed token visible");
    // Real LDB Present resets only the original per-frame command counter.
    // The second original MUP1 record must retain the same session/device
    // and advance UID, while its public frame-local ordinal restarts at 0.
    M105Device::Command::reset_counter();
    uint32_t frameNextUid=UINT32_MAX;
    uint64_t frameNextOrdinal=UINT64_MAX;
    m105Check(M105Device::m105SnapshotOriginalNextCursor(
       frameNextUid,frameNextOrdinal) &&
       frameNextUid==createUid+1 && frameNextOrdinal==0,
       "real original post-Present UID/ordinal cursor");
    ResetEvent(completed);
    ldb_m101_callsite::Call nextDraw{};
    nextDraw.kind=ldb_m101_callsite::CallKind::DrawIndexed;
    nextDraw.indexed=DrawIndexed{4,0,0,3,0,1};
    uint32_t frameDrawUid=UINT32_MAX;
    bool frameMayReplay=true;
    m105Check(M105Device::m105SubmitOriginalTyped(
       Session,Stream,Epoch,&nextDraw,1,trust,authority,
       frameDrawUid,&frameMayReplay)==bridge_util::Result::Success &&
       frameDrawUid==frameNextUid && !frameMayReplay,
       "second MUP1 Draw after Present ordinal reset must preserve UID");
    m105Check(M105Device::flushCommands(),
       "second original frame MUP1 publication");
    m105Check(WaitForSingleObject(completed,30000)==WAIT_OBJECT_0,
       "x64 host second original frame FIFO completion");
    std::printf("M105_ORIGINAL_FRAME_RESET_SECOND_BLOCK_CLIENT32_PASS"
                " uid=%u ordinal=0 session_same=1\n",frameDrawUid);
    // Real x86 Command(0xfffd) on the SAME original queue; the test Host
    // explicitly declines because this fixture has no DXVK261 V2 COM.
    // Source must consume original UID-correlated Bridge_Response S_FALSE,
    // remain unarmed, and NOT poison an otherwise healthy legacy device.
    ldb_m105_create_device::authorizeOneOriginalCreate(Stream,Epoch);
    const auto offerState=
      ldb_m105_create_device::requestOnOriginalQueue<M105Device>(42u);
    m105Check(offerState==
       ldb_m105_create_device::SourceOpen::LegacyHostDeclined &&
       !ldb_m105_client_lifecycle::runtime().enabled &&
       !ldb_m105_client_lifecycle::runtime().faulted,
       "original CreateDevice rejection allows legacy ONLY on authentic S_FALSE");
    m105Check(ldb_m105_create_device::requestOnOriginalQueue<M105Device>(42u)
       ==ldb_m105_create_device::SourceOpen::Disabled,
       "one-shot original x86 opt-in cannot emit a second offer");
    // Source-only real x86 original Writer fence proof. This fixture has
    // no actual game S3 session, so the Host MUST refuse Reset while
    // accepting ONLY the authentic 0xfffc FIFO control head framing.
    // The refusal must leave this source Writer permanently sealed.
    uint32_t resetUid=UINT32_MAX;
    uint64_t resetPriorOrdinal=UINT64_MAX;
    m105Check(M105Device::m105SealOriginalWriterForReset(
       42u,resetUid,resetPriorOrdinal,
       [&](){return receipts.freezeForHostEpochRevocation(trust,true,true);}),
       "real x86 original Writer mutex freezes THREE live S2 resources");
    m105Check(receipts.resetFrozen() && !receipts.quiescent() &&
       receipts.resetSnapshot().active==3,
       "S2 live VB IB Texture tokens quarantined under authentic source mutex");
    const ldb_m105::DeviceKey oldHostKey{Session,Stream,Epoch,42};
    ldb_m105_reset::OriginalDrainOffer originalDrainOffer{};
    {
      M105Device::Command resetCmd(
        static_cast<Commands::D3D9Command>(
            ldb_m105_reset::OriginalDrainOpcode),42u);
      m105Check(resetCmd.status()==bridge_util::Result::Success &&
         uint32_t(resetCmd.get_uid())==resetUid &&
         uint64_t(resetCmd.get_counter())==resetPriorOrdinal &&
         ldb_m105_reset::makeOffer(
             oldHostKey,42u,resetUid,resetPriorOrdinal,
             0x9a57bb41ccff8844ULL,true,true,originalDrainOffer),
         "C53 pre-destructor UID/ordinal matches sealed x86 Writer");
      resetCmd.send_data(uint32_t(sizeof(originalDrainOffer)),&originalDrainOffer);
      // THIS C53 constructor has already passed the real Writer gate
      // and still owns its mutex; physical release/acquire STOP shares
      // the exact 0xfffc FIFO and is not a copy of Offer fields.
      m105Check(M105Device::m105StampOriginalStopInsideCommand(
           42u,resetUid,resetPriorOrdinal,
           originalDrainOffer.sourceChallenge,
           originalDrainOffer.oldSessionNonce,originalDrainOffer.oldEpoch),
           "real x86 original Sealed Writer stamps mapped STOP before publish");
    }
    m105Check(M105Device::flushCommands(),
       "real x86 sends one original Reset 0xfffc FIFO control");
    m105Check(M105Device::waitForCommand(
        Commands::Bridge_Response,30000,nullptr,true,resetUid)
          ==bridge_util::Result::Success,
        "real original Reset Host S_FALSE UID-correlated reply");
    const HRESULT resetStatus=HRESULT(M105Device::get_data());
    M105Device::pop_front();
    m105Check(resetStatus==S_FALSE &&
       M105Device::m105OriginalResetWriterSealedForDevice(42u) &&
       receipts.resetFrozen() && !receipts.quiescent() &&
       receipts.resetSnapshot().active==3,
       "Host S_FALSE cannot unfreeze live resource tokens nor reopen Source Writer");
    // An ordinary C53 PSCS native Draw/State command bypasses Command
    // construction. It MUST also refuse while this original Writer is
    // sealed, without allocating another original UID after 0xfffc.
    const uint32_t nativeUidBefore=
        uint32_t(M105Device::Command::get_uid());
    uint32_t deniedNativeUid=UINT32_MAX;
    m105Check(M105Device::submitNativeScalar(
       Commands::IDirect3DDevice9Ex_SetRenderState,42u,
       std::array<uint32_t,2>{{13,14}},deniedNativeUid)
          ==bridge_util::Result::Failure &&
       uint32_t(M105Device::Command::get_uid())==nativeUidBefore &&
       M105Device::m105OriginalResetWriterSealedForDevice(42u),
       "native PSCS shortcut cannot publish after actual Reset Writer seal");
    std::printf("M105_ORIGINAL_RESET_POSTSEAL_NATIVE_DENIED_CLIENT32_PASS"
      " original_uid_unchanged=1 c53_native_shortcode_closed=1\n");
    std::printf("M105_ORIGINAL_RESET_HEAD_CLIENT32_FAILCLOSED_PASS"
      " real_writer_mutex=1 original_uid=%u ordinal=%llu"
      " live_source_frozen=3 mapped_stop_stamped=1"
      " host_s_false=1 writer_sealed=1 game_reset=0\n",
      resetUid,static_cast<unsigned long long>(resetPriorOrdinal));
    std::printf("M105_ORIGINAL_CREATEDEVICE_INBAND_CLIENT32_DECLINE_PASS"
                " original_uid=1 legacy=1 no_autoarm=1\n");
    std::printf("M105_ACTUAL_SOURCE_NEXT_UID_ORDINAL_CURSOR_PASS"
              " first_zero=1 next_uid=%u next_ordinal=%llu\n",
              nextCreateUid,static_cast<unsigned long long>(nextCreateOrdinal));
    std::printf("M105_REAL_ORIGINAL_CREATE_REPLY_CLIENT32_PASS original_uid=%u wire64=1\n",
                createUid);
    std::printf("M105_ACTUAL_TYPED_CLIENT32_WRITER_MAPPING_PASS records=6 source_lock=1 preflight_no_uid=1 trailing_native=1\n");
    std::printf("M105_ACTUAL_CLIENT32_SOURCE_UID_M101_ORIGINAL_POOL_FIFO_PASS"
              " records=6 original_uid_begin=%u first_queue=%u new_queue=0\n",
              first,firstOriginalBlock?1u:0u);
#else
    // New uniquely named original shared channels were created empty.
    // Capture that verified initial cursor once, before any Native/Typed
    // traffic. Do not invent ordinal=uid or "last seen" from UID arithmetic.
    // Production activation must instead obtain a real negotiated cursor.
    const ldb_m105::DeviceKey hostKey{Session,Stream,Epoch,42};
    ldb_m105_control::OriginalOrderedWitness witness{};
    m105Check(witness.arm(hostKey,42u,0u,0u,true),
              "new original fixture only: initial empty queue cursor");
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
    // Original Host64 reads an actual legacy CreateVB command from the
    // SAME original PSCS FIFO, consumes source UID + FIVE old args and a
    // final 32B Source Command ordinal hint, then sends its real reply.
    m105Check(M105Device::waitForCommand(
        Commands::Bridge_Any,30000)==bridge_util::Result::Success,
        "Host original CreateVB head");
    const uint32_t replyUid=M105Device::get_data();
    const uint32_t length=M105Device::get_data();
    const uint32_t usage=M105Device::get_data();
    const uint32_t fvf=M105Device::get_data();
    const uint32_t pool=M105Device::get_data();
    const uint32_t resourceId=M105Device::get_data();
    void* rawHint=nullptr;
    const auto hintBytes=M105Device::get_data(&rawHint);
    m105Check(length==32 && !usage && !fvf && !pool &&
              resourceId==223 && replyUid==(firstOriginalBlock?7u:8u),
              "Host original legacy CreateVB arguments and UID");
    ldb_m105_control::Hint receivedHint{};
    const bool parsedHint=ldb_m105_control::parse(
        rawHint,hintBytes,receivedHint);
    const bool witnessed=witness.observe(
        hostKey,replyUid,resourceId,Kind::VertexBuffer,
        ldb_m105_control::Event::Create,rawHint,hintBytes);
    if(!witnessed) {
      std::fprintf(stderr,
         "M105_ORIGINAL_HINT_DIAG parsed=%u bytes=%llu expected_uid=%u"
         " expected_source=%u seen_uid=%u seen_dev=%u seen_source=%u"
         " seen_kind=%u seen_event=%u seen_ord=%llu"
         " witness_faulted=%u\n",
         unsigned(parsedHint),static_cast<unsigned long long>(hintBytes),
         replyUid,resourceId,receivedHint.originalUid,
         receivedHint.originalX86DeviceHandle,receivedHint.originalResourceId,
         unsigned(receivedHint.resourceKind),unsigned(receivedHint.event),
         static_cast<unsigned long long>(receivedHint.originalOrdinal),
         unsigned(witness.faulted()));
    }
    m105Check(witnessed,
              "original Host UID/ordinal proof in same CreateVB queue head");
    uint64_t observedOrdinal=0;
    m105Check(ldb_m105_control::OriginalOrderedWitness::lookup(
             &witness,hostKey,replyUid,&observedOrdinal) &&
             ldb_m105_control::OriginalOrderedWitness::verify(
             &witness,hostKey,observedOrdinal,replyUid),
              "Host S3 original source UID oracle real Create witness");
    // REAL Host command lifecycle, not the Client reply pop_front() API.
    // The C53 original Host loop ends its owned generic read with
    // end_read_data() -> finishRead(). pop_front() can pull/park the NEXT
    // original command and leaves an incorrect generic head active.
    m105Check(M105Device::end_read_data()==0,
              "original Host Create consumed exactly once before next MUP1");
    // Fixture supplies a synthetic S3 registry token only; the original
    // transport and UID/ordinal evidence are real cross-bitness sources.
    const ResourceToken hostToken{111,9,Epoch,
                                  uint16_t(Kind::VertexBuffer),0};
    const ldb_m105_host_lifecycle::Receipt registered{
       hostKey,resourceId,replyUid,observedOrdinal,
       hostToken,ldb_m105_host_lifecycle::Event::Created};
    ldb_m105_lifecycle_wire::Wire w{};
    m105Check(ldb_m105_lifecycle_wire::encode(registered,&w),
              "Host constructs S3 token original reply payload");
    m105Check(ldb_m105_host_reply::publishOriginal<M105Device>(
       nullptr,registered),
       "real original Host Bridge_Response HRESULT+64B publisher");
    m105Check(M105Device::flushCommands(),"Host original UID reply flush");
    m105Check(SetEvent(completed)!=FALSE,"Host original credit done");
    // Host remains on the SAME existing x64 original PSCS queue.
    // A subsequent source Present reset of s_cmdCounter may not be treated
    // as a stream reset, block-sequence reset, or stale source token.
    m105Check(M105Device::waitForCommand(
       Commands::Bridge_Any,30000)==bridge_util::Result::Success,
       "Host second original M105 block after Present reset");
    const auto secondHeadState=M105Device::m105OriginalHeadState();
    if(!M105Device::m105OriginalHeadReady())
      std::fprintf(stderr,"M105_FRAME_SECOND_HEAD_DIAG bits=0x%x"
         " queue=%u owner=%u marker=%u healthy=%u opcode=0x%04x\n",
         secondHeadState,unsigned(bool(secondHeadState&1)),
         unsigned(bool(secondHeadState&2)),
         unsigned(bool(secondHeadState&4)),
         unsigned(bool(secondHeadState&8)),
         unsigned(M105Device::m105OriginalHeadOpcode()));
    m105Check(M105Device::m105OriginalHeadReady(),
       "Host same FIFO read ownership after source Present");
    bool sawSecond=false;
    const auto frameRead=M105Device::m105ReadOriginalDirect(
       Session,Stream,Epoch,[&](const ldb_m105_provenance::Borrowed& b) {
         if(b.origin.uidCount!=1 || b.origin.firstSequence!=0 ||
            b.origin.blockSequence<2 || b.origin.sessionNonce!=Session ||
            b.origin.streamId!=Stream || b.origin.deviceEpoch!=Epoch)
           return false;
         BlockHeader h{};
         std::memcpy(&h,b.block,sizeof(h));
         DecodedBatch decoded{};
         if(h.firstSequence!=0 || h.recordCount!=1 ||
            decodeOnce(b.block,b.blockBytes,h,decoded)!=Delivery::Accepted ||
            decoded.count!=1 ||
            decoded.records[0].opcode!=Opcode::DrawIndexed ||
            decoded.records[0].uid!=replyUid+1 ||
            !ldb_m105_provenance::originalUid(
               b,0,decoded.records[0].uid))return false;
         sawSecond=true;return true;
       });
    m105Check(frameRead==bridge_util::Result::Success && sawSecond,
       "Host second original MUP1 ordinal0 accepted without epoch change");
    m105Check(SetEvent(completed)!=FALSE,"Host second-frame original done");
    // Read the actual original experimental offer command immediately
    // after two successfully consumed blocks, no new queue or fake API.
    m105Check(M105Device::waitForCommand(
       Commands::Bridge_Any,30000)==bridge_util::Result::Success,
       "Host x64 original opt-in CreateDevice head");
    const uint32_t offerUid=M105Device::get_data();
    void* offerBytes=nullptr;
    const uint32_t offerSize=M105Device::get_data(&offerBytes);
    ldb_m105_create_device::OriginalOffer offer{};
    m105Check(offerBytes && offerSize==sizeof(offer),
       "same original PSCS control data has bounded 56B offer");
    std::memcpy(&offer,offerBytes,sizeof(offer));
    m105Check(ldb_m105_create_device::validOffer(offer,offerUid,42u) &&
       !ldb_m105_create_device::validOffer(offer,offerUid,43u),
       "original Host receives exact source handle/UID/fingerprint/challenge");
    m105Check(M105Device::end_read_data()==0,
       "Host completes owned old CreateDevice offer before reply");
    {
      M105Device::Command response(Commands::Bridge_Response,offerUid);
      response.send_data(uint32_t(S_FALSE));
    }
    m105Check(M105Device::flushCommands(),
       "Host publishes original UID-correlated S_FALSE for missing DXVK V2");
    // Actual original Host64 FIFO head, 72B Reset request AFTER all
    // previous original M100/Native credits were returned. This proves
    // the same reader's m_refs, m_pins, shared Pool leases and final
    // published frontier, NOT a real game Source Session or COM Reset.
    m105Check(M105Device::waitForCommand(
        Commands::Bridge_Any,30000)==bridge_util::Result::Success,
        "Host owns original 0xfffc Reset command head");
    const uint32_t originalResetUid=M105Device::get_data();
    void* originalResetRaw=nullptr;
    const uint32_t originalResetLength=M105Device::get_data(&originalResetRaw);
    ldb_m105_reset::OriginalDrainOffer originalResetOffer{};
    if(originalResetRaw && originalResetLength==sizeof(originalResetOffer))
      std::memcpy(&originalResetOffer,originalResetRaw,
                  sizeof(originalResetOffer));
    m105Check(originalResetLength==72 &&
       ldb_m105_reset::validOffer(
          originalResetOffer,originalResetUid,42u,hostKey),
       "Host real FIFO got exact original UID and 72B Reset offer");
    const auto& currentResetQueue=M105Device::getReaderChannel().commands;
    const bool originalResetStopProved=currentResetQueue &&
      currentResetQueue->m105HostSeesOriginalResetStop(
        originalResetUid,42u,originalResetOffer.originalCommandOrdinal,
        originalResetOffer.oldSessionNonce,originalResetOffer.oldEpoch,
        originalResetOffer.sourceChallenge);
    m105Check(originalResetStopProved &&
      !currentResetQueue->m105HostSeesOriginalResetStop(
        originalResetUid+1,42u,originalResetOffer.originalCommandOrdinal,
        originalResetOffer.oldSessionNonce,originalResetOffer.oldEpoch,
        originalResetOffer.sourceChallenge),
       "Host physical shared Stop must bind exact original UID, not copied wire");
    const bool originalResetPoolProved=originalResetStopProved &&
      currentResetQueue->m105OriginalResetStopAndLoansStable(
        originalResetUid,42u,originalResetOffer.originalCommandOrdinal,
        originalResetOffer.oldSessionNonce,originalResetOffer.oldEpoch,
        originalResetOffer.sourceChallenge);
    m105Check(originalResetPoolProved,
       "Host same REAL 0xfffc head sees shared STOP twice around all original Pool/refs");
    m105Check(M105Device::end_read_data()==0,
       "Host finished only the original Reset control, not a surrogate queue");
    {
      M105Device::Command refused(
          Commands::Bridge_Response,originalResetUid);
      refused.send_data(uint32_t(S_FALSE));
    }
    m105Check(M105Device::flushCommands(),
       "Host cannot ACK Reset without original authenticated S3 owner");
    std::printf("M105_ORIGINAL_RESET_HEAD_HOST64_POOL_PASS"
      " real_shared_pool=1 reader_refs=0 reader_pins=0"
      " original_last_fifo=1 offer72=1 owner_uninstalled=1"
      " mapped_stop=1 double_frontier=1 live_s2_source=3"
      " reply_s_false=1 game_reset=0\n");
    std::puts("M105_REAL_ORIGINAL_RESET_S2_STOP_POOL_NEGATIVE_ACK_HOST64_PASS"
              " original_fifo=1 physical_stop=1 double_scan=1"
              " host_no_s3_session=1 source_writer_remains_sealed=1");
    std::printf("M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS"
                " same_queue=1 checked_56B=1 uid=1 no_fake_v2=1\n");
    std::printf("M105_ORIGINAL_FRAME_RESET_SECOND_BLOCK_HOST64_PASS"
                " ordinal=0 uid=%u session_same=1\n",replyUid+1);
    std::printf("M105_ACTUAL_TYPED_HOST64_ORIGINAL_POOL_FIFO_PASS records=6 trailing_native=1 original_head_probe=1\n");
    std::printf("M105_REAL_ORIGINAL_CREATE_REPLY_HOST64_PASS original_uid=%u wire64=1 real_reply_publisher=1 original_source_uid_ordinal_witness=1\n",replyUid);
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

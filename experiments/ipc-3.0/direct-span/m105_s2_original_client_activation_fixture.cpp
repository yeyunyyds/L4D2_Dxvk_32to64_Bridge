// SPDX-License-Identifier: MIT
// S2 M105 real source-contract fixture ONLY. Host Ready / original reply
// authenticated flags are TEST INPUTS (not live game). Uses the exact
// M-owned x86 Source Receipts and original M105 64B Wire ABI, never a
// second packet queue or fabricated original UID/ResourceToken table.
#include "m105_s2_original_client_activation_gate.h"
#include <array>
#include <iostream>
#include <stdexcept>
#include <cstdint>
#include <cstring>
namespace g=ldb_m105_s2_client_gate;
namespace m=ldb_m100;
namespace s=ldb_m105_source;
namespace w=ldb_m105_lifecycle_wire;
using g::Reply;using g::Event;using g::Phase;
static void check(bool b,const char* why) {if(!b)throw std::runtime_error(why);}
static ldb_m101_callsite::TrustedIdentity identity(uint32_t epoch=2) {
  return {0xa1a2a3a4a5a6a7a8ULL,0x8805,1,epoch,true};
}
static ldb_m105::DeviceKey host(uint32_t epoch=2) {
  return {identity(epoch).sessionNonce,1,epoch,0x3391};
}
static ldb_m105::Negotiated negotiated() {
  ldb_m105::Negotiated n{};
  n.wireAbi=m::Abi;
  n.clientCaps=m::SupportedCapabilities;
  n.hostCaps=m::SupportedCapabilities;
  n.receiverCaps=m::SupportedCapabilities;
  n.sourceFingerprint=ldb_m105::CanonicalM100V1Fingerprint;
  n.clientReady=n.hostReady=n.receiverReady=true;
  return n;
}
struct NativeCursor {
  uint32_t nextUid=100;
  uint64_t nextOrdinal=0;
  bool available=true;
  static bool get(void* self,uint32_t* u,uint64_t* o)noexcept {
    auto& s=*static_cast<NativeCursor*>(self);
    if(!s.available || !u || !o)return false;
    *u=s.nextUid;*o=s.nextOrdinal;return true;
  }
  g::OriginalCursor callbacks()noexcept{return {this,&get};}
};
static g::HostConfirmedBarrier proof(const NativeCursor& cursor,
                                     uint32_t epoch=2){
  g::HostConfirmedBarrier p{};
  p.actualHost=host(epoch);p.agreed=negotiated();
  p.sourceDeviceHandle=identity(epoch).sourceDeviceIdentity;
  p.nextOriginalUid=cursor.nextUid;
  p.nextOriginalOrdinal=cursor.nextOrdinal;
  p.originalHandshakeReplyUid=99;
  p.originalReplyUidAuthenticated=true;
  p.originalReplyFullyConsumed=true;
  p.officialDxvk261V2BoundToThisHostDevice=true;
  p.sameHostS3LedgerInstalled=true;
  p.originalHostReplyLaneInstalled=true;
  p.originalFifoAtQuiescentBarrier=true;
  return p;
}
static m::ResourceToken token(m::Kind kind,uint32_t slot,
                               uint32_t generation,uint32_t epoch=2) {
  return {slot,generation,epoch,uint16_t(kind),0};
}
static w::Wire genuineWire(uint32_t uid,uint64_t ordinal,
                          uint32_t sourceId,m::Kind kind,
                          g::Event event,const m::ResourceToken& tok,
                          uint32_t epoch=2) {
  check(tok.kind==uint16_t(kind),"receipt kind must match Host COM kind");
  const ldb_m105_host_lifecycle::Receipt original{
    host(epoch),sourceId,uid,ordinal,tok,
    event==g::Event::Create?
       ldb_m105_host_lifecycle::Event::Created:
       ldb_m105_host_lifecycle::Event::Retired};
  w::Wire out{};
  check(w::encode(original,&out),"M-own original Host Ledger 64B encode");
  return out;
}
// Explicit test-only stand-ins. Production MUST bind the existing
// ldb_m105_client_lifecycle::poison/disarmAfterQuiescence runtime, not
// pretend that S2 Gate::phase alone fences the actual M Draw hook.
static uint32_t fakeStops=0,fakeDisarms=0,fakePoisons=0;
static bool fakeSourceStop()noexcept{++fakeStops;return true;}
static bool fakeRuntimeDisarm()noexcept{++fakeDisarms;return true;}
static void fakeRuntimePoison()noexcept{++fakePoisons;}
using Gate=g::ClientActivationGate<12>;
using Receipts=s::Receipts<12>;
static bool start(Gate& gate,Receipts& source,NativeCursor& cursor,
                  uint32_t epoch=2){
  auto p=proof(cursor,epoch);
  return gate.armAfterOriginalHostConfirmation(
    p,identity(epoch),cursor.callbacks(),true,
    [&](const ldb_m101_callsite::TrustedIdentity& id,bool hostReady){
      return hostReady&&source.start(id);
    });
}
static bool absent(const Receipts& table,uint32_t id,
                   m::Kind kind,uint32_t epoch=2){
  m::ResourceToken out{};
  return !table.lookup(identity(epoch),id,kind,&out);
}
static void cleanAfter(Gate& gate,Receipts& table,
                      bool all=true) {
  check(gate.completeDisarmAfterDrain(table,true,all,all,all,all,all,all,&fakeRuntimeDisarm),
        "all old PSCS loans/replies + S3 refs fully retired");
  check(gate.phase()==Phase::Off,"no silently retained old session");
}
int main() {
 try {
  // Strict arm: no auto-start from a valid V1 capability alone, a copied
  // Host struct, wrong original reply UID, or a stale source cursor.
  {
    Gate gate{};Receipts source{};NativeCursor cursor{};
    auto p=proof(cursor);
    unsigned installs=0;
    auto install=[&](const ldb_m101_callsite::TrustedIdentity& id,bool auth){
      ++installs;return auth&&source.start(id);
    };
    p.originalReplyUidAuthenticated=false;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"no authenticated old reply");
    p=proof(cursor);p.originalReplyFullyConsumed=false;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"reply must be popped first");
    p=proof(cursor);p.originalHostReplyLaneInstalled=false;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"no Host original reply lane");
    p=proof(cursor);p.sameHostS3LedgerInstalled=false;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"no verified Host S3 registration");
    p=proof(cursor);p.officialDxvk261V2BoundToThisHostDevice=false;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"mismatched DXVK DLL must refuse");
    p=proof(cursor);p.originalFifoAtQuiescentBarrier=false;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"old Native FIFO not fenced");
    p=proof(cursor);p.agreed.hostCaps=0;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"only full M100 V1 triple cap");
    p=proof(cursor);p.actualHost.hostDeviceId=0;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"unknown Host device");
    p=proof(cursor);cursor.nextOrdinal++;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"old writer cursor changed");
    cursor.nextOrdinal=0;p=proof(cursor);p.originalHandshakeReplyUid=100;
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"handshake reply UID cannot be next");
    p=proof(cursor);
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),false,install),"must be original source Writer lock");
    check(installs==0 && gate.phase()==Phase::Off &&
          absent(source,101,m::Kind::VertexBuffer),
          "no Source cache/UID was created on failed arm");
    check(start(gate,source,cursor) &&
          gate.readyForDevice(identity().sourceDeviceIdentity) &&
          !gate.readyForDevice(0x5500),
          "exact authenticated original x86 device arm");
    check(!gate.armAfterOriginalHostConfirmation(p,identity(),
       cursor.callbacks(),true,install),"no double arm");
    check(!gate.noteOriginalCommand(identity().sourceDeviceIdentity,
        101,m::Kind::VertexBuffer,Event::Create,100,1,true),
        "first source UID must match exact first ordinal when contiguous");
    check(!gate.noteOriginalCommand(identity().sourceDeviceIdentity,
        101,m::Kind::VertexBuffer,Event::Create,99,0,true),
        "cannot reuse original handshake UID");
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
        101,m::Kind::VertexBuffer,Event::Create,100,0,true),
        "actual original source Command uid100 ordinal0");
    check(absent(source,101,m::Kind::VertexBuffer) &&
          gate.hasUnconfirmedControl(),"unconfirmed Create not fast-visible");
    check(!gate.stopPublication(true,&fakeSourceStop),"cannot disarm while original reply pending");
    // Original asynchronous Host may have published its 64B reply, but the
    // x86 Client must only apply after original waitForCommand UID match.
    const auto tok=token(m::Kind::VertexBuffer,7,3);
    const auto wire=genuineWire(100,0,101,m::Kind::VertexBuffer,
                               Event::Create,tok);
    check(gate.consumeOriginalReply(source,identity().sourceDeviceIdentity,
         100,0,&wire,sizeof(wire),true,true,&fakeRuntimePoison)==Reply::AppliedCreate,
         "old original Host Create ACK applied once");
    check(gate.consumeOriginalReply(source,identity().sourceDeviceIdentity,
         100,0,&wire,sizeof(wire),true,true,&fakeRuntimePoison)==Reply::RejectedNoPending,
         "duplicate original ACK cannot reapply token");
    m::ResourceToken found{};
    check(source.lookup(identity(),101,m::Kind::VertexBuffer,&found) &&
          std::memcmp(&found,&tok,sizeof(tok))==0,
          "real M-owned source receipts token now fast-visible");
    // Present resets Command::counter but NOT original global UID.
    // A later Create uid106/ordinal0 is valid, not a replay.
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
          103,m::Kind::Texture2D,Event::Create,106,0,true),
          "original UID-gap + new-frame ordinal0 allowed");
    auto tex=token(m::Kind::Texture2D,9,5);
    auto tw=genuineWire(106,0,103,m::Kind::Texture2D,
                        Event::Create,tex);
    check(gate.consumeOriginalReply(source,identity().sourceDeviceIdentity,
          106,0,&tw,sizeof(tw),true,true,&fakeRuntimePoison)==Reply::AppliedCreate,
          "actual second old reply UID gap independently matched");
    // A failed original Host Create returns old HRESULT only, not a
    // fabricated 64B token, and must let game wrappers run their cleanup.
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
          102,m::Kind::IndexBuffer,Event::Create,107,1,true),
          "third existing old command");
    check(gate.consumeOriginalReply(source,identity().sourceDeviceIdentity,
          107,-1,nullptr,0,true,true,&fakeRuntimePoison)==Reply::AuthenticFailedCreate &&
          absent(source,102,m::Kind::IndexBuffer) &&
          gate.phase()==Phase::Armed,
          "old HRESULT failed Create cannot invent a Host token");
    check(source.beginRetire(identity(),101,tok) &&
          absent(source,101,m::Kind::VertexBuffer),
          "retire must fence old source token before original Destroy");
    check(!gate.noteOriginalCommand(identity().sourceDeviceIdentity,
          101,m::Kind::VertexBuffer,Event::Retire,108,2,true,nullptr),
          "original Destroy requires pre-fenced same resource token");
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
          101,m::Kind::VertexBuffer,Event::Retire,108,2,true,&tok),
          "valid old Destroy token sourced from M Receipts");
    auto rw=genuineWire(108,2,101,m::Kind::VertexBuffer,Event::Retire,tok);
    check(gate.consumeOriginalReply(source,identity().sourceDeviceIdentity,
          108,0,&rw,sizeof(rw),true,true,&fakeRuntimePoison)==Reply::AppliedRetire &&
          absent(source,101,m::Kind::VertexBuffer),
          "Host S3 retired before original resource ID reused");
    check(source.beginRetire(identity(),103,tex) &&
          absent(source,103,m::Kind::Texture2D),
          "last texture source ID fenced before original Destroy");
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
          103,m::Kind::Texture2D,Event::Retire,109,3,true,&tex),
          "original texture Destroy before S3 Host retirement ACK");
    const auto tr=genuineWire(109,3,103,m::Kind::Texture2D,
                              Event::Retire,tex);
    check(gate.consumeOriginalReply(source,identity().sourceDeviceIdentity,
          109,0,&tr,sizeof(tr),true,true,&fakeRuntimePoison)==Reply::AppliedRetire &&
          absent(source,103,m::Kind::Texture2D),
          "all old Host resources retired before detach");
    check(gate.stopPublication(true,&fakeSourceStop),"old source stop before detach");
    check(!gate.completeDisarmAfterDrain(source,true,true,true,false,true,true,true,&fakeRuntimeDisarm),
          "outstanding Host S3 COM pins block source disarm");
    check(!gate.completeDisarmAfterDrain(source,true,true,true,true,true,true,false,&fakeRuntimeDisarm),
          "original Bridge_Response credit outstanding blocks disarm");
    cleanAfter(gate,source);
    NativeCursor next{};next.nextUid=110;next.nextOrdinal=0;
    auto newId=identity(3);auto newProof=proof(next,3);
    newProof.originalHandshakeReplyUid=109;
    check(gate.armAfterOriginalHostConfirmation(newProof,newId,
          next.callbacks(),true,
          [&](const ldb_m101_callsite::TrustedIdentity& id,bool ready){
            return ready&&source.start(id);
          }),"new epoch must require new authenticated Host handshake");
    check(absent(source,101,m::Kind::VertexBuffer,3) &&
          absent(source,103,m::Kind::Texture2D,3),
          "old generation/epoch resource never survives Reset");
    // Old returned reply from epoch2 may arrive after new arm; never use it.
    check(gate.noteOriginalCommand(newId.sourceDeviceIdentity,
          101,m::Kind::VertexBuffer,Event::Create,110,0,true),
          "epoch3 new original UID must be independently tracked");
    check(gate.consumeOriginalReply(source,newId.sourceDeviceIdentity,
          110,0,&wire,sizeof(wire),true,true,&fakeRuntimePoison)==Reply::RejectedPoisoned &&
          gate.phase()==Phase::Poisoned &&
          absent(source,101,m::Kind::VertexBuffer,3),
          "late old epoch2 wire cannot auto-enable epoch3");
    check(!gate.armAfterOriginalHostConfirmation(newProof,newId,
          next.callbacks(),true,install),"poisoned epoch blocks rearm");
    cleanAfter(gate,source); // only after old whole session/Reply lane drain
  }
  // Correct UID but wrong ordinal, wrong source ID or kind, missing
  // original authentication and timeout must not create new tokens.
  for(unsigned negative=0;negative<8;++negative){
    Gate gate{};Receipts cache{};NativeCursor cur{};
    check(start(gate,cache,cur),"negative fresh arm");
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
       101,m::Kind::VertexBuffer,Event::Create,100,0,true),
       "negative pending request");
    auto bad=genuineWire(100,0,101,m::Kind::VertexBuffer,
                          Event::Create,token(m::Kind::VertexBuffer,7,3));
    auto replyUid=100u;
    bool auth=true;
    int32_t hr=0;
    if(negative==0)bad.originalOrdinal=1;
    if(negative==1)bad.sourceId=102;
    if(negative==2)bad.token.kind=uint16_t(m::Kind::IndexBuffer);
    if(negative==3)replyUid=101;
    if(negative==4)auth=false;
    if(negative==5)hr=1; // S_FALSE, valid 64B Wire is ambiguous
    if(negative==6)hr=2; // positive non-S_OK status
    if(negative==7)hr=0x103; // positive waiting status
    check(gate.consumeOriginalReply(cache,identity().sourceDeviceIdentity,
         replyUid,hr,&bad,sizeof(bad),auth,true,&fakeRuntimePoison)==Reply::RejectedPoisoned &&
         gate.phase()==Phase::Poisoned &&
         absent(cache,101,m::Kind::VertexBuffer),
         "old UID/ordinal/source/kind/auth or positive non-S_OK always rejects");
    check(!gate.stopPublication(true,&fakeSourceStop),"cannot quiesce poisoned via false success");
    cleanAfter(gate,cache); // full old Host/Client drain is GIVEN in fixture
  }
  // A genuine S_OK Create followed by S_FALSE Retire with valid 64B
  // receipt must never un-fence the original retired source token.
  {
    Gate gate{};Receipts cache{};NativeCursor cur{};
    check(start(gate,cache,cur),"non-S_OK retired original source setup");
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
         101,m::Kind::VertexBuffer,Event::Create,100,0,true),
         "source Create prior to ambiguous Retire");
    const auto vb=token(m::Kind::VertexBuffer,7,3);
    const auto created=genuineWire(100,0,101,m::Kind::VertexBuffer,
                                  Event::Create,vb);
    check(gate.consumeOriginalReply(cache,identity().sourceDeviceIdentity,
         100,0,&created,sizeof(created),true,true,
         &fakeRuntimePoison)==Reply::AppliedCreate,
         "original S_OK Create registration");
    check(cache.beginRetire(identity(),101,vb),
          "original old source token fenced before Retire");
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
         101,m::Kind::VertexBuffer,Event::Retire,101,1,true,&vb),
         "old Retire command already assigned source UID");
    const auto retired=genuineWire(101,1,101,m::Kind::VertexBuffer,
                                  Event::Retire,vb);
    check(gate.consumeOriginalReply(cache,identity().sourceDeviceIdentity,
         101,1,&retired,sizeof(retired),true,true,
         &fakeRuntimePoison)==Reply::RejectedPoisoned &&
         gate.phase()==Phase::Poisoned &&
         absent(cache,101,m::Kind::VertexBuffer) &&
         gate.hasUnconfirmedControl(),
         "S_FALSE Retire cannot complete source lifetime or allow replay");
    cleanAfter(gate,cache); // drain is explicitly assumed in this fixture
  }
  // Timeout with an outstanding original Create requires entire old epoch
  // drain before clearing orphan pending and enabling next device.
  {
    Gate gate{};Receipts cache{};NativeCursor cur{};
    check(start(gate,cache,cur),"late original ACK test source arm");
    check(gate.noteOriginalCommand(identity().sourceDeviceIdentity,
          201,m::Kind::VertexBuffer,Event::Create,100,0,true),
          "old async Create pending");
    gate.poisonOnUnconfirmedOriginalReply(true,&fakeRuntimePoison);
    check(gate.phase()==Phase::Poisoned &&
          gate.hasUnconfirmedControl() &&
          !gate.completeDisarmAfterDrain(cache,true,true,true,true,true,true,false,&fakeRuntimeDisarm),
          "lost reply credit not proven drained: cannot silently clear");
    cleanAfter(gate,cache);
    check(!gate.hasUnconfirmedControl(),"drained orphan reply clears only on teardown");
  }
  // Another original x86 device stays LEGACY; it can never borrow the one
  // fast-armed session or transmit extra 32B UID witness on Create/Destroy.
  {
    Gate gate{};Receipts cache{};NativeCursor cur{};
    check(start(gate,cache,cur),"secondary device source session");
    check(!gate.noteOriginalCommand(0x7711,201,m::Kind::VertexBuffer,
         Event::Create,100,0,true) && !gate.hasUnconfirmedControl(),
         "second source device cannot pollute original command body");
    check(gate.stopPublication(true,&fakeSourceStop),"stop original source");
    cleanAfter(gate,cache);
  }
  check(fakeStops>=2 && fakeDisarms>=2 && fakePoisons>=7,
        "S2 Gate must drive ACTUAL runtime callbacks, not shadow status only");
  std::cout<<"M105_S2_ORIGINAL_CLIENT_ACTIVATION_PASS "
    "original_host_reply_uid=required exact_source_cursor=1 "
    "create_pending_not_visible=1 reply_delayed=1 uid_gaps=1 "
    "present_ordinal_reset=1 old_epoch_no_effect=1 "
    "negative_hresult_no_token=1 retire_before_destroy=1 "
    "original_reply_drain=required game_runtime=0\n";
  return 0;
 }catch(const std::exception& ex){
  std::cerr<<"M105_S2_ORIGINAL_CLIENT_ACTIVATION_FAIL "<<ex.what()<<"\n";
  return 1;
 }
}

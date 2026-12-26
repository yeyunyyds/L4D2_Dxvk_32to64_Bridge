// SPDX-License-Identifier: MIT
// M-only composed S2 Source -> S3 Host lifecycle order test, NOT an
// actual D3D9 game, native COM, 0xfffc physical FIFO or DXVK pixel test.
#include "../../../experiments/ipc-3.0/direct-span/m105_source_resource_receipts.h"
#include "../../../experiments/ipc-3.0/direct-span/m105_host_source_lifecycle_receipts.h"
#include "../../../experiments/ipc-3.0/direct-span/m105_original_reset_source_barrier.h"
#include "../../../experiments/ipc-3.0/direct-span/m105_original_reset_drain_protocol.h"
#include <array>
#include <cstdio>
#include <stdexcept>
namespace M=ldb_m105;
namespace S=ldb_m105_source;
namespace H=ldb_m105_host_lifecycle;
namespace R=ldb_m105_reset;
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using ldb_m101_callsite::TrustedIdentity;
static void ck(bool b,const char* msg){if(!b)throw std::runtime_error(msg);}
struct Obj{uint32_t refs=1;Kind kind=Kind::VertexBuffer;};
struct Fake{
  std::array<Obj,3> values{{{1,Kind::VertexBuffer},{1,Kind::IndexBuffer},
                             {1,Kind::Texture2D}}};
  std::array<Obj*,3> live{};
  uint32_t createReplies=0,retireCalls=0;
  bool failSecond=false;
};
static const M::DeviceKey Key{0x135724681234ULL,1,2,0x51525354ULL};
static const TrustedIdentity Source{Key.sessionNonce,42,1,2,true};
static bool add(void* v,const M::DeviceKey& d,const ResourceToken& t,void* raw){
  auto& f=*static_cast<Fake*>(v);
  if(d.deviceEpoch!=2||!t.slot||t.slot>3||t.generation!=1||
     !raw||f.live[t.slot-1])return false;
  auto* o=static_cast<Obj*>(raw);
  if(o!=&f.values[t.slot-1]||t.kind!=uint16_t(o->kind))return false;
  f.live[t.slot-1]=o;++o->refs;return true;
}
static bool retire(void* v,const M::DeviceKey& d,const ResourceToken& t){
  auto& f=*static_cast<Fake*>(v);
  if(d.deviceEpoch!=2||!t.slot||t.slot>3||!f.live[t.slot-1])return false;
  ++f.retireCalls;
  if(f.failSecond&&f.retireCalls==2)return false;
  auto* o=f.live[t.slot-1];f.live[t.slot-1]=nullptr;
  if(o->refs!=2)return false;
  --o->refs;return true;
}
static bool pin(void*,const M::DeviceKey&,const ResourceToken&,M::PinnedResource*){return false;}
static void release(void*,const M::DeviceKey&,M::PinnedResource*){}
static bool uid(void*,const M::DeviceKey&,uint64_t ordinal,uint32_t id){
  return id>=5&&id<=7&&ordinal==uint64_t(id-5);
}
static bool publish(void* v,const H::Receipt& r){
  auto& f=*static_cast<Fake*>(v);
  if(r.event!=H::Event::Created||r.originalUid<5||r.originalUid>7)
    return false;
  ++f.createReplies;return true;
}
static M::Negotiated full(){
  return {ldb_m100::Abi,0,M::FullV1Capabilities,M::FullV1Capabilities,
    M::FullV1Capabilities,M::CanonicalM100V1Fingerprint,true,true,true};
}
static void begin(Fake& f,H::Ledger<3>& ledger,S::Receipts<3>& source){
  M::ResourceApi api{&f,&add,&retire,&pin,&release,&uid};
  H::ReplyLane lane{&f,&publish};
  ck(ledger.install(Key,api,lane,full()),"original Host ledger install");
  ck(source.start(Source),"original source receipt identity");
  constexpr Kind types[3]={Kind::VertexBuffer,Kind::IndexBuffer,Kind::Texture2D};
  for(uint32_t i=0;i<3;++i){
    ck(ledger.created(Key,101+i,types[i],&f.values[i],i,5+i),
       "Host verified registration must precede original Create reply");
    ResourceToken token{};
    ck(ledger.current(Key,101+i,&token)&&
       source.confirmedCreate(Source,101+i,types[i],token,true),
       "Client token authority must derive exclusively from Host receipt");
  }
  ck(source.resetSnapshot().active==3&&!ledger.quiescent()&&
     f.createReplies==3,"three kinds truly registered, no stub quiescent");
}
static void positive(){
  Fake f{};
  H::Ledger<3> host{};S::Receipts<3> source{};
  begin(f,host,source);
  R::OriginalSourceWriterBarrier barrier{};
  ck(!source.quiescent()&&
     source.freezeForHostEpochRevocation(Source,true,true)&&
     barrier.seal(42,8,3,true,true,true)&&
     barrier.admitOriginalCommand(0xfffc,8,true,42),
     "one original 0xfffc only after S2 live token freeze");
  ResourceToken leaked{};
  ck(!source.lookup(Source,101,Kind::VertexBuffer,&leaked)&&source.resetFrozen(),
     "frozen source must reject old VB lookup");
  R::OriginalDrainOffer offer{};
  ck(R::makeOffer(Key,42,8,3,0x9aabbccd11223344ULL,
                   true,source.resetFrozen(),offer)&&
     R::validOffer(offer,8,42,Key),
     "72-byte original Reset offer exact old source and epoch");
  using Outcome=H::Ledger<3>::EpochRevocation;
  ck(host.revokeLiveForAuthenticatedReset(Key,false,true)==Outcome::Denied &&
     f.retireCalls==0,"unverified stop never retires Host COM owners");
  ck(host.revokeLiveForAuthenticatedReset(Key,true,true)==Outcome::AllRetired &&
     host.quiescent()&&f.retireCalls==3,
     "one-way Host registry revoke follows source freeze");
  for(const auto& o:f.values)ck(o.refs==1,"game original COM refs untouched");
  ck(f.createReplies==3,"no forged Destroy reply/UID during revoke");
  R::OriginalDrainAccept ack{};
  ck(R::makeAcceptAfterVerifiedHostDetach(
       offer,8,42,Key,true,host.quiescent(),ack),
     "test-only exact ACK shape after verified Host registry empty");
  uint32_t next=0;
  ck(!R::verifyAccept(offer,ack,9,true,Key,&next)&&!next,
     "foreign original Reply UID cannot release frozen old Source");
  ck(R::verifyAccept(offer,ack,8,true,Key,&next)&&next==3,
     "only matching old Host reply advances to backend-only phase");
  ck(barrier.completeAfterVerifiedAck(42,8,9,true,true,[&](){
      return source.acknowledgeHostEpochRevocation(Source,true,true);
    }) &&
     barrier.state()==R::OriginalSourceWriterBarrier::State::BackendResetOnly &&
     !barrier.admitTypedPublicationUnderWriterLock(),
     "ACK cannot open any other original Native/Typed/Direct writer");
  ck(barrier.admitOriginalCommand(0x30,9,true,42,0x30,0x31)&&
     !barrier.canCompleteAfterVerifiedBackendReset(42,9,10,false,true)&&
     barrier.canCompleteAfterVerifiedBackendReset(42,9,10,true,true),
     "only exact one backend Reset command + actual UID/S_OK may complete");
  ck(source.finishAfterBackendReset(Source,true,true)&&
     barrier.completeAfterVerifiedBackendReset(42,9,10,true,true)&&
     barrier.state()==R::OriginalSourceWriterBarrier::State::Open,
     "old live Source cleared BEFORE opening original publication gate");
  const TrustedIdentity newEpoch{Source.sessionNonce,42,1,3,true};
  ck(source.start(newEpoch)&&source.resetSnapshot().active==0,
     "fresh device epoch cannot inherit any old Source token");
}
static void negative(){
  Fake f{};f.failSecond=true;
  H::Ledger<3> host{};S::Receipts<3> source{};
  begin(f,host,source);
  R::OriginalSourceWriterBarrier barrier{};
  ck(source.freezeForHostEpochRevocation(Source,true,true)&&
     barrier.seal(42,8,3,true,true,true)&&
     barrier.admitOriginalCommand(0xfffc,8,true,42),
     "negative Source frozen before Host partial retire");
  using Outcome=H::Ledger<3>::EpochRevocation;
  ck(host.revokeLiveForAuthenticatedReset(Key,true,true)==Outcome::Indeterminate &&
     host.faulted()&&f.retireCalls==2,
     "second COM retirement failure is terminal/partially committed");
  ck(host.revokeLiveForAuthenticatedReset(Key,true,true)==Outcome::Denied,
     "partially revoked Host epoch cannot be retried");
  ck(!source.acknowledgeHostEpochRevocation(Source,false,true)&&
     !source.finishAfterBackendReset(Source,false,true),
     "no matched Host ACK or actual backend S_OK means no unfreeze");
  barrier.poison();
  ck(!barrier.admitTypedPublicationUnderWriterLock()&&source.resetFrozen(),
     "partial Host side effect forces permanent old writer quarantine");
  // Import S2's empty-Frozen reset regression: an empty table is
  // quiescent ONLY in Normal phase, never while an old Host ACK is pending.
  S::Receipts<3> emptyFrozen{};
  ck(emptyFrozen.start(Source) && emptyFrozen.quiescent(),
     "empty normal source may legally disarm under genuine ACK");
  ck(emptyFrozen.freezeForHostEpochRevocation(Source,true,true) &&
     emptyFrozen.resetFrozen() && !emptyFrozen.quiescent(),
     "even zero-live frozen Source cannot prematurely disarm");
  ck(emptyFrozen.acknowledgeHostEpochRevocation(Source,true,true) &&
     !emptyFrozen.quiescent(),
     "zero-live HostRevoked Source remains isolated until backend Reset");
  ck(emptyFrozen.finishAfterBackendReset(Source,true,true),
     "actual backend Reset success finally clears zero-live frozen table");
  S::Receipts<3> pending{};
  const ResourceToken t{1,1,2,uint16_t(Kind::VertexBuffer),0};
  ck(pending.start(Source)&&
     pending.confirmedCreate(Source,101,Kind::VertexBuffer,t,true)&&
     pending.beginRetire(Source,101,t)&&
     !pending.freezeForHostEpochRevocation(Source,true,true),
     "unconsumed original Retire tombstone blocks Reset entirely");
}
int main(){
  try{
    positive();negative();
    std::puts("M105_M_CROSSPHASE_LIVE_RESET_ORDER_PASS "
              "source_frozen=1 host_retire=1 same_uid_ack=1 backend_reset_only=1 "
              "partial_revoke_poisoned=1 pending_retire_denied=1 empty_frozen_denied=1 "
              "real_fifo_claim=0 native_com_claim=0 game_claim=0");
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M105_M_CROSSPHASE_LIVE_RESET_ORDER_FAIL %s\n",e.what());
    return 1;
  }
}

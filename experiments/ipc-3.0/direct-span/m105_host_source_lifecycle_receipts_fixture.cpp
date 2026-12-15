// SPDX-License-Identifier: MIT
#include "m105_host_source_lifecycle_receipts.h"
#include <cstdio>
#include <stdexcept>
#include <cstdint>
using namespace ldb_m105;
using namespace ldb_m100;
using namespace ldb_m105_host_lifecycle;
static void ck(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
struct State {
  DeviceKey key{};
  bool live=false;
  bool deliver=true;
  uint32_t creates=0;
  uint32_t retires=0;
  uint32_t replies=0;
  ResourceToken token{};
  Event last=Event::Created;
};
static bool reg(void* p,const DeviceKey& d,const ResourceToken& t,void* object){
  auto& s=*static_cast<State*>(p);
  if(d.hostDeviceId!=s.key.hostDeviceId || s.live || !object)return false;
  s.token=t;s.live=true;++s.creates;return true;
}
static bool retire(void* p,const DeviceKey& d,const ResourceToken& t){
  auto& s=*static_cast<State*>(p);
  if(d.hostDeviceId!=s.key.hostDeviceId || !s.live ||
     t.slot!=s.token.slot || t.generation!=s.token.generation)return false;
  s.live=false;++s.retires;return true;
}
static bool pin(void*,const DeviceKey&,const ResourceToken&,PinnedResource*){return false;}
static void unpin(void*,const DeviceKey&,PinnedResource*){}
static bool uid(void* p,const DeviceKey& d,uint64_t ordinal,uint32_t value) {
  auto& s=*static_cast<State*>(p);
  return d.hostDeviceId==s.key.hostDeviceId && ordinal==value;
}
static bool ack(void* p,const Receipt& r) {
  auto& s=*static_cast<State*>(p);
  if(!s.deliver)return false;
  if(r.device.hostDeviceId!=s.key.hostDeviceId ||
     r.originalUid!=r.originalOrdinal ||
     r.token.generation==0 || r.token.deviceEpoch!=s.key.deviceEpoch)return false;
  ++s.replies;s.last=r.event;return true;
}
int main(){
 try{
  DeviceKey d{0x12345678abcdef00ULL,1,3,0x54321};
  State st{};st.key=d;
  ResourceApi api{&st,&reg,&retire,&pin,&unpin,&uid};
  ReplyLane reply{&st,&ack};
  Negotiated n{Abi,0,SupportedCapabilities,SupportedCapabilities,
     SupportedCapabilities,CanonicalM100V1Fingerprint,true,true,true};
  Ledger<3> ledger;
  ck(!ledger.install(d,api,{},{n}),"missing original reply lane rejected");
  ck(ledger.install(d,api,reply,n),"bind source-locked original UID lane");
  ResourceToken out{};
  ck(!ledger.current(d,101,&out),"unregistered invisible");
  ck(!ledger.created(d,101,Kind::VertexBuffer,nullptr,1,1),
     "missing actual Host COM rejected");
  ck(!ledger.created(d,101,Kind::VertexBuffer,reinterpret_cast<void*>(uintptr_t(1)),1,2),
     "forged original UID rejected before S3");
  ck(ledger.created(d,101,Kind::VertexBuffer,reinterpret_cast<void*>(uintptr_t(1)),1,1),
     "original Create + S3 + authenticated source ACK");
  ck(ledger.current(d,101,&out)&&out.slot==1&&out.slot!=101&&out.generation==1,
     "source ID token only after ACK");
  ck(!ledger.created(d,101,Kind::VertexBuffer,reinterpret_cast<void*>(uintptr_t(1)),2,2),
     "live ID cannot be reused");
  ck(!ledger.retired(d,101,3,4),"retire requires actual original UID");
  ck(ledger.retired(d,101,3,3),"original Host S3 retired before old Release");
  ck(st.last==Event::Retired && !st.live &&
     !ledger.current(d,101,&out),"retired token invalid");
  ck(ledger.created(d,101,Kind::VertexBuffer,reinterpret_cast<void*>(uintptr_t(1)),4,4),
     "reuse with new Host-issued generation and ACK");
  ck(ledger.current(d,101,&out)&&out.generation==2,"generation advanced");
  ck(ledger.retired(d,101,5,5),"final retire");
  // Original source IDs are sparse, can be much larger than any S3 slot.
  // A second original handle MUST get its own bounded Host slot, and the
  // first handle's generation must survive its retired tombstone.
  constexpr uint32_t HugeOriginalId=0xf0000001u;
  ck(ledger.created(d,HugeOriginalId,Kind::Texture2D,
      reinterpret_cast<void*>(uintptr_t(1)),8,8),
      "large sparse original resource ID still maps to bounded Host slot");
  ck(ledger.current(d,HugeOriginalId,&out) &&
      out.slot==2 && out.slot!=HugeOriginalId &&
      out.generation==1,"Host slot not derived from client ID");
  ck(ledger.retired(d,HugeOriginalId,9,9),"retire sparse mapping");
  ck(ledger.created(d,101,Kind::VertexBuffer,
      reinterpret_cast<void*>(uintptr_t(1)),10,10),
      "reused old source ID requires persistent Host slot");
  ck(ledger.current(d,101,&out) && out.slot==1 && out.generation==3,
      "persistent slot generation cannot go backwards");
  ck(ledger.retired(d,101,11,11),"final source tombstone retire");
  // After bounded N=3 distinct IDs become retired, a fourth new source ID
  // MUST reuse one fully retired HOST slot, never an unretired or poisoned
  // slot, and always increment its high-water generation (no stale token).
  ck(ledger.created(d,99,Kind::VertexBuffer,
      reinterpret_cast<void*>(uintptr_t(1)),12,12),
      "third distinct source handle fills bounded S3 ledger");
  ck(ledger.current(d,99,&out)&&out.slot==3&&out.generation==1,
      "third Handle mapped into bounded Host slot3");
  ck(ledger.retired(d,99,13,13),"retire third handle");
  ck(ledger.created(d,0xe0000002u,Kind::IndexBuffer,
      reinterpret_cast<void*>(uintptr_t(1)),14,14),
      "fourth distinct handle reuses confirmed-retired Host slot");
  ck(ledger.current(d,0xe0000002u,&out)&&out.slot==1&&out.generation==4,
      "Host bounded slot must advance generation on different ID");
  ck(ledger.retired(d,0xe0000002u,15,15),"retire fourth source");
  ck(ledger.created(d,101,Kind::VertexBuffer,
      reinterpret_cast<void*>(uintptr_t(1)),16,16),
      "old original handle may return without stale token ABA");
  ck(ledger.current(d,101,&out) && out.slot==1&&out.generation==5,
      "recycled Host slot retains high-water across original IDs");
  ck(ledger.retired(d,101,17,17),"retire re-introduced old source");
  ck(ledger.clearAfterDrain(),"no active S3 refs, clear after original drain");
  ck(!ledger.current(d,101,&out),"no stale source lookup");
  Ledger<3> failed;
  ck(failed.install(d,api,reply,n),"new isolated ledger");
  st.deliver=false;
  ck(!failed.created(d,202,Kind::IndexBuffer,reinterpret_cast<void*>(uintptr_t(1)),6,6),
     "no ACK does not authorize fast path");
  ck(failed.faulted() && !st.live && !failed.ready(),
     "failed ACK rolls back Host S3 and poisons device");
  ck(!failed.created(d,202,Kind::IndexBuffer,reinterpret_cast<void*>(uintptr_t(1)),7,7),
     "ambiguous source ACK cannot resume or reuse");
  ck(!failed.clearAfterDrain(),"ambiguous source event stays fenced");
  std::puts("M105_HOST_LIFECYCLE_RECEIPTS_PASS original_uid=1 published_reply=1 s3_create_retire=1 host_slot_independent=1 large_client_id=1 gen_reuse=1 no_reply_poison=1");
  return 0;
 }catch(const std::exception& e) {
  std::fprintf(stderr,"M105_HOST_LIFECYCLE_RECEIPTS_FAIL %s\n",e.what());
  return 1;
 }
}

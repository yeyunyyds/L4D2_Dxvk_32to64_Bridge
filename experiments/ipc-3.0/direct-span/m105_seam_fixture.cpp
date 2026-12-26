// SPDX-License-Identifier: MIT
// M105 Native Host seam/identity/borrow: offline real C++17 x86/x64 adapter
// fixture. Consumer is explicitly a FAKE and makes no game/DXVK pixel claim.
#define main m100_preserved_fixture_main
#include "m100_fixture.cpp"
#undef main
#include "m105_integration_seam.h"
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace ldb_m105;

struct Fake {
  int dispatched=0;
  int decoded=0;
  int resolved=0;
  int released=0;
  int applied=0;
  int notify=0;
  int uidChecks=0;
  Delivery last=Delivery::StaleLease;
  uint64_t lastLease=0;
  bool rejectResources=false;
  bool rejectUid=false;
};

bool mockResolve(void* ctx,const DeviceKey& device,const ResourceToken& t,
                 PinnedResource* out) {
  auto& c=*static_cast<Fake*>(ctx);
  if(c.rejectResources || device.hostDeviceId!=0xaabbccdd ||
     t.deviceEpoch!=2 || t.reserved || t.slot<7 || t.slot>9 ||
     t.generation!=(t.slot==7?3u:t.slot==8?2u:5u) ||
     t.kind!=(t.slot==7?1u:t.slot==8?2u:3u))return false;
  ++c.resolved;
  out->hostLocalObject=reinterpret_cast<void*>(uintptr_t(t.slot+0x100));
  out->referenceCookie=t.slot+1000;
  out->hostDeviceId=device.hostDeviceId;
  return true;
}
void mockRelease(void* ctx,const DeviceKey& device,PinnedResource* p) {
  auto& c=*static_cast<Fake*>(ctx);
  assert(p->hostLocalObject && p->hostDeviceId==device.hostDeviceId);
  p->hostLocalObject=nullptr;++c.released;
}
bool mockUid(void* ctx,const DeviceKey& dev,uint64_t ordinal,uint32_t uid) {
  auto& c=*static_cast<Fake*>(ctx);++c.uidChecks;
  return !c.rejectUid && dev.hostDeviceId==0xaabbccdd &&
    ordinal>=1000 && ordinal<1006 && uid==500+uint32_t(ordinal-1000);
}
Delivery mockConsume(void* ctx,const DeviceKey& key,const uint8_t* bytes,
                     uint32_t length,const BlockHeader& h,const ResourceApi& api) {
  auto& c=*static_cast<Fake*>(ctx);++c.dispatched;
  // Only S1's actual DXVK can prove real Draw equivalence; fake verifies the
  // source-locked contract and explicitly counts one structural record decode.
  ldb_m100::DecodedBatch decoded{};
  const auto status=ldb_m100::decodeOnce(bytes,length,h,decoded);
  if(status!=Delivery::Accepted)return status;
  c.decoded+=int(decoded.count);
  PinnedResource refs[3]{};uint32_t refCount=0;
  // Complete preflight of all existing UID evidence & x64 resources first.
  for(uint32_t i=0;i<decoded.count;++i) {
    if(!api.verifyOriginalUid ||
       !api.verifyOriginalUid(api.context,key,h.firstSequence+i,decoded.records[i].uid)) {
      for(uint32_t n=0;n<refCount;++n)api.releasePin(api.context,key,&refs[n]);
      return Delivery::PreflightRejectedNoEffects;
    }
    if(i<3) {
      ResourceToken t{};
      std::memcpy(&t,decoded.records[i].payload,sizeof(t));
      if(!api.resolveAndPin ||
         !api.resolveAndPin(api.context,key,t,&refs[refCount])) {
        for(uint32_t n=0;n<refCount;++n)api.releasePin(api.context,key,&refs[n]);
        return Delivery::PreflightRejectedNoEffects;
      }
      ++refCount;
    }
  }
  // Apply exactly once after complete source/UID/resource validation.
  assert(decoded.count==6 && refCount==3);
  ++c.applied;
  for(uint32_t n=0;n<refCount;++n)api.releasePin(api.context,key,&refs[n]);
  return Delivery::Accepted;
}
void mockComplete(void* ctx,const OriginalPscsGrant& g,Delivery result) {
  auto& c=*static_cast<Fake*>(ctx);
  assert(g.slotIndex==11);++c.notify;c.last=result;c.lastLease=g.leaseId;
}
bool mockCas(SlotDescriptor& slot,SlotState before,SlotState after) {
  if(slot.state!=uint32_t(before))return false;
  slot.state=uint32_t(after);return true; // single-process test only
}
SlotState mockAcquire(const SlotDescriptor& slot){
  return SlotState(slot.state); // single-process test only
}
int main() {
  const auto immutable=make(); // exact same 304B byte source as M100 x86/x64
  std::vector<uint8_t> shared(8192,0);
  const uint32_t offset=128,capacity=4096;
  std::memcpy(shared.data()+offset,immutable.data(),immutable.size());
  BlockHeader h{};
  std::memcpy(&h,shared.data()+offset,sizeof(h));
  h.reservedCapacity=capacity;std::memcpy(shared.data()+offset,&h,sizeof(h));
  DeviceKey dev{h.sessionNonce,h.streamId,h.deviceEpoch,0xaabbccdd};
  OriginalPscsGrant g{};
  g.device=dev;g.slotIndex=11;g.leaseGeneration=23;
  g.offset=offset;g.capacity=capacity;g.leaseId=h.leaseId;
  g.blockSequence=h.blockSequence;g.firstSequence=h.firstSequence;
  g.recordCount=h.recordCount;g.committedBytes=uint32_t(immutable.size());
  OriginalQueueHead q{};q.device=dev;q.nextSequence=1000;
  q.nextBlockSequence=42;q.isHeadOfOrderedQueue=true;
  q.previousControlCompleted=true;
  constexpr uint64_t Source=ldb_m105::CanonicalM100V1Fingerprint;
  Negotiated n{};n.wireAbi=ldb_m100::Abi;
  n.clientCaps=FullV1Capabilities;n.hostCaps=FullV1Capabilities;
  n.receiverCaps=FullV1Capabilities;n.sourceFingerprint=Source;
  n.clientReady=n.hostReady=n.receiverReady=true;
  assert(v1Ready(n,Source));
  SlotDescriptor slot{};
  slot.state=uint32_t(SlotState::Published);
  slot.leaseGeneration=g.leaseGeneration;slot.offset=offset;
  slot.capacityBytes=capacity;slot.committedBytes=g.committedBytes;
  slot.ownerBlockSequence=g.blockSequence;
  Fake fake{};Receiver rec{};
  rec.context=&fake;rec.consumeBorrowed=mockConsume;
  rec.resources.context=&fake;rec.resources.resolveAndPin=mockResolve;
  rec.resources.releasePin=mockRelease;
  rec.resources.verifyOriginalUid=mockUid;
  OriginalCompletion notify{&fake,mockComplete};
  auto deliver=[&](){return deliverHead(shared.data(),shared.size(),slot,g,q,n,
                                        Source,rec,notify,mockAcquire,mockCas);};
  // All eight synchronous/control classes force the existing ordered fallback.
  assert(mayPublishV1(LogicalCallClass::KnownAsyncStateOrDraw,n,Source,true));
  for(uint8_t k=1;k<=7;++k)
    assert(!mayPublishV1(LogicalCallClass(k),n,Source,true));
  assert(!mayPublishV1(LogicalCallClass::KnownAsyncStateOrDraw,n,Source,false));
  n.receiverCaps=3;
  assert(!v1Ready(n,Source));
  assert(deliver()==Delivery::StaleLease);
  assert(slot.state==uint32_t(SlotState::Published)&&fake.dispatched==0);
  n.receiverCaps=7;
  q.device.hostDeviceId^=1;
  assert(deliver()==Delivery::StaleLease && fake.dispatched==0);
  q.device=dev;
  g.leaseGeneration++;assert(deliver()==Delivery::StaleLease);
  g.leaseGeneration--;
  g.leaseId++;assert(deliver()==Delivery::StaleLease);
  g.leaseId--;
  g.offset++;assert(deliver()==Delivery::StaleLease);
  g.offset--;
  q.nextSequence++;assert(deliver()==Delivery::StaleLease);
  q.nextSequence--;
  q.nextBlockSequence++;assert(deliver()==Delivery::StaleLease);
  q.nextBlockSequence--;
  q.previousControlCompleted=false;
  assert(deliver()==Delivery::StaleLease);q.previousControlCompleted=true;
  q.resetPending=true;assert(deliver()==Delivery::StaleLease);
  q.resetPending=false;
  assert(fake.notify==0 && fake.applied==0);
  assert(deliver()==Delivery::Accepted);
  assert(fake.dispatched==1 && fake.decoded==6 && fake.resolved==3 &&
         fake.released==3 && fake.uidChecks==6 && fake.applied==1 &&
         fake.notify==1 && fake.last==Delivery::Accepted &&
         fake.lastLease==h.leaseId &&
         slot.state==uint32_t(SlotState::Completed));
  // A duplicate/late dispatch cannot execute or ACK the same lease.
  assert(deliver()==Delivery::StaleLease);
  assert(fake.dispatched==1 && fake.applied==1 && fake.notify==1);
  // M100 cannot replay after receiver rejects a malformed LAST command:
  // a *rehashed* bad tail passes Host block-envelope but not S1 preflight.
  slot.state=uint32_t(SlotState::Published);
  shared[offset+300]=0;
  const uint32_t forged=ldb_m100::fnv1a(shared.data()+offset+80,224);
  std::memcpy(shared.data()+offset+72,&forged,sizeof(forged));
  assert(deliver()==Delivery::PreflightRejectedNoEffects);
  assert(fake.notify==2 && fake.last==Delivery::PreflightRejectedNoEffects);
  assert(fake.applied==1 && slot.state==uint32_t(SlotState::Poisoned));
  // Original slot can only be reused AFTER the allocator authorizes a new
  // generation+lease+sequence. Never re-arm the same poisoned grant.
  std::printf("M105_HOST_SEAM_PASS bytes=304 records=6 resolved=%d released=%d "
              "dispatched=%d acknowledgments=%d host_record_scan=0 "
              "host_snapshots=0 host_scalar_replay=0\n",
              fake.resolved,fake.released,fake.dispatched,fake.notify);
}

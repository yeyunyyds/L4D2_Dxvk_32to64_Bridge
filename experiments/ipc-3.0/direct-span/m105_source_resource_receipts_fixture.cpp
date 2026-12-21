// SPDX-License-Identifier: MIT
#include "m105_source_resource_receipts.h"
#include <stdexcept>
#include <cstdio>
using namespace ldb_m100;
using namespace ldb_m101_callsite;
using namespace ldb_m105_source;
static void ck(bool x,const char* msg){if(!x)throw std::runtime_error(msg);}
int main(){
 try{
  Receipts<3> r;
  const TrustedIdentity id{0xa1a2a3a4a5a6a7a8ULL,0x3456,1,2,true};
  const ResourceToken vb{7,3,2,uint16_t(Kind::VertexBuffer),0};
  const ResourceToken ib{8,2,2,uint16_t(Kind::IndexBuffer),0};
  const ResourceToken tex{9,5,2,uint16_t(Kind::Texture2D),0};
  ResourceToken got{};
  ck(!r.confirmedCreate(id,101,Kind::VertexBuffer,vb,true),"must start");
  ck(r.start(id),"start");
  ck(!r.confirmedCreate(id,101,Kind::VertexBuffer,vb,false),"no unconfirmed Host register");
  ck(!r.lookup(id,101,Kind::VertexBuffer,&got),"unconfirmed invisible");
  ck(r.confirmedCreate(id,101,Kind::VertexBuffer,vb,true),"confirmed VB");
  ck(!r.confirmedCreate(id,101,Kind::VertexBuffer,vb,true),"no duplicate ID");
  ck(!r.confirmedCreate(id,201,Kind::VertexBuffer,vb,true),"no duplicate token");
  ck(r.confirmedCreate(id,102,Kind::IndexBuffer,ib,true),"confirmed IB");
  ck(r.confirmedCreate(id,103,Kind::Texture2D,tex,true),"confirmed tex");
  ck(!r.confirmedCreate(id,104,Kind::Texture2D,{10,6,2,uint16_t(Kind::Texture2D),0},true),"full table");
  const ResourceAuthority a{&r,Receipts<3>::resolveExisting};
  Call c{};c.kind=CallKind::SetStreamSource;c.originalResourceId=101;c.strideBytes=32;
  Prepared p{};
  ck(prepare(c,id,a,p)==Result::FastEligible,"real typed mapper joined");
  ck(!r.lookup(id,101,Kind::IndexBuffer,&got),"kind");
  auto wrong=id;wrong.sessionNonce++;
  ck(!r.lookup(wrong,101,Kind::VertexBuffer,&got),"session");
  wrong=id;wrong.deviceEpoch++;
  ck(!r.lookup(wrong,101,Kind::VertexBuffer,&got),"epoch");
  wrong=id;wrong.sourceDeviceIdentity++;
  ck(!r.lookup(wrong,101,Kind::VertexBuffer,&got),"device");
  auto stale=vb;stale.generation++;
  ck(!r.beginRetire(id,101,stale),"wrong generation cannot start retire");
  ck(r.beginRetire(id,101,vb),"source immediately fences release");
  ck(prepare(c,id,a,p)==Result::LegacyBeforePublish,"no draw after source Destroy");
  ck(!r.confirmedRetire(id,101,vb,false),"no unconfirmed Host retire");
  ck(!r.confirmedCreate(id,101,Kind::VertexBuffer,
       {7,4,2,uint16_t(Kind::VertexBuffer),0},true),
       "same source and slot fenced until ordered Host ACK");
  ck(!r.confirmedCreate(id,104,Kind::VertexBuffer,
       {7,4,2,uint16_t(Kind::VertexBuffer),0},true),
       "different source cannot recycle retiring Host slot");
  ck(!r.confirmedRetire(id,101,stale,true),"wrong-generation retire");
  ck(r.confirmedRetire(id,101,vb,true),"ordered confirmed retire");
  ck(prepare(c,id,a,p)==Result::LegacyBeforePublish,"retired blocked");
  ck(!r.confirmedCreate(id,101,Kind::VertexBuffer,vb,false),"reuse needs Host receipt");
  const ResourceToken newvb{7,4,2,uint16_t(Kind::VertexBuffer),0};
  ck(r.confirmedCreate(id,101,Kind::VertexBuffer,newvb,true),"reused ID new generation");
  ck(r.lookup(id,101,Kind::VertexBuffer,&got)&&got.generation==4,"new generation");
  // Source-side Reset authority quarantine, preserving game COM ownership.
  Receipts<3> live{};
  ck(live.start(id),"live session start");
  ck(live.confirmedCreate(id,101,Kind::VertexBuffer,vb,true),"live VB");
  ck(live.confirmedCreate(id,102,Kind::IndexBuffer,ib,true),"live IB");
  ck(live.confirmedCreate(id,103,Kind::Texture2D,tex,true),"live tex");
  ck(live.resetSnapshot().active==3 && !live.quiescent(),
     "live registration blocks legacy empty-only gate");
  ck(!live.freezeForHostEpochRevocation(id,false,true),"writer lock required");
  ck(!live.freezeForHostEpochRevocation(id,true,false),"all four publishers stop");
  ck(live.freezeForHostEpochRevocation(id,true,true),"freeze live resources");
  ck(live.resetFrozen() && live.resetSnapshot().active==3,
     "freeze does not release game-held resources");
  ck(!live.lookup(id,101,Kind::VertexBuffer,&got),"no stale VB lookup");
  live.reset();
  ck(live.resetFrozen() && live.resetSnapshot().active==3,
     "legacy reset cannot bypass quarantine");
  ck(!live.confirmedCreate(id,105,Kind::VertexBuffer,
       {11,7,2,uint16_t(Kind::VertexBuffer),0},true),"no late create");
  ck(!live.beginRetire(id,101,vb),"no late retire mutation");
  auto wrongResetId=id;wrongResetId.deviceEpoch++;
  ck(!live.acknowledgeHostEpochRevocation(wrongResetId,true,true),
     "wrong epoch ACK cannot revoke");
  ck(!live.acknowledgeHostEpochRevocation(id,false,true),
     "copied or unauthenticated Host ACK cannot revoke");
  ck(live.acknowledgeHostEpochRevocation(id,true,true),
     "only authentic Host revocation transitions");
  ck(!live.finishAfterBackendReset(id,false,true),
     "failed backend Reset never revives tokens");
  ck(live.resetFrozen() && !live.lookup(id,101,Kind::VertexBuffer,&got),
     "failed backend stays quarantined");
  ck(live.finishAfterBackendReset(id,true,true),
     "real backend success retires old authority");
  ck(live.start({id.sessionNonce,id.sourceDeviceIdentity,1,3,true}),
     "only new epoch may start after backend success");
  ck(!live.lookup({id.sessionNonce,id.sourceDeviceIdentity,1,3,true},
       101,Kind::VertexBuffer,&got),"old token absent in new epoch");
  Receipts<2> pending{};
  ck(pending.start(id) && pending.confirmedCreate(id,201,Kind::VertexBuffer,vb,true),
     "pending receipt setup");
  ck(pending.beginRetire(id,201,vb),"pending retire setup");
  ck(!pending.freezeForHostEpochRevocation(id,true,true),
     "outstanding retire tombstone remains hard barrier");
  ck(pending.confirmedRetire(id,201,vb,true) &&
     pending.freezeForHostEpochRevocation(id,true,true),
     "only ordered confirmed retire allows freeze");
  ck(!pending.quiescent(),
     "empty but frozen source must not pass legacy disarm quiescence");
  pending.reset();
  ck(pending.resetFrozen() && !pending.quiescent(),
     "legacy reset cannot reopen empty frozen source");
  ck(!pending.start(id),
     "cannot restart old epoch until authenticated backend reset");
  r.reset();
  ck(!r.lookup(id,101,Kind::VertexBuffer,&got),"reset invalidates all");
  const auto next=TrustedIdentity{id.sessionNonce+1,id.sourceDeviceIdentity,1,3,true};
  ck(r.start(next),"fresh session");
  ck(!r.lookup(next,101,Kind::VertexBuffer,&got),"old tokens absent");
  ck(!r.confirmedCreate(next,101,Kind::VertexBuffer,newvb,true),"stale epoch rejected");
  std::puts("M105_SOURCE_RESOURCE_RECEIPTS_PASS original_host_ack=1 typed_mapper=1 retire_reset=1 pre_ack_fence=1 live_authority_quarantine=1 pending_retire_block=1 fail_closed=1");
  return 0;
 }catch(const std::exception& e){std::fprintf(stderr,"M105_SOURCE_RESOURCE_RECEIPTS_FAIL %s\n",e.what());return 1;}
}

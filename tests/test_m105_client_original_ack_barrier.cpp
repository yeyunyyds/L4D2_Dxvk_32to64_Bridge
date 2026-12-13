// SPDX-License-Identifier: MIT
// S2 portable Client M105 original queue/receipt edge cases.
// NO game Source/Host activation, GPU, fake new IPC channel, or MUP2.
#include "../experiments/ipc-3.0/direct-span/m105_client_original_ack_barrier.h"
#include "../experiments/ipc-3.0/direct-span/m105_original_lifecycle_reply_wire.h"
#include <cstdio>
#include <stdexcept>
#include <cstdint>
namespace P=ldb_m105_create_device;
namespace B=ldb_m105_client_barrier;
namespace S=ldb_m105_source;
namespace L=ldb_m105_lifecycle_wire;
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using ldb_m105::DeviceKey;
using ldb_m105::Negotiated;
static void ck(bool a,const char* detail) {
 if(!a)throw std::runtime_error(detail);
}
int main(){
 try{
  constexpr uint32_t Dev=0xf0000001u,Stream=3,Epoch=2;
  P::OriginalOffer o{};
  ck(P::makeOffer(Dev,11,100,0x76543211223344ULL,
                 Stream,Epoch,true,o),
     "authentic original Writer UID11 ordinal100 CreateDevice source offer");
  const DeviceKey key{0x12345678,Stream,Epoch,0x887766};
  const Negotiated full{ldb_m100::Abi,0,
      ldb_m100::SupportedCapabilities,ldb_m100::SupportedCapabilities,
      ldb_m100::SupportedCapabilities,
      ldb_m105::CanonicalM100V1Fingerprint,true,true,true};
  P::OriginalAccept accept{};
  ck(P::makeAccept(o,11,Dev,key,full,true,true,accept),
     "actual Host-independent positive same original offer");
  // No confirmation: even self-consistent response bytes do not arm source.
  B::OriginalAckGate missing{};
  ck(missing.begin(o,true,true),"start one pending offer");
  ck(!missing.legacyAllowed() && !missing.sourceMaySubmitM100(),
     "pending ACK forbids legacy replay and any MUP1 emission");
  ck(!missing.begin(o,true,true),"second pending CreateDevice offer denied");
  ldb_m101_callsite::TrustedIdentity id{};
  ck(!missing.commitOriginalSourceFrontier(
      21,3,21,3,true,true,&id) && !id.sessionNonce,
      "valid next cursor before Host ACK never arms");
  missing.onReplyTimeoutOrLostHost();
  ck(missing.phase()==B::Phase::Poisoned &&
     !missing.legacyAllowed() && !missing.sourceMaySubmitM100() &&
     !missing.onOriginalReply(11,true,0,&accept),
     "timeout plus delayed real Host ACK NEVER resurrects fastpath");
  ck(!missing.clearOnlyAfterOriginalDrain(3,true,false,true),
     "cannot reuse source while original UploadPool loans outstanding");
  ck(!missing.clearOnlyAfterOriginalDrain(3,true,true,false),
     "Host S3 old epoch and pending COM Release must be proven drained");
  ck(missing.clearOnlyAfterOriginalDrain(3,true,true,true),
     "three-sided old epoch drain can allow future new epoch only");
  ck(!missing.begin(o,true,true),
     "old epoch offer cannot be resurrected after Reset");
  // Explicit Host S_FALSE is the only safe prepublication legacy route.
  B::OriginalAckGate declined{};
  ck(declined.begin(o,true,true),"Host decline setup");
  ck(!declined.onOriginalReply(12,true,1) &&
     declined.phase()==B::Phase::Poisoned &&
     !declined.legacyAllowed(),
     "S_FALSE with foreign original UID fails closed");
  B::OriginalAckGate ambiguousDecline{};
  ck(ambiguousDecline.begin(o,true,true) &&
     !ambiguousDecline.onOriginalReply(11,true,1,&accept) &&
     ambiguousDecline.phase()==B::Phase::Poisoned &&
     !ambiguousDecline.legacyAllowed(),
     "S_FALSE plus a positive Host accept payload is ambiguous and fatal");
  B::OriginalAckGate legitimateDecline{};
  ck(legitimateDecline.begin(o,true,true) &&
     legitimateDecline.onOriginalReply(11,true,1) &&
     legitimateDecline.legacyAllowed() &&
     !legitimateDecline.sourceMaySubmitM100(),
     "only original FIFO UID-confirmed S_FALSE permits legacy");
  ck(!legitimateDecline.onOriginalReply(11,true,0,&accept),
     "late positive ACK cannot override prior Host decline");
  // Successful reply is not yet permission to write MUP1: independent
  // source next UID+ordinal must match Host-authenticated cursor under
  // same original writer mutex, even when UID gaps / Present ordinal0.
  B::OriginalAckGate positive{};
  ck(positive.begin(o,true,true) &&
     positive.onOriginalReply(11,true,0,&accept),
     "authenticated Host CreateDevice reply accepted");
  ck(positive.phase()==B::Phase::ReplyVerified &&
     !positive.sourceMaySubmitM100() &&
     !positive.legacyAllowed(),
     "verified ACK alone cannot arm original Client");
  ck(!positive.commitOriginalSourceFrontier(
       21,0,21,0,false,true,&id),
     "original source cursor must be read under original Writer mutex");
  ck(!positive.commitOriginalSourceFrontier(
       21,0,21,0,true,false,&id),
     "old ordered-control commands must be drained before MUP1");
  ck(positive.commitOriginalSourceFrontier(
      21,0,21,0,true,true,&id) &&
      positive.sourceMaySubmitM100() &&
      id.sessionNonce==key.sessionNonce &&
      id.sourceDeviceIdentity==Dev &&
      id.streamId==Stream && id.deviceEpoch==Epoch,
      "independent UID gap 11->21 and Present ordinal0 valid only after both proofs");
  ck(!positive.legacyAllowed(),"armed Client cannot replay legacy after publish");
  // Actual resource 64-byte receipt table: uncertain / wrong request UID
  // cannot introduce a token, and old receipt cannot revive it after Reset.
  S::Receipts<3> receipts{};
  ck(receipts.start(id),"real original Client receipt table starts after ACK");
  const ResourceToken t{7,2,Epoch,uint16_t(Kind::VertexBuffer),0};
  const ldb_m105_host_lifecycle::Receipt r{
      key,0xabbccd,25,0,t,ldb_m105_host_lifecycle::Event::Created};
  L::Wire wire{};
  ck(L::encode(r,&wire),"actual 64-byte S3 resource receipt");
  ResourceToken lookup{};
  ck(!L::applyAuthenticated(receipts,id,&wire,sizeof(wire),25,0,false) &&
     !receipts.lookup(id,r.sourceId,Kind::VertexBuffer,&lookup),
     "valid-looking token before original authenticated reply invisible");
  ck(!L::applyAuthenticated(receipts,id,&wire,sizeof(wire),24,0,true) &&
     !L::applyAuthenticated(receipts,id,&wire,sizeof(wire),25,1,true) &&
     !receipts.lookup(id,r.sourceId,Kind::VertexBuffer,&lookup),
     "UID gaps and per-frame ordinal0 cannot be guessed for token");
  ck(L::applyAuthenticated(receipts,id,&wire,sizeof(wire),25,0,true) &&
     receipts.lookup(id,r.sourceId,Kind::VertexBuffer,&lookup) &&
     lookup.slot==7 && lookup.generation==2,
     "Host-ACKed source receipt alone makes correct slot visible");
  ck(receipts.beginRetire(id,r.sourceId,t) &&
     !receipts.lookup(id,r.sourceId,Kind::VertexBuffer,&lookup),
     "Destroy fences original token before Host confirms retire");
  const ldb_m105_host_lifecycle::Receipt retired{
      key,r.sourceId,26,1,t,ldb_m105_host_lifecycle::Event::Retired};
  L::Wire retireWire{};
  ck(L::encode(retired,&retireWire),"authentic Retire ACK wire");
  ck(!L::applyAuthenticated(receipts,id,&retireWire,sizeof(retireWire),
                             26,1,false),
     "unconfirmed Host retire cannot un-fence original source object");
  ck(L::applyAuthenticated(receipts,id,&retireWire,sizeof(retireWire),
                            26,1,true),
     "old Host true Retire ACK removes tombstone only when authenticated");
  receipts.reset();
  auto newId=id;newId.deviceEpoch=3;
  ck(receipts.start(newId),"new original Source epoch after actual drain");
  ck(!L::applyAuthenticated(receipts,newId,&wire,sizeof(wire),25,0,true) &&
     !receipts.lookup(newId,r.sourceId,Kind::VertexBuffer,&lookup),
     "old epoch Create ACK cannot resurrect token in new epoch");
  // Replay of prior successful CreateDevice ACK across epoch or UID
  // transition fails even if its original Host payload is byte-identical.
  P::OriginalOffer epoch3{};
  ck(P::makeOffer(Dev,32,0,0x998877,Stream,3,true,epoch3),
     "fresh original UID32 ordinal0 epoch3 after Present/Reset");
  B::OriginalAckGate fresh{};
  ck(fresh.begin(epoch3,true,true) &&
     !fresh.onOriginalReply(32,true,0,&accept) &&
     fresh.phase()==B::Phase::Poisoned &&
     !fresh.sourceMaySubmitM100(),
     "stale old-epoch Host success ACK cannot activate new DeviceKey");
  P::OriginalAccept accept3{};
  const DeviceKey key3{0x99882211,Stream,3,0x772244};
  ck(P::makeAccept(epoch3,32,Dev,key3,full,true,true,accept3),
     "new epoch Host must independently offer new session/identity");
  B::OriginalAckGate newGood{};
  ck(newGood.begin(epoch3,true,true) &&
     newGood.onOriginalReply(32,true,0,&accept3) &&
     newGood.commitOriginalSourceFrontier(
        39,0,39,0,true,true,&id) &&
     id.deviceEpoch==3 && id.sessionNonce==key3.sessionNonce,
     "new session after UID gap and ordinal reset works with fresh ACK");
  // A mismatched source/Host UID frontier poisons, never 'fixes' UID by
  // subtracting 1 or guessing an ordinal increment.
  B::OriginalAckGate mismatch{};
  ck(mismatch.begin(epoch3,true,true) &&
     mismatch.onOriginalReply(32,true,0,&accept3) &&
     !mismatch.commitOriginalSourceFrontier(
        39,0,38,0,true,true,&id) &&
     mismatch.phase()==B::Phase::Poisoned &&
     !mismatch.sourceMaySubmitM100(),
     "Host source-frontier drift detected before MUP1");
  std::puts("S2_M105_CLIENT_ORIGINAL_ACK_BARRIER_PASS"
            " unconfirmed=1 delayed=1 uid_gaps=1 present_ordinal_reset=1"
            " sfalse_original_uid=1 receipt64=1 pre_destroy_fence=1"
            " stale_epoch_ack=1 reset_drain=1 frontier_fail_closed=1"
            " no_game_arm=1");
  return 0;
 }catch(const std::exception& e) {
  std::fprintf(stderr,"S2_M105_CLIENT_ORIGINAL_ACK_BARRIER_FAIL %s\n",e.what());
  return 1;
 }
}

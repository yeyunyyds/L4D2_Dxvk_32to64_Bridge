// SPDX-License-Identifier: MIT
// Source-neutral metadata transfer proof; no real COM/IPC/Reset/ACK invoked.
#include "../../experiments/ipc-3.0/direct-span/s1_m105_real_host_implicit_reset_trace.h"
#include "../../experiments/ipc-3.0/direct-span/m105_m_postreset_rearm_gate.h"
#include <cstdio>
#include <cstdlib>
using namespace s1_m105_actual_implicit;
using namespace ldb_m105_postreset;
using R=ShadowTransferResult;
static void require(bool ok,const char* msg){
  if(!ok){std::fprintf(stderr,"shadow transfer failure: %s\n",msg);std::abort();}
}
struct Fixture {
  ActualHostReaderTrace t;
  HostRearmGate gate;
  ShadowTransferProof<Key> p;
  Fixture(bool all=true,bool attested=true) {
    p.oldKey={7,2,1,100,200};p.nextKey={7,2,2,101,201};
    p.oldDrainUid=50;p.offerUid=70;p.oldDrainOrdinal=100;p.offerOrdinal=120;
    p.offerChallenge=12345;p.authenticatedOldDrain=true;
    p.authenticatedOriginalNewOffer=true;p.oldComAndLoansRetired=true;
    p.realBackendSOk=true;p.newS3AndDxvkAttached=true;
    // Reused sparse handles are intentional, but old refs have retired.
    p.currentOwnedMaps={{{71,Kind::ImplicitChain,0x1111,60},
                         {81,Kind::Backbuffer,0x2222,61},
                         {82,Kind::AutoDepth,0x3333,62}}};
    require(t.onOriginalChainLinked(7,71),"old chain");
    require(t.onOriginalBackbufferLinked(7,81),"old bb");
    require(t.onOriginalDepthLinked(7,82),"old depth");
    t.onRealSurfaceReleased(81,true,true);t.onRealSurfaceReleased(82,true,true);
    t.onRealChainReleased(71,true,true);
    require(gate.initialInstalled(p.oldKey),"old gate");
    require(gate.onRealHostOldEpochDetached(p.oldKey,2,true,true),"drain gate");
    t.noteRealBackendResetResult(7,true);
    require(gate.onBackendResetReturned(7,true),"backend gate");
    require(gate.onRealNewImplicitLinks(7,true,true,true),"link gate");
    if(attested){
      require(t.onOriginalAttestedShadowLink(7,p.currentOwnedMaps[0]),"chain identity");
      require(t.onOriginalAttestedShadowLink(7,p.currentOwnedMaps[1]),"bb identity");
      if(all)require(t.onOriginalAttestedShadowLink(7,p.currentOwnedMaps[2]),"depth identity");
    } else {
      require(t.onOriginalChainLinked(7,71),"bare chain");
      require(t.onOriginalBackbufferLinked(7,81),"bare bb");
      if(all)require(t.onOriginalDepthLinked(7,82),"bare depth");
    }
  }
  void reject(R expected){
    const auto count=t.originalLinks();
    require(t.promoteAttestedShadow(p,gate)==expected,"typed rejection");
    require(t.originalLinks()==count && t.actualOwnedReleases()==3 &&
            t.inspectSealedOldEpoch(7).epoch==1 &&
            t.inspectSealedOldEpoch(7).state==State::AllObservedOldReferencesRetired &&
            !t.permitsOriginalGameReset(),"no partial publication or ownership loss");
  }
};
int main(){
  {
    Fixture f;
    std::array<ShadowLinkIdentity,3> sameFifoShadow{};
    require(f.t.copyUnverifiedAttestedLinksForSameOriginalOffer(sameFifoShadow),
            "unverified three-Link same original FIFO identity snapshot");
    require(sameFifoShadow[0].originalFifoUid==60 &&
            sameFifoShadow[1].originalFifoUid==61 &&
            sameFifoShadow[2].originalFifoUid==62 &&
            sameFifoShadow[0].originalComIdentity==0x1111 &&
            sameFifoShadow[1].originalComIdentity==0x2222 &&
            sameFifoShadow[2].originalComIdentity==0x3333,
            "exact three borrowed source Link identities");
    require(!f.t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
            "old bool API still refuses live shadow");
    require(f.t.promoteAttestedShadow(f.p,f.gate)==R::Promoted,"new attested transfer");
    require(!f.t.copyUnverifiedAttestedLinksForSameOriginalOffer(sameFifoShadow),
            "cannot snapshot after acknowledged metadata promotion");
    const auto x=f.t.inspect(7);
    require(x.epoch==2 && x.state==State::LiveOldImplicitReferences &&
            x.liveChain==1 && x.liveBackbuffer==1 && x.liveDepth==1 &&
            x.allObservedReferences==3 && f.t.originalLinks()==6 &&
            f.t.actualOwnedReleases()==3,"all owned refs remain live");
    require(f.gate.phase()==Phase::ImplicitReady,"no Host gate or ACK publication");
    require(f.t.promoteAttestedShadow(f.p,f.gate)==R::NoPendingBackend,"no replay");
    f.t.onRealChainReleased(71,true,true);
    require(f.t.inspect(7).liveChain==0 && f.t.inspect(7).allObservedReferences==2,
            "post-transfer original chain Release tracked independently");
    f.t.onRealSurfaceReleased(81,true,true);f.t.onRealSurfaceReleased(82,true,true);
    require(f.t.inspect(7).state==State::AllObservedOldReferencesRetired &&
            f.t.actualOwnedReleases()==6,"post-transfer releases exactly once");
  }
  {Fixture f;f.p.nextKey.epoch=3;f.reject(R::WrongEpochOrSource);}
  {Fixture f;f.p.oldKey.epoch=2;f.reject(R::WrongEpochOrSource);}
  {Fixture f;f.p.nextKey.source=8;f.reject(R::WrongEpochOrSource);}
  {Fixture f;f.p.nextKey.stream=3;f.reject(R::WrongEpochOrSource);}
  {Fixture f;f.p.nextKey.sessionNonce=f.p.oldKey.sessionNonce;f.reject(R::WrongEpochOrSource);}
  {Fixture f;f.p.nextKey.hostDeviceId=f.p.oldKey.hostDeviceId;f.reject(R::WrongEpochOrSource);}
  {Fixture f;f.p.authenticatedOriginalNewOffer=false;f.reject(R::OfferNotAttested);}
  {Fixture f;f.p.authenticatedOldDrain=false;f.reject(R::OfferNotAttested);}
  {Fixture f;f.p.oldComAndLoansRetired=false;f.reject(R::OfferNotAttested);}
  {Fixture f;f.p.realBackendSOk=false;f.reject(R::OfferNotAttested);}
  {Fixture f;f.p.newS3AndDxvkAttached=false;f.reject(R::OfferNotAttested);}
  {Fixture f;f.p.offerChallenge=0;f.reject(R::OfferNotAttested);}
  {Fixture f;f.p.offerUid=f.p.oldDrainUid;f.reject(R::OfferNotAttested);}
  { // Real Command::get_counter is frame-local. Even a Present reset
    // between the old 0xfffc and new 0xfffd cannot invalidate true UID order.
    Fixture f;f.p.oldDrainOrdinal=111;f.p.offerOrdinal=0;
    require(f.t.promoteAttestedShadow(f.p,f.gate)==R::Promoted,
            "frame-local original ordinal reset is legal");
  }
  {Fixture f;f.p.offerUid=62;f.reject(R::IdentityMismatch);}
  {Fixture f;f.p.oldDrainUid=60;f.reject(R::IdentityMismatch);}
  {Fixture f;f.p.oldDrainUid=71;f.reject(R::OfferNotAttested);}
  {Fixture f;f.p.currentOwnedMaps[0].originalComIdentity=0x4444;f.reject(R::IdentityMismatch);}
  {Fixture f;f.p.currentOwnedMaps[1]=f.p.currentOwnedMaps[0];f.reject(R::IdentityMismatch);}
  {Fixture f;f.p.currentOwnedMaps[2].originalFifoUid=63;f.reject(R::IdentityMismatch);}
  {Fixture f(false);f.reject(R::PartialOrDuplicateShadow);}
  {Fixture f(true,false);f.reject(R::IdentityMismatch);}
  {Fixture f;require(!f.t.onOriginalAttestedShadowLink(7,{83,Kind::ImplicitChain,0x4444,113}),"duplicate chain");
   f.reject(R::Poisoned);}
  {Fixture f;require(!f.t.onOriginalAttestedShadowLink(7,{81,Kind::Backbuffer,0x4444,113}),"duplicate handle");
   f.reject(R::Poisoned);}
  {Fixture f;require(!f.t.onOriginalAttestedShadowLink(7,{83,Kind::Backbuffer,0x2222,113}),"alias identity");
   f.reject(R::Poisoned);}
  {Fixture f;f.t.onRealSurfaceReleased(81,true,true);
   require(!f.t.onOriginalAttestedShadowLink(7,f.p.currentOwnedMaps[1]),"ABA rejected");
   f.reject(R::Poisoned);}
  {Fixture f;f.t.onRealChainReleased(71,false,true);f.reject(R::Poisoned);}
  {Fixture f;f.t.noteRealBackendResetResult(7,true);f.reject(R::Poisoned);}
  {Fixture f;f.t.noteRealBackendResetResult(7,false);f.reject(R::Poisoned);}
  {Fixture f;require(f.t.beginPostBackendSwapchainPresentProbe(),"busy probe");
   f.reject(R::BusyProbe);f.t.noteRealPostBackendSwapchainPresent(71,true);
   require(f.t.promoteAttestedShadow(f.p,f.gate)==R::Promoted,"quiescent retry");}
  {Fixture f;HostRearmGate empty;
   require(f.t.promoteAttestedShadow(f.p,empty)==R::WrongEpochOrSource,"no real gate");}
  {
    ActualHostReaderTrace t;HostRearmGate gate;ShadowTransferProof<Key> p{};
    require(t.onOriginalChainLinked(7,71),"old link");
    t.noteRealBackendResetResult(7,true);
    require(t.promoteAttestedShadow(p,gate)==R::Poisoned &&
            t.inspectSealedOldEpoch(7).liveChain==1,"old live ref cannot vanish");
  }
  std::puts("S1_M105_ATTESTED_SHADOW_LEDGER_NATIVE_PASS cases=31 real_com=0 actual_offer=0 actual_ack=0 game_pixels=0");
}

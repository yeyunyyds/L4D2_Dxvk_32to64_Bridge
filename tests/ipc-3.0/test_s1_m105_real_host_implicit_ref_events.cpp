// SPDX-License-Identifier: MIT
// Source-neutral S1 original Host FIFO Link/Release/Reset sampling model.
// No original game, COM, GPU, RPC, or actual Reset called.
#include "../../experiments/ipc-3.0/direct-span/s1_m105_real_host_implicit_reset_trace.h"
#include <cstdio>
#include <cstdlib>
using namespace s1_m105_actual_implicit;
static void require(bool ok,const char* what){
 if(!ok){std::fprintf(stderr,"S1 REAL HOST TRACE FAIL %s\n",what);std::abort();}
}
int main(){
 {
   ActualHostReaderTrace t;
   require(t.inspect(7).state==State::NoVerifiedImplicitLink,"no fake initial link");
   require(!t.permitsOriginalGameReset(),"metadata cannot permit positive original Reset");
   require(t.onOriginalChainLinked(7,71),"source real LinkSwapchain");
   require(t.onOriginalBackbufferLinked(7,81),"source real LinkBackBuffer owner0");
   require(t.onOriginalDepthLinked(7,82),"source real LinkAutoDepth owner0");
   require(t.originalLinks()==3,"exact owned link events");
   require(t.inspect(7).liveBackbuffer==1 && t.inspect(7).liveDepth==1,
            "both original implicit standalone surfaces observed");
   t.onRealChainReleased(71,true,true);
   auto s=t.inspect(7);
   require(s.liveChain==0 && s.liveBackbuffer==1 && s.liveDepth==1,
           "original chain Release cannot forge separate owner0 ref releases");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "all old real implicit owned refs still live");
   t.onRealSurfaceReleased(81,true,true);
   require(t.inspect(7).liveDepth==1,"auto depth still separately owned");
   t.onRealSurfaceReleased(82,true,true);
   require(t.actualOwnedReleases()==3,"genuine three actual owned releases");
   require(t.inspect(7).state==State::AllObservedOldReferencesRetired,
           "all *observed* source references retired, not full real COM proof");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,false,true,true),
           "backend failure must not rearm");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,false,true),
           "Host COM other references missing proof");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,false),
           "stale or wrong Client UID ACK must not rearm");
   require(t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "only independent M accepted original Reset can advance metadata");
   require(t.inspect(7).state==State::NoVerifiedImplicitLink,
           "new epoch needs actual fresh implicit Link");
   require(t.onOriginalChainLinked(7,71),"old x86 chain handle reused next epoch");
   require(t.onOriginalBackbufferLinked(7,81),"post-Reset new child identity");
   require(!t.permitsOriginalGameReset(),"never delegated Reset authority");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   require(t.onOriginalBackbufferLinked(7,81),"owner0 link");
   t.onRealSurfaceReleased(81,false,true);
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "map erase WITHOUT actual LDB owned COM Release never succeeds");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "bad real release remains poisoned");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   t.onRealChainReleased(71,true,false);
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "owned COM Release without actual gpD3DSwapChains map erase insufficient");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   require(!t.onOriginalBackbufferLinked(8,81),"cross device rejected");
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "cross-device poison preserved on authentic original reader");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   t.onRealSurfaceReleased(999,false,true);
   require(t.inspect(7).state==State::LiveOldImplicitReferences,
           "unrelated surface destruction not fake old-link release");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   require(!t.onOriginalBackbufferLinked(7,71),"same live handle conflicting Kind refused");
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "duplicate live Client32 handle fail closed");
 }
 // S1 NEW: a real Reset/ResetEx S_OK does NOT authorize an x86 ACK.
 // The genuine production Host can see new Link commands without knowing
 // if original Client32 authenticated the earlier old-epoch receipt.
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old genuine Link");
   require(t.onOriginalBackbufferLinked(7,81),"old owner0 BB");
   require(t.onOriginalDepthLinked(7,82),"old owner0 depth");
   t.onRealSurfaceReleased(81,true,true);
   t.onRealSurfaceReleased(82,true,true);
   t.onRealChainReleased(71,true,true);
   require(t.inspect(7).state==State::AllObservedOldReferencesRetired,"old closed");
   t.noteRealBackendResetResult(7,false);
   require(t.failedBackendResults()==1 && !t.backendResetSuccessObservedOnly(),
           "backend invalidcall never enters new generation");
   require(t.inspect(7).state==State::AllObservedOldReferencesRetired,
           "backend failure cannot fictitiously advance");
   t.noteRealBackendResetResult(7,true);
   require(t.inspectSealedOldEpoch(7).state==State::AllObservedOldReferencesRetired,
           "old exact owned COM evidence remains preserved");
   require(t.inspect(7).state==State::NoVerifiedImplicitLink,
           "backend success NOT new ACK/implicit-epoch proof");
   require(t.onOriginalChainLinked(7,71),"new raw x86 chain handle reused as SHADOW");
   require(t.onOriginalBackbufferLinked(7,81),"new implicit Backbuffer only shadow");
   require(t.onOriginalDepthLinked(7,82),"new auto depth only shadow");
   require(t.postBackendCandidateUnverified() && t.shadowCandidateChains()==1 &&
           t.shadowCandidateBackbuffers()==1 && t.shadowCandidateDepths()==1,
           "new Link lifecycle candidates observed with ACK status unknown");
   require(t.originalLinks()==3 && t.actualOwnedReleases()==3,
           "post-Reset candidate MUST NOT alter old independently verified counts");
   require(t.inspect(7).state==State::NoVerifiedImplicitLink,
           "new candidate not transformed into verified new implicit generation");
   require(!t.permitsOriginalGameReset(),"no auto positive Reset from shadow");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,false),
           "backend S_OK but no independent x86 ACK must NOT open epoch");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "late ACK cannot erase new observed shadow COM links without verified promotion");
   require(t.backendResetSuccessObservedOnly() && t.postBackendCandidateUnverified() &&
           t.shadowCandidateChains()==1 && t.shadowCandidateBackbuffers()==1 &&
           t.shadowCandidateDepths()==1,
           "fail-closed late ACK must preserve all unverified new COM link evidence");
   require(t.inspectSealedOldEpoch(7).state==State::AllObservedOldReferencesRetired,
           "late ACK cannot destroy old actual COM retirement proof");
   require(!t.onOriginalChainLinked(7,71),
           "late ACK cannot allow repeated new SwapChain Link to bypass shadow");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old chain");
   t.noteRealBackendResetResult(7,true);
   require(t.inspectSealedOldEpoch(7).state==State::LiveOldImplicitReferences,
           "backend S_OK cannot erase old COM ref");
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "backend S_OK with old COM still live fails closed");
   require(!t.onOriginalChainLinked(7,72),"unverified backend with old live ref can't certify candidate");
   require(!t.postBackendCandidateUnverified(),"old COM alive blocks new provenance");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "no full old COM drain is not bypassable");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old chain");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   require(!t.onOriginalBackbufferLinked(7,81),
           "new Backbuffer without new candidate chain fail closed");
   require(t.shadowCandidatePoisoned() &&
           t.inspect(7).state==State::PoisonedOrOverflow,
           "missing postReset Link poisons shadow, not old actual COM evidence");
   require(t.inspectSealedOldEpoch(7).state==State::AllObservedOldReferencesRetired,
           "old COM evidence remains immutable");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old chain");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   require(!t.onOriginalChainLinked(8,72),"wrong device shadow rejected");
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "cross-device postreset candidate prohibited");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old chain");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   require(t.onOriginalChainLinked(7,72),"first new link only shadow");
   require(!t.onOriginalChainLinked(7,73),"second new link without ACK rejected");
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "shadow duplicate chain poison");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old chain");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   t.noteRealBackendResetResult(7,true);
   require(t.shadowCandidatePoisoned() &&
           t.inspect(7).state==State::PoisonedOrOverflow,
           "unverified second backend success can't silently leap generation");
 }
 // A genuine externally authenticated ACK received BEFORE any new Link
 // can advance the old cleared metadata. Once new links are seen, replay
 // would be required and must be explicitly owned by M, not silently erased.
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old chain linked");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   require(t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "complete old COM and independent ACK before new links may verify epoch");
   require(!t.backendResetSuccessObservedOnly() &&
           t.inspect(7).state==State::NoVerifiedImplicitLink,
           "acknowledged epoch requires genuinely observed fresh Link");
   require(t.onOriginalChainLinked(7,72),"new real Link after ACK becomes verified");
   require(t.onOriginalBackbufferLinked(7,82),"new real Backbuffer after ACK tracked");
   require(t.inspect(7).state==State::LiveOldImplicitReferences,
           "next-epoch COM references cannot be hidden by old map proof");
 }
 // Shadow contamination is sticky: a later purportedly valid ACK must not
 // wash away invalid child-before-parent, duplicate-chain or wrong-device.
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old chain linked");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   require(!t.onOriginalBackbufferLinked(7,82),"shadow child without chain refused");
   require(t.shadowCandidatePoisoned(),"bad candidate independently witnessed");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "verified ACK does not forgive poisoned postbackend order");
   require(t.shadowCandidatePoisoned() &&
           t.inspect(7).state==State::PoisonedOrOverflow,
           "bad candidate cannot be cleared by external bool flags");
 }
 // No postbackend real Host Present can be claimed from the old chain
 // before a genuine backend S_OK and newly Linked actual implicit chain.
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old linked");
   require(!t.postBackendUnverifiedChain(71) &&
           !t.noteRealPostBackendSwapchainPresent(71,true),
           "old Present cannot masquerade as new post-Reset present");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   require(!t.noteRealPostBackendSwapchainPresent(71,true),
           "backend S_OK without new Host Link cannot make a frame");
   require(t.onOriginalChainLinked(7,72),"true new candidate chain");
   require(t.postBackendUnverifiedChain(72) &&
           !t.postBackendUnverifiedChain(71),
           "only new actual Link candidate may be observed");
   require(!t.noteRealPostBackendSwapchainPresent(72,false),
           "original Host map identity MUST match real COM chain");
   require(!t.noteRealPostBackendSwapchainPresent(71,true),
           "stale original handle MUST NOT pass");
   require(t.noteRealPostBackendSwapchainPresent(72,true)==1 &&
           t.noteRealPostBackendSwapchainPresent(72,true)==2 &&
           t.noteRealPostBackendSwapchainPresent(72,true)==0 &&
           t.postBackendSwapchainPresentSamples()==2,
           "only two actual backend-return sampled post-reset Host Present outcomes");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "Present return CANNOT certify Client x86 ACK");
   require(t.inspectSealedOldEpoch(7).state==State::AllObservedOldReferencesRetired,
           "new Host Present receipt cannot erase old COM reference evidence");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old linked");
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,true);
   require(t.onOriginalChainLinked(7,72),"new candidate");
   require(!t.onOriginalChainLinked(8,73),"foreign device forbidden");
   require(!t.postBackendUnverifiedChain(72) &&
           !t.noteRealPostBackendSwapchainPresent(72,true),
           "poisoned new shadow cannot certify post-reset Present");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"old linked");
   // Original backend failure must not permit later new chain testimony.
   t.onRealChainReleased(71,true,true);
   t.noteRealBackendResetResult(7,false);
   require(!t.postBackendUnverifiedChain(71) &&
           !t.noteRealPostBackendSwapchainPresent(71,true) &&
           t.failedBackendResults()==1,
           "failed backend cannot mint a post-reset Host Presented frame");
 }
 std::puts("S1_M105_REAL_ORIGINAL_HOST_IMPLICIT_REF_EVENTS_NATIVE_PASS"
           " test_cases=17 real_COM_calls=0 reset_authorized=0"
           " physical_original_game=0 compositor_pixels=0");
 return 0;
}

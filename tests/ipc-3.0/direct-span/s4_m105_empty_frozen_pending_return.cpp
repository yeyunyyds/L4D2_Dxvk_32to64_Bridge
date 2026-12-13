// SPDX-License-Identifier: MIT
// S4 P0 central 21:39Z: actual M S2 + S3 source imported counterexamples.
// No physical FIFO, real COM Release callback or game pixel claims.
#include "m105_source_resource_receipts.h"
#include "m105_original_reset_source_barrier.h"
#include "m102_m105_original_host_loan_fence.h"
#include <cstdint>
#include <cstdio>
#include <stdexcept>
namespace S=ldb_m105_source;
namespace R=ldb_m105_reset;
namespace H=ldb_m102_original_loan;
namespace M=ldb_m105;
using ldb_m101_callsite::TrustedIdentity;
static void check(bool value,const char* message) {
  if(!value)throw std::runtime_error(message);
}
static const M::DeviceKey Key{0xBEEFFACED01ULL,2,4,0x7ABCDULL};
static const TrustedIdentity Source{Key.sessionNonce,77,Key.streamId,Key.deviceEpoch,true};
using W=R::OriginalSourceWriterBarrier;
static void source_empty_frozen_no_reopen() {
  S::Receipts<3> source;
  W writer;
  check(source.start(Source),"empty Source installed");
  check(source.quiescent() && source.resetSnapshot().active==0,
        "zero-live NORMAL Source is quiescent");
  check(source.freezeForHostEpochRevocation(Source,true,true),
        "empty Source frozen under original writer lock");
  check(writer.seal(77,17,2,true,true,source.resetFrozen()),
        "original writer sealed");
  check(writer.admitOriginalCommand(0xfffc,17,true,77),
        "one original Reset offer");
  check(!source.quiescent() && source.resetFrozen(),
        "FROZEN empty table may not be treated as normal quiescent");
  check(!writer.admitTypedPublicationUnderWriterLock(),
        "typed cannot resume on zero live resources");
  // Host/ACK has NOT arrived: no unilateral source reset on zero entries.
  source.reset();
  check(source.resetFrozen()&&!source.quiescent() &&
        !source.acknowledgeHostEpochRevocation(Source,false,true),
        "empty frozen reset() or missing real ACK cannot unseal");
  check(!source.finishAfterBackendReset(Source,true,true),
        "backend S_OK alone without authenticated Host revoke is inadequate");
  check(source.acknowledgeHostEpochRevocation(Source,true,true),
        "proper authenticated same-UID Host revocation");
  check(writer.completeAfterVerifiedAck(77,17,18,true,true,[]{return true;}) &&
        writer.state()==W::State::BackendResetOnly &&
        !source.quiescent() && !writer.admitTypedPublicationUnderWriterLock(),
        "ACK only moves to backend-only, does not reopen");
  check(writer.admitOriginalCommand(0x30,18,true,77,0x30,0x31),
        "one authorized real Reset opcode only");
  check(writer.canCompleteAfterVerifiedBackendReset(77,18,19,true,true),
        "original backend reply exact UID is still necessary");
  check(source.finishAfterBackendReset(Source,true,true),
        "after backend success zero-live frozen source is cleared");
  check(writer.completeAfterVerifiedBackendReset(77,18,19,true,true) &&
        writer.state()==W::State::Open && writer.admitTypedPublicationUnderWriterLock(),
        "healthy empty source resumes only after real backend ACK gate");
}
static void externally_empty_but_return_pending_blocks_revoke() {
  H::HostLoanFence fence(Key);
  auto ticket=fence.acquireBeforeEndpoint(Key);
  check(bool(ticket),"original Host loan ticket acquired");
  // Simulate the *public* registry count reaching zero before a separately
  // tracked original lease/Release completion. NOT native COM itself.
  const uint32_t publicRegisteredResources=0;
  check(publicRegisteredResources==0,"public registry empty");
  fence.closeToNewBorrows();
  check(!fence.drained(),"public zero does not clear outstanding Host ticket");
  unsigned finalizerCalls=0;
  using Outcome=H::HostLoanFence::FinalDrainOutcome;
  check(!fence.tryOneFinalDrainClassified([&]() -> Outcome {
    ++finalizerCalls;return Outcome::Completed;
  }) && finalizerCalls==0,
    "cannot enter irreversible revoke before true original loan return");
  auto snapshot=fence.snapshot();
  check(snapshot.outstanding==1 && snapshot.closed && !snapshot.committed,
        "outstanding old completion survives registry zero");
  ticket.finish(true); // genuine test double of returned original credit
  check(fence.drained(),"only completion of outstanding old ticket drains");
  check(fence.tryOneFinalDrainClassified([&]() -> Outcome {
    ++finalizerCalls;return Outcome::Completed;
  }) && finalizerCalls==1,
    "after returned loan, one classified finalizer is allowed");
  check(!fence.tryOneFinalDrainClassified([&]() -> Outcome {
    ++finalizerCalls;return Outcome::Completed;
  }) && finalizerCalls==1,
    "old irreversible finalization is one-shot");
}
static void partial_finalizer_never_retries() {
  H::HostLoanFence fence(Key);
  fence.closeToNewBorrows();
  using Outcome=H::HostLoanFence::FinalDrainOutcome;
  unsigned attempts=0;
  check(!fence.tryOneFinalDrainClassified([&]() -> Outcome {
    ++attempts;return Outcome::UnknownOrPartiallyCommitted;
  }) && attempts==1 && fence.poisoned(),
    "once irreversible partial COM cleanup uncertain, poison");
  check(!fence.tryOneFinalDrainClassified([&]() -> Outcome {
    ++attempts;return Outcome::Completed;
  }) && attempts==1,"no retry after uncertain irreversible mutation");
}
int main() {
 try {
   source_empty_frozen_no_reopen();
   externally_empty_but_return_pending_blocks_revoke();
   partial_finalizer_never_retries();
   std::puts("S4_M105_ACTUAL_M_P0_EMPTY_FROZEN_AND_PENDING_RETURN_PASS "
     "empty_normal_resume=1 empty_frozen_no_reopen=1 "
     "pending_original_credit_blocks_finalizer=1 partial_commit_poison=1 "
     "physical_fifo_proven=0 real_com_release_proven=0 game_pixels_proven=0");
   return 0;
 }catch(const std::exception& e) {
   std::fprintf(stderr,"S4_M105_P0_COUNTEREXAMPLE_FAIL %s\n",e.what());
   return 1;
 }
}

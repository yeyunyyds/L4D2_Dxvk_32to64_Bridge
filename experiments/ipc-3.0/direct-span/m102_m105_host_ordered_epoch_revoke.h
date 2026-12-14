// SPDX-License-Identifier: MIT
// S3 M105 P0 original Host reset ordering between live ledger revocation,
// the SAME Host LoanFence, and irreversible S3/Endpoint epoch retirement.
// This is an importable source-only HOST seam. It DOES NOT authenticate
// cross-process original ProducerState STOP or grant Reset/72B ACK rights.
// M must source-lock the trusted probe to the REAL original FIFO 0xfffc head,
// original source STOP, exact device, original pool/reader refs, and COM pins.
// No new IPC queue/UID, COM owner, public M100 ABI, or game auto enable.
#pragma once
#include "m102_m105_original_host_loan_fence.h"
#include <cstdint>
namespace ldb_m102_m105_host_revoke {
using ldb_m105::DeviceKey;
using ldb_m102_original_loan::HostLoanFence;
enum class Status : uint8_t {
  UnprovenPreflight=0,
  ClosedBorrowStillOutstanding=1,
  IrreversibleFailure=2,
  Retired=3,
  AlreadyRetired=4
};
// This function must run on the authenticated SINGLE original Host reader
// while it owns exactly this session's original 0xfffc final control head.
// VerifiedPreflight MUST be a no-side-effect predicate over the actual
// m105HostSeesOriginalResetStop, last original queue head/UID+ordinal,
// m105AllOriginalLoansReturnedAtResetHead, source-receipt freeze and
// any Host-only COM release/pin preflight. A synthetic true is NOT a proof.
// StrictRetire must perform exactly the existing S3 resetAfterRetirement plus
// original Host ingress/Endpoint detach, not a second registry or new queue.
// It may be invoked only once after successful live Host ledger revocation.
// If it returns false after unknown native effects, old epoch is poisoned.
template<class Ledger, class VerifiedPreflight, class StrictRetire>
Status revokeAndRetireOriginalEpoch(
    HostLoanFence& fence,Ledger& ledger,const DeviceKey& exact,
    VerifiedPreflight&& independentlyVerifyHeadAndStopAndLoans,
    StrictRetire&& detachActualOriginalHostS3Epoch) {
  if(!exact.sessionNonce || !exact.streamId || !exact.deviceEpoch ||
     !exact.hostDeviceId ||
     !ldb_m102_original_loan::exactKey(fence.trustedKey(),exact))
    return Status::UnprovenPreflight;
  const auto old=fence.snapshot();
  if(old.poisoned)return Status::IrreversibleFailure;
  // A second caller never receives a fresh successful retirement receipt.
  if(old.committed)return Status::AlreadyRetired;
  if(!independentlyVerifyHeadAndStopAndLoans())
    return Status::UnprovenPreflight;

  // Monotonic CAS frontier: new 0xfffe borrowed V2 cannot pass this point.
  // Once entered, no later retry can reborrow/replay old epoch.
  fence.closeToNewBorrows();

  using Outcome=HostLoanFence::FinalDrainOutcome;
  const bool finalized=fence.tryOneFinalDrainClassified([&]() -> Outcome {
    // Reverify source STOP and pool while no NEW borrowed 0xfffe tickets
    // are admitted, with the same owned Host original FIFO reader head.
    // If evidence diverged, even a pre-mutation denial is terminal:
    // the old sealed epoch must never be replayed into an unknown session.
    if(!independentlyVerifyHeadAndStopAndLoans())
      return Outcome::UnknownOrPartiallyCommitted;
    // M's authentic original Host Ledger (not a shadow cache) invokes its
    // EXISTING VerifiedRegistry onRetire for each still-active VB/IB/Texture.
    // Source x86 COM owners remain alive; no synthetic original Destroy UID
    // or per-resource reply is generated. Status Indeterminate means partial
    // native retirement may already have happened, so NEVER retry.
    const auto retired=ledger.revokeLiveForAuthenticatedReset(exact,true,true);
    using R=decltype(retired);
    if(retired!=R::NoLiveResources && retired!=R::AllRetired)
      return Outcome::UnknownOrPartiallyCommitted;
    // No bool false here is assumed harmless: S3 Registry::reset can
    // irreversibly advance before the Host ingress detach returns false.
    if(!detachActualOriginalHostS3Epoch())
      return Outcome::UnknownOrPartiallyCommitted;
    return Outcome::Completed;
  });
  if(finalized)return Status::Retired;
  const auto snap=fence.snapshot();
  if(snap.poisoned)return Status::IrreversibleFailure;
  // The only retryable case here is an older owned Ticket still outstanding
  // at Close / concurrent finalizer; the fence remains permanently CLOSED.
  return Status::ClosedBorrowStillOutstanding;
}
} // namespace ldb_m102_m105_host_revoke

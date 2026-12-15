// SPDX-License-Identifier: MIT
// Original Host64 in-band CreateDevice offer on its EXISTING ordered queue.
// Explicit client opt-in only; Host never initiates activation by itself.
// An offer reply that is lost AFTER Host installation must be treated as
// DEVICELOST by the x86 Client, never as a safe legacy retry.
#pragma once
#if !defined(_WIN64)
#error "Original M105 CreateDevice Host install is x64 only"
#endif
#include "m105_original_create_device_protocol.h"
#include "m105_original_reset_drain_protocol.h"
#include "m105_original_s3_device_binding.h"
#include "m102_m105_original_host_loan_fence.h"
#include <Windows.h>
#include <cstdint>
#include <memory>
#include <new>
namespace ldb_m105_create_device {
inline bool originalHostSecureNonce(uint64_t& out) noexcept {
  out=0;
  auto* library=GetModuleHandleW(L"advapi32.dll");
  if(!library)library=LoadLibraryW(L"advapi32.dll");
  if(!library)return false;
  using RtlGenRandom=BOOLEAN (WINAPI*)(void*,ULONG);
  auto* random=reinterpret_cast<RtlGenRandom>(
      GetProcAddress(library,"SystemFunction036"));
  return random && random(&out,ULONG(sizeof(out))) && out!=0;
}
inline bool originalHostComModule(IDirect3DDevice9* p,
                                 HMODULE& owner) noexcept {
  owner=nullptr;
  if(!p)return false;
  const void* const* const vtable=
      *reinterpret_cast<const void* const* const*>(p);
  if(!vtable || !vtable[0])return false;
  const DWORD flags=GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                    GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT;
  return GetModuleHandleExW(flags,
      reinterpret_cast<LPCWSTR>(vtable[0]),&owner)!=FALSE &&
      owner!=nullptr &&
      ldb_m105_s3::actualDxvkModuleOwnsHostDevice(p,owner);
}
template<class OriginalBridge>
class OriginalHostCreateDeviceOwner {
  using HostSession=
      ldb_m105_host_session::OriginalHostSession<OriginalBridge>;
  std::unique_ptr<HostSession> session_{};
  std::unique_ptr<ldb_m105_s3::OriginalD3D9S3Device> s3_{};
  // Live across actual original Reader callbacks and Reset finalizer.
  // Closes future V2 loan tickets at an atomic frontier BEFORE strict S3
  // retirement; only real original m105FinishOriginal credit is completion.
  std::unique_ptr<ldb_m102_original_loan::HostLoanFence> loanFence_{};
  ldb_m105::DeviceKey installedKey_{};
  uint32_t installedOriginalX86DeviceHandle_=0;
public:
  OriginalHostCreateDeviceOwner()=default;
  OriginalHostCreateDeviceOwner(const OriginalHostCreateDeviceOwner&)=delete;
  OriginalHostCreateDeviceOwner& operator=(
      const OriginalHostCreateDeviceOwner&)=delete;
  // Does NOT emit a reply; caller uses the existing Host ServerMessage
  // Bridge_Response with the same original request UID. No second queue.
  // Returns false only when Host has NOT installed a session. It is then
  // safe for Client to use legacy ONLY on an explicit UID-correlated S_FALSE.
  bool receiveOriginalOffer(const OriginalOffer& offer,
                            uint32_t actualOriginalCommandUid,
                            uint32_t x86DeviceHandle,
                            IDirect3DDevice9* realHostDevice,
                            OriginalAccept& reply) {
    reply={};
    if(session_ || s3_ || loanFence_ || !realHostDevice ||
       !validOffer(offer,actualOriginalCommandUid,x86DeviceHandle) ||
       offer.originalCommandUid>=UINT32_MAX-1 ||
       offer.originalCommandOrdinal>=UINT64_MAX-1 ||
       ldb_m105_host_runtime::active().load(std::memory_order_acquire))
      return false;
    HMODULE actualModule=nullptr;
    if(!originalHostComModule(realHostDevice,actualModule))return false;
    uint64_t sessionNonce=0,hostDeviceId=0;
    if(!originalHostSecureNonce(sessionNonce) ||
       !originalHostSecureNonce(hostDeviceId) ||
       sessionNonce==hostDeviceId)
      return false;
    const ldb_m105::DeviceKey key{
       sessionNonce,offer.proposedStreamId,
       offer.expectedDeviceEpoch,hostDeviceId};
    const ldb_m105::Negotiated agreement{
      ldb_m100::Abi,0,
      ldb_m105::FullV1Capabilities,ldb_m105::FullV1Capabilities,
      ldb_m105::FullV1Capabilities,
      ldb_m105::CanonicalM100V1Fingerprint,true,true,true};
    std::unique_ptr<HostSession> session;
    std::unique_ptr<ldb_m105_s3::OriginalD3D9S3Device> verified;
    std::unique_ptr<ldb_m102_original_loan::HostLoanFence> verifiedLoans;
    try {
      session.reset(new HostSession());
      verified.reset(new ldb_m105_s3::OriginalD3D9S3Device(
           key,realHostDevice));
      verifiedLoans.reset(new ldb_m102_original_loan::HostLoanFence(key));
    }catch(const std::bad_alloc&) {return false;}
    // The original Host is processing this exact old queue head in order.
    // No original x86 game device pointer escaped its constructor until
    // after the original matching ACK is consumed. If the ACK is lost,
    // Source FAILS THE DEVICE instead of reverting to old Create/Destroy.
    // Construct/validate the ACK BEFORE activating any Endpoint. Otherwise
    // an error here could destroy the Host-local session while the global
    // active() pointer still refers to it.
    if(!makeAccept(offer,actualOriginalCommandUid,x86DeviceHandle,
                   key,agreement,true,true,reply))return false;
    if(!ldb_m105_s3::installRealS3OriginalSession(
          *session,*verified,key,x86DeviceHandle,
          // These are the actual UID and frame-local ordinal of the
          // already-owned original Offer command, NOT guessed NEXT values.
          offer.originalCommandUid,offer.originalCommandOrdinal,
          realHostDevice,actualModule,agreement,true,true)) {
      reply={};
      return false;
    }
    installedKey_=key;
    installedOriginalX86DeviceHandle_=x86DeviceHandle;
    session_=std::move(session);
    s3_=std::move(verified);
    loanFence_=std::move(verifiedLoans);
    return true;
  }
  bool installed()const noexcept {
    return session_ && session_->ready() && s3_ && loanFence_ &&
      installedKey_.hostDeviceId!=0 &&
      installedOriginalX86DeviceHandle_!=0;
  }
  // Called from the actual original Host64 DeviceBridge queue loop, AFTER
  // waitForCommand owns a genuine 0xfffe head. The Ticket is acquired
  // BEFORE reading global Endpoint*, preventing Reset from detaching S3
  // while an old V2 callback has an outstanding original pool borrow.
  // No new queue, no extra peek and no GPU completion assumption.
  bool consumeOriginalHeadWithLoanFence() {
    if(!OriginalBridge::m105OriginalHeadReady())return false;
    // Unknown/uninstalled V2 heads retain the existing original parser's
    // fail-closed rejection. No owner means no trusted Ticket/Endpoint.
    if(!loanFence_)
      return ldb_m105_host_runtime::consumeOriginalHead<OriginalBridge>();
    // Do not inspect session_->ready(), s3_, or global Endpoint until
    // this exact old-epoch Ticket has protected their lifetime. The Host
    // FIFO reader is single-owner; its Reset head cannot detach while an
    // earlier Ticket is still in use.
    auto ticket=loanFence_->acquireBeforeEndpoint(installedKey_);
    if(!ticket)return false;
    try {
      if(!installed())return false; // RAII poisons an unexpected half-session
      const bool completed=
          ldb_m105_host_runtime::consumeOriginalHead<OriginalBridge>();
      // consumeOriginalHead returns success ONLY after the actual
      // m105FinishOriginal()/finishRead() original pool credit returned.
      ticket.finish(completed);
      return completed;
    }catch(...) {
      // Ticket destructor marks an uncertain borrowed epoch poisoned.
      return false;
    }
  }
  // Read-only original FIFO Reset gate, sampled only at the Host's owned
  // 0xfffc head. Status is diagnostic, NOT a Reset authorization: the
  // irreversible finalizer repeats all gates after loan admission closes.
  // No COM GetDevice/Reset, no registry mutation and no second IPC lane.
  enum class ResetDrainPreflight : uint8_t {
    MissingSession=0, UnattributedHead=1, SourceStopMissing=2,
    PoolOrReaderBusy=3, LoanFenceBusy=4, HostEndpointMismatch=5,
    VerifiedS3Busy=6, ReadyForOneWayFinalizer=7
  };
  ResetDrainPreflight inspectOriginalResetDrain(
      const ldb_m105_reset::OriginalDrainOffer& request,
      uint32_t ownedOriginalUid,uint32_t ownedX86DeviceHandle,
      bool authenticOriginalQueueHeadOwned,
      bool authenticatedClientPublicationStopped,
      bool originalPoolLoansAllReturned) const noexcept {
    using Gate=ResetDrainPreflight;
    if(!installed())return Gate::MissingSession;
    if(!authenticOriginalQueueHeadOwned ||
       ownedX86DeviceHandle!=installedOriginalX86DeviceHandle_ ||
       !ldb_m105_reset::validOffer(request,ownedOriginalUid,
            ownedX86DeviceHandle,installedKey_))
      return Gate::UnattributedHead;
    if(!authenticatedClientPublicationStopped)
      return Gate::SourceStopMissing;
    if(!originalPoolLoansAllReturned)
      return Gate::PoolOrReaderBusy;
    // Closed/poisoned tickets must NEVER appear healthy to a later Reset.
    // The real classified finalizer still uses one atomic CAS close frontier.
    const auto loan=loanFence_->snapshot();
    if(loan.closed || loan.poisoned || loan.committed ||
       loan.outstanding!=0)
      return Gate::LoanFenceBusy;
    if(!session_->canRevokeHostRegistrationsAtOriginalReset(true,true))
      return Gate::HostEndpointMismatch;
    if(!s3_->canBeginOriginalHostEpochRevocation())
      return Gate::VerifiedS3Busy;
    return Gate::ReadyForOneWayFinalizer;
  }
  // Runtime integration seam for 0xfffc on the SAME original Host FIFO.
  // The external caller must ALREADY own this exact original command head,
  // and must independently prove x86 publication stopped and the original
  // UploadPool loans drained; the untrusted Wire fields do not prove that.
  // This method also requires the Host's real S3 ledger/COM epoch retirement
  // before manufacturing a UID-correlated S_OK acknowledgement.
  // It is NOT wired into the game switch by default yet.
  bool receiveOriginalResetDrain(
      const ldb_m105_reset::OriginalDrainOffer& request,
      uint32_t ownedOriginalUid,uint32_t ownedX86DeviceHandle,
      bool authenticOriginalQueueHeadOwned,
      bool authenticatedClientPublicationStopped,
      bool originalPoolLoansAllReturned,
      ldb_m105_reset::OriginalDrainAccept& response) {
    response={};
    if(!installed() || !authenticOriginalQueueHeadOwned ||
       !authenticatedClientPublicationStopped ||
       !originalPoolLoansAllReturned ||
       ownedX86DeviceHandle!=installedOriginalX86DeviceHandle_ ||
       !ldb_m105_reset::validOffer(request,ownedOriginalUid,
            ownedX86DeviceHandle,installedKey_))
      return false;
    const auto oldKey=installedKey_;
    // This checks actual original ingress, ledger quiescence and the S3
    // registry's pin/Release barrier. No fake drain success permitted.
    // Close admission at one atomic Host Ticket frontier, THEN demand
    // no in-flight V2 borrowed records and complete the one-way verified
    // old S3/COM epoch retirement. Even if a COM callback is BUSY, the
    // fence stays CLOSED: never reborrow or resume old scalar replay.
    loanFence_->closeToNewBorrows();
    // The existing multi-stage S3 strict epoch transition can be
    // irreversible BEFORE final Host Endpoint detach. An undifferentiated
    // false may therefore NOT mean harmless Busy. Explicitly classify.
    using Outcome=ldb_m102_original_loan::HostLoanFence::FinalDrainOutcome;
    if(!loanFence_->tryOneFinalDrainClassified([&]() -> Outcome {
         // First validate the ACTUAL attached original Endpoint, same
         // writer/loan scope and S3 outstanding Pin counters. Nothing
         // irreversible has occurred when this preflight is BUSY.
         if(!installed() ||
            !session_->canRevokeHostRegistrationsAtOriginalReset(
                 true,true) ||
            !s3_->canBeginOriginalHostEpochRevocation())
           return Outcome::BusyBeforeMutation;
         // The Client still owns its game D3D9 COM objects. This only
         // retires the Host registry's additional AddRef registrations
         // after the SAME original FIFO Reset head and Pool are drained.
         // When this EXACT installed S3 Registry had real deviceLost(),
         // it has ALREADY destroyed its additional Host COM owner refs.
         // Normal retire would return DeviceLost and falsely poison an
         // otherwise recoverable original Reset. Only after the same
         // original FIFO 0xfffc/STOP/LoanFence frontier may the installed
         // S3 owner certify that stronger lost COM fact.
         const bool authenticS3AlreadyLost=
             s3_->canReconcileOriginalHostLostLedger();
         const auto revoke=authenticS3AlreadyLost ?
             session_->reconcileAlreadyLostOriginalHostRegistrations(
                 true,true,authenticS3AlreadyLost) :
             session_->revokeOriginalHostRegistrations(true,true);
         using Revoke=typename HostSession::ResetRevocation;
         if(revoke==Revoke::Denied)
           return Outcome::BusyBeforeMutation; // strictly no mutation
         if(revoke==Revoke::Indeterminate)
           return Outcome::UnknownOrPartiallyCommitted; // partial COM
         // After AllRetired the Host Ledger was mutated; any later error
         // MUST poison the old epoch rather than resume old state replay.
         const bool modified=(revoke==Revoke::AllRetired);
         if(!session_->canDetachAfterOriginalQueueDrained(true,true,true))
           return modified?Outcome::UnknownOrPartiallyCommitted:
                           Outcome::BusyBeforeMutation;
         if(detachAfterRealDrain(request.nextEpoch,true,true))
           return Outcome::Completed;
         return Outcome::UnknownOrPartiallyCommitted; // S3 could advance
       }))return false;
    const bool acknowledged=
        ldb_m105_reset::makeAcceptAfterVerifiedHostDetach(
          request,ownedOriginalUid,ownedX86DeviceHandle,oldKey,
          true,!installed(),response);
    if(acknowledged)loanFence_.reset();
    return acknowledged;
  }
  // M later wires a full source-stop/loan-drain/Reset handshake and calls
  // this exact owner, not a new guessed S3 callback or COM pointer.
  bool detachAfterRealDrain(uint32_t nextEpoch,
                            bool originalClientStopped,
                            bool allOriginalLoansReturned) {
    if(!installed() ||
       !ldb_m105_s3::detachRealS3OriginalSession(
           *session_,*s3_,nextEpoch,
           originalClientStopped,allOriginalLoansReturned))
      return false;
    session_.reset();s3_.reset();installedKey_={};
    installedOriginalX86DeviceHandle_=0;return true;
  }
};
// One and only Host Owner instance for BOTH the original 0xfffd Create
// offer and original 0xfffc Reset drain. Two local statics in separate
// switch cases would silently lose authenticated endpoint/registry identity.
template<class OriginalBridge>
inline OriginalHostCreateDeviceOwner<OriginalBridge>&
originalGameOwner() noexcept {
  static OriginalHostCreateDeviceOwner<OriginalBridge> owner{};
  return owner;
}
} // namespace ldb_m105_create_device

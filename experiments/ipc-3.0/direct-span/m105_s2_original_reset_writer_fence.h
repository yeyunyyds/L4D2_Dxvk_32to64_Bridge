// SPDX-License-Identifier: MIT
// M105 S2 original CLIENT32 reset publication barrier, source-only.
// Contract: ALL original DeviceBridge Command and StateMessage constructors
// MUST consult this gate UNDER the actual original WriterChannel::m_mutex,
// BEFORE closing state packets, reserving UID/ordinal or writing DataQueue.
// Merely calling requestStop() is not sufficient to stop publication.
// Integration owner M, never automatically armed, no new IPC/UID generator.
#pragma once
#include "m105_original_reset_drain_protocol.h"
#include "m105_source_resource_receipts.h"
#include <atomic>
#include <cstdint>
#include <cstddef>
#include <limits>
#include <mutex>
#include <type_traits>
#include <utility>

namespace ldb_m105_s2_reset_writer {
using ldb_m105_reset::OriginalDrainOffer;
using ldb_m105_reset::OriginalDrainAccept;
using ldb_m105::DeviceKey;
using ldb_m101_callsite::TrustedIdentity;
using ldb_m105_source::Receipts;

enum class Phase: uint8_t {
  Unarmed=0, Live=1, Stopped=2, ResetOfferOwned=3,
  AwaitingOldReply=4, VerifiedHostDetached=5, BackendResetReady=6,
  BackendResetOwned=7, AwaitingBackendResult=8, LegacySafe=9,
  Poisoned=10
};
enum class CommandKind: uint8_t {
  Ordinary=0, State=1, ResetDrainControl=2, BackendReset=3
};

// These callbacks must be bound to the ACTUAL existing DeviceBridge writer
// and queried with its one mutex locked. They are NOT network claims.
// Production must source them from s_cmdUID/s_cmdCounter, Command ownership,
// and original queue's pending()/flush()/healthy() -- not a separate cache.
struct OriginalWriterBinding {
  std::mutex* actualWriterMutex=nullptr;
  void* actualBridgeContext=nullptr;
  bool (*healthyLocked)(void*)=nullptr;
  bool (*commandInProgressLocked)(void*)=nullptr;
  bool (*closeStateAndFlushLocked)(void*)=nullptr;
  uint64_t (*actualNextUidLocked)(void*)=nullptr;
  uint64_t (*actualCounterLocked)(void*)=nullptr;
  bool valid()const noexcept {
    return actualWriterMutex && actualBridgeContext && healthyLocked &&
      commandInProgressLocked && closeStateAndFlushLocked &&
      actualNextUidLocked && actualCounterLocked;
  }
};

class OriginalWriterFence {
  std::atomic<Phase> phase_{Phase::Unarmed};
  DeviceKey host_{};
  TrustedIdentity source_{};
  uint32_t sourceHandle_=0;
  uint32_t offerUid_=UINT32_MAX;
  uint64_t offerOrdinal_=UINT64_MAX;
  uint64_t challenge_=0;
  OriginalDrainOffer offer_{};
  uint32_t backendUid_=UINT32_MAX;
  uint64_t backendOrdinal_=UINT64_MAX;
  uint64_t resetGuardCalls_=0;
  // This class has NO internal writer lock: the original mutex is sole owner.
  // Integration must intercept both Command and StateMessage constructors.
  bool same(const OriginalWriterBinding& w,const DeviceKey& d,
            const TrustedIdentity& source,uint32_t handle)const noexcept {
    return w.valid() && phase_!=Phase::Unarmed &&
      d.sessionNonce==host_.sessionNonce && d.streamId==host_.streamId &&
      d.deviceEpoch==host_.deviceEpoch && d.hostDeviceId==host_.hostDeviceId &&
      source.sessionNonce==source_.sessionNonce &&
      source.sourceDeviceIdentity==source_.sourceDeviceIdentity &&
      source.streamId==source_.streamId &&
      source.deviceEpoch==source_.deviceEpoch &&
      handle==sourceHandle_;
  }
  void failClosed() noexcept { phase_=Phase::Poisoned; }
public:
  Phase phase()const noexcept {return phase_.load(std::memory_order_acquire);}
  uint64_t checkedWriterAdmissions()const noexcept {return resetGuardCalls_;}
  uint32_t resetOfferUid()const noexcept{return offerUid_;}
  uint64_t resetOfferOrdinal()const noexcept{return offerOrdinal_;}
  const OriginalDrainOffer& originalOffer()const noexcept{return offer_;}

  // Caller provides *real* original Source Receipts. An empty-looking table
  // is NOT sufficient if it was never started, or if original loans/Pins live.
  // All in-flight native commands must finish before this mutex can be
  // acquired. closeStateAndFlushLocked must actually terminate any original
  // packet and flush the original pending FIFO, not just return true.
  template<size_t N>
  bool requestStop(const OriginalWriterBinding& w,
      const DeviceKey& d,const TrustedIdentity& source,uint32_t originalX86,
      const Receipts<N>& originalSourceReceipts,uint64_t freshNonce) {
    if(phase_!=Phase::Unarmed || !w.valid() || !originalX86 ||
       originalX86!=source.sourceDeviceIdentity || !freshNonce ||
       !source.negotiatedFullV1 || source.sessionNonce!=d.sessionNonce ||
       source.streamId!=d.streamId || source.deviceEpoch!=d.deviceEpoch ||
       !d.hostDeviceId)
      return false;
    std::unique_lock<std::mutex> lock(*w.actualWriterMutex);
    if(!w.healthyLocked(w.actualBridgeContext) ||
       w.commandInProgressLocked(w.actualBridgeContext) ||
       !originalSourceReceipts.quiescent())
      return false;  // BUSY; never flush away still-live Source tokens.
    if(!w.closeStateAndFlushLocked(w.actualBridgeContext)) {
      failClosed();return false;  // Queue flush failed, old epoch uncertain.
    }
    const uint64_t rawUid=w.actualNextUidLocked(w.actualBridgeContext);
    const uint64_t previousCounter=w.actualCounterLocked(w.actualBridgeContext);
    if(!w.healthyLocked(w.actualBridgeContext) ||
       w.commandInProgressLocked(w.actualBridgeContext) ||
       rawUid>=UINT32_MAX-1 || previousCounter>=UINT64_MAX-1) {
      failClosed();return false;
    }
    // Original Bridge::Command increments frame-local counter in its
    // constructor, but increments UID in its destructor. Neither equals
    // the other and Present may reset original s_cmdCounter to zero.
    const auto uid=uint32_t(rawUid);
    const uint64_t actualFutureOrdinal=previousCounter+1;
    OriginalDrainOffer proposed{};
    if(!ldb_m105_reset::makeOffer(d,originalX86,uid,
          actualFutureOrdinal,freshNonce,true,true,proposed)) {
      failClosed();return false;
    }
    host_=d;source_=source;sourceHandle_=originalX86;
    offerUid_=uid;offerOrdinal_=actualFutureOrdinal;
    challenge_=freshNonce;offer_=proposed;
    // This write occurs WHILE original m_mutex is held. The production
    // original Command/StateMessage low-level admission hook must now
    // reject all other mutations until a fully authenticated drain.
    phase_=Phase::Stopped;
    return true;
  }

  // Invoke inside BOTH original Command and StateMessage constructors,
  // while their own original writer mutex is locked and BEFORE all writes.
  // On rejection original caller MUST return DEVICELOST/abort publication
  // without using Command::send_data or StateMessage. A check AFTER the UID
  // or batch is written would be too late and does not satisfy this gate.
  bool admitOriginalWriterCommandLocked(CommandKind kind,
      uint32_t actualOriginalDevice,uint32_t actualUid,
      uint64_t actualCounterBeforeIncrement) noexcept {
    ++resetGuardCalls_;
    if(phase_==Phase::Unarmed || phase_==Phase::LegacySafe)
      // The Reset control opcode is RESERVED for the authenticated stopped
      // source, never legal as a speculative Command in an unarmed epoch.
      return kind==CommandKind::Ordinary ||
             kind==CommandKind::State ||
             (phase_==Phase::LegacySafe && kind==CommandKind::BackendReset);
    if(phase_==Phase::Live)
      return kind==CommandKind::Ordinary || kind==CommandKind::State;
    if(phase_==Phase::Stopped && kind==CommandKind::ResetDrainControl &&
       actualOriginalDevice==sourceHandle_ && actualUid==offerUid_ &&
       actualCounterBeforeIncrement+1==offerOrdinal_) {
      phase_=Phase::ResetOfferOwned;return true;
    }
    if(phase_==Phase::BackendResetReady &&
       kind==CommandKind::BackendReset &&
       actualOriginalDevice==sourceHandle_ &&
       actualUid!=UINT32_MAX &&
       actualCounterBeforeIncrement<UINT64_MAX) {
      backendUid_=actualUid;
      backendOrdinal_=actualCounterBeforeIncrement+1;
      phase_=Phase::BackendResetOwned;
      return true;
    }
    // Any other command or state setter during Reset is denied, including
    // commands from a secondary device on this SAME original queue. This
    // avoids implicit Host cursor moves in a fenced global FIFO.
    return false;
  }

  // Actual old Reset Offer Command destructor must call this under the same
  // original writer mutex AFTER its original UID increased and header was
  // enqueued. No Host wait happens inside this method or with lock held.
  bool noteActualResetOfferPublishedLocked(uint32_t commandUid,
           uint64_t commandOrdinal,uint64_t actualNextUid,
           bool originalCommandCommitted)noexcept {
    if(phase_!=Phase::ResetOfferOwned ||
       !originalCommandCommitted || commandUid!=offerUid_ ||
       commandOrdinal!=offerOrdinal_ ||
       uint64_t(commandUid)+1!=actualNextUid) {
      failClosed();return false;
    }
    phase_=Phase::AwaitingOldReply;return true;
  }

  // Actual old UID-matched Bridge_Response/S_OK+72B Accept must be fully
  // consumed on the original Reply queue BEFORE calling this. No retries.
  bool verifyOriginalResetReply(const OriginalWriterBinding& w,
         const OriginalDrainAccept& ack,
         uint32_t actuallyDequeuedUid,int32_t oldHresult,
         bool actualReplyFullyConsumed) {
    if(!w.valid())return false;
    // The old Host wait and Reply dequeue occurred BEFORE this call,
    // outside the original Writer mutex. Only the terminal state change
    // itself must be serialized with Command/StateMessage admission.
    std::unique_lock<std::mutex> lock(*w.actualWriterMutex);
    if(phase_!=Phase::AwaitingOldReply)return false;
    uint32_t next=0;
    if(!actualReplyFullyConsumed || oldHresult!=0 ||
       !ldb_m105_reset::verifyAccept(offer_,ack,actuallyDequeuedUid,
                                      true,host_,&next) ||
       next!=host_.deviceEpoch+1) {
      failClosed();return false;
    }
    phase_=Phase::VerifiedHostDetached;return true;
  }
  void oldReplyTimeoutOrDisconnect(const OriginalWriterBinding& w) {
    if(!w.valid())return;
    std::unique_lock<std::mutex> lock(*w.actualWriterMutex);
    if(phase_!=Phase::LegacySafe && phase_!=Phase::Unarmed)
      failClosed();
  }

  // Even a valid Host ACK is NOT permission to forget source tokens.
  // Call only after the original old Reply loan was returned, under the
  // same old Writer mutex; actual M Source disarm checks quiescence again.
  template<size_t N,class ActualDisarm>
  bool disarmAfterVerifiedDrain(const OriginalWriterBinding& w,
           const Receipts<N>& originalSourceReceipts,
           ActualDisarm&& realMDisarm) {
    if(!w.valid() || phase_!=Phase::VerifiedHostDetached)return false;
    std::unique_lock<std::mutex> lock(*w.actualWriterMutex);
    if(!w.healthyLocked(w.actualBridgeContext) ||
       w.commandInProgressLocked(w.actualBridgeContext) ||
       !originalSourceReceipts.quiescent() ||
       w.actualNextUidLocked(w.actualBridgeContext)!=
          uint64_t(offerUid_)+1) {
      failClosed();return false;
    }
    // This callback may call Runtime::disarmAfterQuiescence() directly
    // WITHOUT trying to lock the same original writer mutex recursively.
    bool ok=false;
    try {ok=bool(realMDisarm());}catch(...) {ok=false;}
    if(!ok) {failClosed();return false;}
    phase_=Phase::BackendResetReady;return true;
  }

  bool noteActualBackendResetPublishedLocked(uint32_t actualUid,
        uint64_t actualOrdinal,uint64_t nextOriginalUid,
        bool originalResetSent)noexcept {
    if(phase_!=Phase::BackendResetOwned || !originalResetSent ||
       actualUid!=backendUid_ || actualOrdinal!=backendOrdinal_ ||
       nextOriginalUid!=uint64_t(backendUid_)+1) {
      failClosed();return false;
    }
    phase_=Phase::AwaitingBackendResult;return true;
  }

  // Genuine original normal Reset response has been awaited, verified,
  // and its original Reply loan returned. Cannot rearm prior M105 epoch.
  bool completeBackendReset(const OriginalWriterBinding& w,
          uint32_t genuineBackendReplyUid,bool originalBackendSOk,
          bool realBackendReplyConsumed) {
    if(!w.valid())return false;
    // Backend Reset Host wait and HRESULT dequeue MUST be complete
    // before acquiring this mutex, exactly as with the 0xfffc ACK.
    std::unique_lock<std::mutex> lock(*w.actualWriterMutex);
    if(phase_!=Phase::AwaitingBackendResult)return false;
    if(!realBackendReplyConsumed || !originalBackendSOk ||
       genuineBackendReplyUid!=backendUid_) {
      failClosed();return false;
    }
    phase_=Phase::LegacySafe;return true;
  }

  // A completed epoch can be reset for independent future opt-in only
  // AFTER M separately proves all old Host and Client objects destroyed.
  // Do not treat LegacySafe as implicit re-authorization for MUP1.
  bool resetAfterAllOldLifetimeGone(const OriginalWriterBinding& w,
          bool actualHostDetached,bool oldClientSourceGone) {
    if(!w.valid())return false;
    std::unique_lock<std::mutex> lock(*w.actualWriterMutex);
    if(phase_!=Phase::LegacySafe || !actualHostDetached ||
       !oldClientSourceGone ||
       w.commandInProgressLocked(w.actualBridgeContext))
      return false;
    host_={};source_={};sourceHandle_=0;offerUid_=UINT32_MAX;
    offerOrdinal_=UINT64_MAX;challenge_=0;offer_={};
    backendUid_=UINT32_MAX;backendOrdinal_=UINT64_MAX;
    resetGuardCalls_=0;
    phase_.store(Phase::Unarmed,std::memory_order_release);
    return true;
  }
};

} // namespace ldb_m105_s2_reset_writer

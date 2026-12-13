// SPDX-License-Identifier: MIT
// Original DeviceBridge x86 writer state while a M105 Reset is negotiated.
// Source-neutral and unit-testable; not a second queue, allocator or UID.
// ALL calls occur under the SAME original DeviceBridge writer mutex. The
// real constructor and typed PSCS publishers MUST use this admission gate.
#pragma once
#include <cstdint>
#include <climits>
namespace ldb_m105_reset {
class OriginalSourceWriterBarrier {
public:
  enum class State:uint8_t { Open=0, Sealed=1, OfferPublished=2, BackendResetOnly=3, BackendResetPublished=4, Poisoned=5 };
private:
  State state_=State::Open;
  uint64_t sourceDevice_=0;
  uint32_t resetOfferUid_=UINT32_MAX;
  uint64_t priorOrdinal_=UINT64_MAX;
  uint32_t backendResetUid_=UINT32_MAX;
  uint16_t backendResetOpcode_=0;
public:
  State state()const noexcept {return state_;}
  bool isBlocked()const noexcept {return state_!=State::Open;}
  bool matchesSource(uint64_t source)const noexcept {
    return isBlocked()&&source!=0&&sourceDevice_==source;
  }
  bool seal(uint64_t source,uint32_t nextOriginalUid,
            uint64_t priorOrdinal,bool originalWriterLockHeld,
            bool originalPendingQueueFlushed,bool sourceReceiptsEmpty) noexcept {
    if(state_!=State::Open || !source || !originalWriterLockHeld ||
       !originalPendingQueueFlushed || !sourceReceiptsEmpty ||
       nextOriginalUid==UINT32_MAX || priorOrdinal==UINT64_MAX)
      return false;
    sourceDevice_=source;resetOfferUid_=nextOriginalUid;
    priorOrdinal_=priorOrdinal;state_=State::Sealed;return true;
  }
  // Called AFTER the ORIGINAL writer mutex is acquired in every standard
  // Command constructor, before data begin_batch and UID reservation.
  // Source owns one entire original DeviceBridge FIFO; it is unsafe to
  // permit another device's old messages across the Reset epoch fence.
  // Any violation must disable the bridge; it cannot silently drop/queue.
  bool admitOriginalCommand(uint16_t command,uint32_t actualNextUid,
                            bool writerLockHeld) noexcept {
    if(!writerLockHeld){state_=State::Poisoned;return false;}
    if(state_==State::Open)return true;
    if(state_==State::Sealed && command==0xfffcu &&
       actualNextUid==resetOfferUid_) {
      state_=State::OfferPublished;return true;
    }
    state_=State::Poisoned;return false;
  }
  // Typed PSCS blocks reserve original UID without a Command constructor.
  // They MUST separately check this under the SAME writer mutex.
  bool admitTypedPublicationUnderWriterLock() const noexcept {
    return state_==State::Open;
  }
  // Authenticated same-UID 72B ACK + no intervening original commands;
  // caller runs source receipt disarm WITH the writer mutex still held.
  // Never open first and disarm second: that would publish old-epoch bytes.
  template<class Disarm>
  bool completeAfterVerifiedAck(uint64_t source,uint32_t offerUid,
      uint32_t actualNextUid,bool originalAckAuthenticated,
      bool writerLockHeld,Disarm&& disarm) {
    if(state_!=State::OfferPublished || !writerLockHeld ||
       !originalAckAuthenticated || sourceDevice_!=source ||
       !source || offerUid!=resetOfferUid_ ||
       offerUid==UINT32_MAX || actualNextUid!=offerUid+1)
      return false;
    if(!disarm()) {state_=State::Poisoned;return false;}
    // An ACK drains the old epoch; it is NOT proof that backend Reset ran.
    // Keep ordinary Native and Typed publication blocked until real backend
    // Reset has returned an authenticated matching reply.
    backendResetUid_=actualNextUid;
    state_=State::BackendResetOnly;return true;
  }
  // The sole old FIFO Command permitted after the Host drain ACK is the
  // actual backend Reset, using its exact reserved UID and validated opcode.
  // M owns choosing the real opcode and must call under the original mutex.
  bool admitBackendResetCommand(uint64_t source,uint16_t command,
      uint16_t actualResetOpcode,uint32_t actualNextUid,
      bool writerLockHeld) noexcept {
    if(state_!=State::BackendResetOnly || !writerLockHeld || !source ||
       source!=sourceDevice_ || !actualResetOpcode ||
       command!=actualResetOpcode || actualNextUid!=backendResetUid_) {
      state_=State::Poisoned;return false;
    }
    backendResetOpcode_=actualResetOpcode;
    state_=State::BackendResetPublished;return true;
  }
  // Only an actual authenticated old FIFO backend Reset result may reopen.
  // Failure/timeout/unknown outcome is terminal: never replay the Reset.
  bool completeAfterBackendReset(uint64_t source,uint32_t completedUid,
      uint32_t actualNextUid,bool authenticated,bool hrIsSOk,
      bool writerLockHeld) noexcept {
    if(state_!=State::BackendResetPublished || !writerLockHeld ||
       !authenticated || !hrIsSOk || !source || source!=sourceDevice_ ||
       completedUid!=backendResetUid_ ||
       completedUid==UINT32_MAX || actualNextUid!=completedUid+1) {
      state_=State::Poisoned;return false;
    }
    state_=State::Open;sourceDevice_=0;resetOfferUid_=UINT32_MAX;
    priorOrdinal_=UINT64_MAX;backendResetUid_=UINT32_MAX;
    backendResetOpcode_=0;return true;
  }
  uint32_t backendResetUid()const noexcept {return backendResetUid_;}
  uint32_t resetOfferUid()const noexcept {return resetOfferUid_;}
  uint64_t priorOrdinal()const noexcept {return priorOrdinal_;}
  // There is deliberately NO unseal-on-timeout API.
  void poison()noexcept {state_=State::Poisoned;}
};
} // namespace ldb_m105_reset

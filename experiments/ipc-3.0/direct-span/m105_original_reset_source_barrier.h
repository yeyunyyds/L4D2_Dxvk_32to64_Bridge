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
  enum class State:uint8_t { Open=0, Sealed=1, OfferPublished=2,
    BackendResetOnly=3, BackendResetPublished=4, Poisoned=5 };
private:
  State state_=State::Open;
  uint64_t sourceDevice_=0;
  uint32_t resetOfferUid_=UINT32_MAX;
  uint64_t priorOrdinal_=UINT64_MAX;
public:
  State state()const noexcept {return state_;}
  bool isBlocked()const noexcept {return state_!=State::Open;}
  bool matchesSource(uint64_t source)const noexcept {
    return isBlocked()&&source!=0&&sourceDevice_==source;
  }
  bool seal(uint64_t source,uint32_t nextOriginalUid,
            uint64_t priorOrdinal,bool originalWriterLockHeld,
            bool originalPendingQueueFlushed,bool sourceReceiptsFenced) noexcept {
    if(state_!=State::Open || !source || !originalWriterLockHeld ||
       !originalPendingQueueFlushed || !sourceReceiptsFenced ||
       nextOriginalUid>=UINT32_MAX-1 || priorOrdinal==UINT64_MAX)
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
                            bool writerLockHeld,uint64_t commandDevice=0,
                            uint16_t resetOpcode=0,uint16_t resetExOpcode=0) noexcept {
    if(!writerLockHeld){state_=State::Poisoned;return false;}
    if(state_==State::Open) {
      // 0xfffc is reserved to this sealed producer transition. A raw
      // native caller may never emit the magic control opcode merely
      // because normal legacy commands are currently admitted.
      if(command==0xfffcu) {state_=State::Poisoned;return false;}
      return true;
    }
    // An original device OTHER than the one that obtained the writer
    // seal cannot produce a matching Reset offer on the shared FIFO.
    if(state_==State::Sealed && command==0xfffcu &&
       sourceDevice_ && commandDevice==sourceDevice_ &&
       actualNextUid==resetOfferUid_) {
      state_=State::OfferPublished;return true;
    }
    // S4 P0: only one matching real Device Reset may follow the ACK.
    // An unrelated Native/Typed/Direct publish must never cross this epoch.
    if(state_==State::BackendResetOnly &&
       resetOpcode && resetExOpcode && resetOpcode!=resetExOpcode &&
       commandDevice==sourceDevice_ && sourceDevice_ &&
       resetOfferUid_<UINT32_MAX-1 &&
       actualNextUid==resetOfferUid_+1 &&
       (command==resetOpcode || command==resetExOpcode)) {
      state_=State::BackendResetPublished;return true;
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
    // The old S3 endpoint has retired, but a REAL D3D9 Reset has not
    // finished. Do not unlock any other old-epoch source publisher.
    state_=State::BackendResetOnly;return true;
  }
  // Read-only check used BEFORE the actual Source live receipts are
  // retired or the physical Producer STOP witness is released.
  bool canCompleteAfterVerifiedBackendReset(
       uint64_t source,uint32_t backendUid,uint32_t actualNextUid,
       bool authenticatedSuccess,bool writerLockHeld)const noexcept {
    return state_==State::BackendResetPublished && writerLockHeld &&
       authenticatedSuccess && source && source==sourceDevice_ &&
       resetOfferUid_<UINT32_MAX-1 && backendUid==resetOfferUid_+1 &&
       backendUid!=UINT32_MAX && actualNextUid==backendUid+1;
  }
  bool completeAfterVerifiedBackendReset(uint64_t source,uint32_t backendUid,
       uint32_t actualNextUid,bool authenticatedSuccess,
       bool writerLockHeld) noexcept {
    if(!canCompleteAfterVerifiedBackendReset(
         source,backendUid,actualNextUid,authenticatedSuccess,
         writerLockHeld)) {
      state_=State::Poisoned;return false;
    }
    state_=State::Open;sourceDevice_=0;resetOfferUid_=UINT32_MAX;
    priorOrdinal_=UINT64_MAX;return true;
  }
  uint32_t resetOfferUid()const noexcept {return resetOfferUid_;}
  uint64_t priorOrdinal()const noexcept {return priorOrdinal_;}
  // There is deliberately NO unseal-on-timeout API.
  void poison()noexcept {state_=State::Poisoned;}
};
} // namespace ldb_m105_reset

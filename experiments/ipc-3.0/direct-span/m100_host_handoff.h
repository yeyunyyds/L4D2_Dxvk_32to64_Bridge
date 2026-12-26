// SPDX-License-Identifier: MIT
// M100 Host-local *reusable* block-level borrowed-span adapter.
// Runtime wiring still belongs to M105; not an existing production hook.
#pragma once
#include "m100_contract.h"
#include <cstddef>
#include <cstdint>
#include <cstring>
namespace ldb_m100 {
struct ExpectedBlock {
  BlockHeader identity;           // Host-owned expected session/stream/epoch/lease/order
  uint32_t negotiatedCaps;        // ONLY after x86/x64/DXVK ABI + source SHA handshake
};
// Result callback is SYNCHRONOUS: it returns only after DXVK has finished
// reading the borrowed bytes (NOT GPU completion). On async receiver, this
// adapter must instead be expanded with a real completion callback/lease.
// cas() MUST be a real process-shared acquire/release state CAS (e.g. Windows
// InterlockedCompareExchange on aligned shared LONG), not std::atomic on
// arbitrary mapped memory. Publishing must have release ordering, Borrowing
// acquire; releasing Completed must be release. Caller is responsible for
// capacity/credit and epoch synchronization with the existing PSCS queue.
// No instruction header/body reads, no per-Draw Host loop or snapshot.
template<class CAS, class Submit>
Delivery deliver(const uint8_t* mapped,size_t mappingSize,
                 SlotDescriptor& slot,const ExpectedBlock& expected,
                 CAS cas,Submit submit) {
  if(!mapped)return Delivery::StaleLease;
  // ACQUIRE the published descriptor before reading its other shared fields.
  if(!cas(slot,SlotState::Published,SlotState::Borrowed))
    return Delivery::StaleLease;
  Delivery result=Delivery::PreflightRejectedNoEffects;
  if(slot.capacityBytes &&
     slot.ownerBlockSequence==expected.identity.blockSequence &&
     slot.offset<=mappingSize && slot.capacityBytes<=mappingSize-slot.offset &&
     slot.committedBytes>=sizeof(BlockHeader) &&
     slot.committedBytes<=slot.capacityBytes &&
     envelope(mapped+slot.offset,slot.committedBytes,expected.identity,
              slot.capacityBytes,expected.negotiatedCaps)) {
    // Exactly one dispatch; no block copy and no opcode iteration here.
    result=submit(mapped+slot.offset,slot.committedBytes,expected.identity);
  }
  const SlotState finish=result==Delivery::Accepted
    ? SlotState::Completed : SlotState::Poisoned;
  // A failed transition is a fatal ownership violation: never reset slot or
  // retry a potentially partially executed block.
  if(!cas(slot,SlotState::Borrowed,finish))
    return Delivery::PartialExecutionStopNoReplay;
  return result;
}
} // namespace ldb_m100

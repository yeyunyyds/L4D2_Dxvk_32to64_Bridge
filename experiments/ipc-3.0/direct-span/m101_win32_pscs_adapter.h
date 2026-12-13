// SPDX-License-Identifier: MIT
// M101 Win32-only bridge adapter for an ALREADY granted original PSCS slot.
// Hook this through M-owned existing ordered consumer. Not an alternate queue.
#pragma once
#if !defined(_WIN32)
#error "M101 Win32 Interlocked adapter requires Win32"
#endif
#include <windows.h>
#include <cstddef>
#include <cstdint>
#include <limits>
#include "m101_direct_writer.h"
namespace ldb_m101 {
struct ExistingPscsLease {
  uint8_t* mappedBase;
  size_t mappedSize;
  ldb_m100::SlotDescriptor* descriptor; // 8-byte-aligned shared mapping
  uint32_t leaseGeneration;
  uint32_t offset;
  uint32_t capacity;
  uint64_t ownerBlockSequence;
};
inline bool ownsReservedLease(const ExistingPscsLease& l) {
  using namespace ldb_m100;
  if(!l.mappedBase || !l.descriptor ||
     (reinterpret_cast<uintptr_t>(&l.descriptor->state)%alignof(uint32_t)) ||
     !l.capacity || l.offset>l.mappedSize ||
     l.capacity>l.mappedSize-l.offset)return false;
  const SlotDescriptor& d=*l.descriptor;
  // State must be read through an interlocked operation, not plain load.
  const LONG now=InterlockedCompareExchange(
      reinterpret_cast<volatile LONG*>(const_cast<uint32_t*>(&d.state)),0,0);
  return now==LONG(SlotState::Reserved) &&
     d.leaseGeneration==l.leaseGeneration && d.offset==l.offset &&
     d.capacityBytes==l.capacity && d.ownerBlockSequence==l.ownerBlockSequence;
}
inline bool publishReserved(ExistingPscsLease& l,uint32_t committedBytes) {
  using namespace ldb_m100;
  if(!ownsReservedLease(l) || committedBytes>l.capacity ||
     committedBytes<sizeof(BlockHeader))return false;
  // Actual bytes and header must be complete before Release publication.
  l.descriptor->committedBytes=committedBytes;
  const LONG old=InterlockedCompareExchange(
      reinterpret_cast<volatile LONG*>(&l.descriptor->state),
      LONG(SlotState::Published),LONG(SlotState::Reserved));
  if(old!=LONG(SlotState::Reserved)) {
    // Owner must poison/stop on concurrent lease state tampering.
    return false;
  }
  return true;
}
inline bool cancelReserved(ExistingPscsLease& l) {
  using namespace ldb_m100;
  if(!ownsReservedLease(l))return false;
  return InterlockedCompareExchange(
      reinterpret_cast<volatile LONG*>(&l.descriptor->state),
      LONG(SlotState::Free),LONG(SlotState::Reserved))==LONG(SlotState::Reserved);
}
// Host must perform Published -> Borrowed Acquire CAS; completion/credit return
// is owned by original ordered PSCS consumer after DXVK has finished reading.
// WARNING: plain d.leaseGeneration/offset accesses here rely on original
// writer lock and allocator lifetime; never use this as a lock-free allocator.
} // namespace ldb_m101

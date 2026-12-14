// SPDX-License-Identifier: MIT
// M102 Host/DXVK persistent resource registry. Experimental, default not installed.
// M100 ABI is IMPORTED unchanged; this header never edits the v1 wire.
#pragma once
#include "m100_contract.h"
#include <cstdint>
#include <memory>

namespace ldb_m102 {
using Token = ldb_m100::ResourceToken;
using Kind = ldb_m100::Kind;
enum class Status : uint32_t {
  Ok, InvalidToken, WrongEpoch, WrongKind, StaleGeneration,
  NotFound, DeviceLost, Closed, Busy, EpochExhausted, OutOfSlots,
  Refusal
};
// Real x64 COM owners supply AddRef/Release callbacks. Pointer never crosses IPC.
// callbacks must be noexcept, must not re-enter Registry; object must be live
// when Host's ordered create/replace API invokes registerExact().
struct Refs { void (*addRef)(void*) noexcept; void (*release)(void*) noexcept; };
struct Counters {
  uint64_t registrations=0, replacements=0, unregisters=0, resolves=0;
  uint64_t resolveFailures=0, retiredWhilePinned=0, pins=0, releases=0;
  uint64_t resetAttempts=0, resetBusy=0, rejected=0, allocations=0;
  uint64_t liveSlots=0, outstandingPins=0;
};
class State;
class Object;
class Pin {
public:
  Pin() noexcept = default;
  ~Pin() noexcept { release(); }
  Pin(Pin&&) noexcept;
  Pin& operator=(Pin&&) noexcept;
  Pin(const Pin&)=delete;
  Pin& operator=(const Pin&)=delete;
  // Valid only during Pin lifetime, including after Host unregister/replace.
  void* get() const noexcept;
  explicit operator bool() const noexcept { return get()!=nullptr; }
  void release() noexcept;
private:
  friend class Registry;
  Pin(std::shared_ptr<State>,std::shared_ptr<Object>) noexcept;
  std::shared_ptr<State> state_;
  std::shared_ptr<Object> object_;
};
class Registry {
public:
  explicit Registry(uint32_t deviceEpoch, Refs refs, uint32_t maxSlots=65536);
  ~Registry() noexcept;
  Registry(const Registry&)=delete;
  Registry& operator=(const Registry&)=delete;
  // M Host: ordered create/replace with the EXACT trusted token from control
  // stream, not a token received from untrusted arbitrary client memory.
  // Tokens may start at preexisting generation (e.g., golden VB gen3), but
  // subsequent generations MUST be strictly increasing; never wrap/reuse.
  Status registerExact(const Token&,void* realX64Resource) noexcept;
  Status unregisterExact(const Token&) noexcept;
  // S1 receiver: preflight all token-dependent operations by acquire().
  // Scoped Pin keeps real x64 COM owner retained until receive finishes.
  // Acquire does not call any D3D9 setter or modify renderer state.
  Status acquire(const Token&,Pin& out) noexcept;
  // Reset only after all borrowed spans have completed & all pins released.
  // Reset refuses if any Pin exists. Old epoch never reusable.
  Status reset(uint32_t nextEpoch) noexcept;
  // Preflight only for M105 ORIGINAL Host live-registration revocation.
  // Counts private pendingDrops (native COM Release still executing), which
  // public Counters::outstandingPins/liveSlots cannot reveal. NO mutation.
  // This does not validate the original Client Writer STOP or authorize ACK.
  Status preflightHostEpochRevocation(uint32_t expectedOldEpoch) const noexcept;
  // Stronger, read-only certificate for an ALREADY-LOST original Host epoch.
  // Under the same real Registry lock: lost state + exact epoch + NO old
  // slots, outstanding Pins, native COM Release callbacks or resets.
  // This can justify reconciling stale Host Ledger registrations, never
  // faking x86 Destroy UIDs or authorizing source STOP/Reset on its own.
  Status preflightLostHostEpochOwnershipDrained(
      uint32_t expectedOldEpoch) const noexcept;
  // Device loss and exit prohibit new resolves; pinned references survive.
  void deviceLost() noexcept;
  void shutdown() noexcept;
  Counters counters() const noexcept;
  uint32_t epoch() const noexcept;
private:
  std::shared_ptr<State> state_;
  Refs refs_;
  uint32_t maxSlots_;
};
} // namespace ldb_m102

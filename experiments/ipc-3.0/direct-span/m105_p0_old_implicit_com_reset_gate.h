// SPDX-License-Identifier: MIT
// M105 P0 x64 LAB-CANARY ONLY: require actual old implicit COM-owned
// references to be proven released BEFORE calling the one-way HostOwner
// Reset finalizer. This does NOT authorize production/game Reset or imply
// that unrelated external D3D9 COM references are zero.
#pragma once
#include "s1_m105_original_implicit_reset_lifetime.h"
#include <cstddef>
#include <cstdint>
namespace ldb_m105_p0_old_implicit {
inline bool canAttemptOneWayHostReset(
    const s1_m105_implicit_reset::Snapshot& oldRefs,
    uint32_t actualOriginalLinks,
    uint32_t actualOwnedRefReleases,
    size_t actualHostOwnedRefMapEntries) noexcept {
  using s1_m105_implicit_reset::State;
  // Snapshot metadata alone cannot certify COM: the independently
  // queried REAL LDB SwapchainReferences map MUST also be empty.
  return oldRefs.sawOriginalLink &&
      oldRefs.state==State::AllObservedOldReferencesRetired &&
      oldRefs.metadataOnly &&
      oldRefs.allObservedReferences==0 &&
      oldRefs.liveChain==0 &&
      oldRefs.liveBackbuffer==0 &&
      oldRefs.liveDepth==0 &&
      actualOriginalLinks>0 &&
      actualOwnedRefReleases==actualOriginalLinks &&
      actualHostOwnedRefMapEntries==0;
}
} // namespace ldb_m105_p0_old_implicit

// SPDX-License-Identifier: MIT
// S1 P0 correlation ID ONLY: no D3D9 device, game, GPU, or compositor.
#include "../experiments/ipc-3.0/direct-span/m105_p0_present_surface_probe.h"
#include <cstdio>
#include <stdexcept>
using ldb_m105_p0_surface::opaqueComparisonTag;
static void check(bool b,const char* why) {
  if(!b)throw std::runtime_error(why);
}
int main() {
  try {
    check(!opaqueComparisonTag(0,0x193a) &&
          !opaqueComparisonTag(0x1919,0),
          "unattributed target/salt must never create positive identity");
    constexpr uint64_t processSalt=0xf38a610729c001b1ULL;
    const uint64_t sameWindow=opaqueComparisonTag(0x1000,processSalt);
    check(sameWindow && sameWindow==opaqueComparisonTag(0x1000,processSalt),
          "same Host process + same HWND can compare across Reset");
    check(sameWindow!=opaqueComparisonTag(0x2000,processSalt) &&
          sameWindow!=opaqueComparisonTag(0x1000,processSalt+1),
          "different window or different Host process must not join");
    const uint64_t session1=opaqueComparisonTag(0x27192,0x92831);
    const uint64_t session2=opaqueComparisonTag(0x27193,0x92831);
    check(session1 && session1!=session2,
          "different original accepted Host Session must be distinct");
    ldb_m105_p0_surface::Snapshot unknown{};
    check(!unknown.presentBelongsToAuthenticatedSession &&
          !unknown.sessionTag && !unknown.windowTag &&
          !unknown.swapchainTag && !unknown.deviceEpoch &&
          !unknown.streamId,
          "unknown Presenter cannot claim original session or display target");
    std::puts("S1_M105_P0_OPAQUE_WINDOW_CHAIN_EPOCH_TAG_PASS"
              " session_diff=1 same_process_window_stable=1"
              " absent_unknown=1 no_gpu_or_game=1");
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"S1_M105_P0_OPAQUE_TAG_FAIL %s\n",e.what());
    return 1;
  }
}

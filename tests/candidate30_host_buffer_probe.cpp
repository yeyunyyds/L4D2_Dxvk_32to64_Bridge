// SPDX-License-Identifier: MIT
// Candidate30 diagnostic-only unit check. Never requires the game or DXVK.
#define L4D2_API_WAIT_TEST_CLOCK
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "api_wait_commands.h"
#include <cstdio>
#include <cstdlib>

namespace l4d2_api_wait { uint64_t testClock = 0; }
using namespace l4d2_api_wait;

static void check(bool b, const char* reason) {
  if (!b) { std::fprintf(stderr, "C30_HOST_BUFFER_PROBE_FAIL: %s\n", reason); std::exit(1); }
}

int main() {
  check(!enabled.load(), "must default off");
  hostBufferUploaded(false, 64);
  check(!state && !localStats, "default-off must not initialize counters");

  frequency = 1000000;
  state = new DiagnosticState();
  enabled.store(true, std::memory_order_release);
  {
    ApiScope api(Api::VertexUnlock); // t = 0
    testClock = 10;
    {
      Span prepare(Metric::HostBufferPrepare);
      testClock = 35;
    }
    {
      Span backend(Metric::Backend);
      testClock = 45;
    }
    {
      Span copy(Metric::HostBufferCopy);
      testClock = 75;
    }
    hostBufferUploaded(false, 64);
    testClock = 100;
  }
  auto& row = localStats->rows[static_cast<unsigned>(Api::VertexUnlock)];
  check(row[static_cast<unsigned>(Metric::Api)].ticks.load() == 100,
        "API total preserved");
  check(row[static_cast<unsigned>(Metric::HostBufferPrepare)].ticks.load() == 25,
        "source preparation scoped");
  check(row[static_cast<unsigned>(Metric::HostBufferCopy)].ticks.load() == 30,
        "copy scoped");
  check(row[static_cast<unsigned>(Metric::Backend)].ticks.load() == 10,
        "DXVK calls remain separated");
  uint64_t sum = 0;
  for (unsigned k = 1; k < kMetrics; ++k) sum += row[k].ticks.load();
  check(sum == 100, "exclusive phases partition API time");
  const auto& vb = localStats->hostBuffer[0];
  check(vb.calls.load() == 1 && vb.bytes.load() == 64
        && vb.bins[1].load() == 1, "vertex histogram");
  hostBufferUploaded(true, 0);
  hostBufferUploaded(true, 4096);
  hostBufferUploaded(true, 65537);
  const auto& ib = localStats->hostBuffer[1];
  check(ib.calls.load() == 3 && ib.bytes.load() == 69633 &&
        ib.bins[0].load() == 1 && ib.bins[4].load() == 1 &&
        ib.bins[6].load() == 1, "index size bins and total bytes");
  enabled.store(false, std::memory_order_release);
  hostBufferUploaded(true, 123);
  check(ib.calls.load() == 3, "disabled upload hook must not modify counters");
  std::puts("C30_HOST_BUFFER_PROBE_PASS");
}

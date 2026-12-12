// SPDX-License-Identifier: MIT
// Windows real MSVC x64 Host shutdown reader compile and no-export sentinel.
// This is a helper unit test, NOT real DXVK route or in-game evidence.
#include <windows.h>
#include <cstdio>
#include <string>
#include "m78_s3_host_readout.h"

int main() {
  const auto absent=ldb_m78_s3::json(nullptr,"unit-test",GetCurrentProcessId(),123);
  if(absent.find("\"exports_available\":false")==std::string::npos ||
     absent.find("\"v5_ingress\":null")==std::string::npos ||
     absent.find("\"size_bins\":null")==std::string::npos ||
     absent.find("\"device_id\":\"123\"")==std::string::npos)
    return 1;
  std::puts("M78_S3_ACTUAL_MSVC_HOST_READOUT_HELPER_MISSING_EXPORTS_NOT_FAKE_ZERO_PASS");
  return 0;
}

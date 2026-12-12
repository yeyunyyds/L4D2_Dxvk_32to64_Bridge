// SPDX-License-Identifier: MIT
// M81 pure CPU controls; real Client/Host config evidence is separate.
#include "../../experiments/ipc-3.0/core/m81_config_policy.h"
#include <cstdlib>
#include <cstdio>
int main() {
  using namespace ldb_m81;
  auto req=[](bool good){if(!good)std::abort();};
  auto absent=resolve("",true);
  req(absent.enabled && absent.source==Source::Environment);
  req(!resolve("",false).enabled);
  auto config=resolve("True",false);
  req(config.enabled && config.source==Source::Config);
  req(resolve("1",false).enabled);
  req(resolve("true",false).enabled);
  req(!resolve("False",true).enabled);
  req(!resolve("0",true).enabled);
  req(!resolve("false",true).enabled);
  req(!resolve("enabled",true).enabled);
  req(resolve("enabled",true).source==Source::InvalidConfig);
  req(!resolve("TRUE",true).enabled);
  req(resolve("TRUE",true).source==Source::InvalidConfig);
  std::puts("M81_CONFIG_OVERRIDES_CONTRADICTORY_ENVIRONMENT_AND_FAIL_CLOSED_PASS");
}

// SPDX-License-Identifier: MIT
// M81: one initialization per process after Config::init. Never per-Draw I/O.
// Explicit bridge.conf overrides contradictory inherited Steam/environment
// gates for BOTH x86 Client and x64 Host; omitted key preserves M80 env CI.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <string>
#include "../config/config.h"
#include "m81_config_policy.h"
namespace ldb_m81 {
inline Choice selected() {
  static const Choice p=[] {
    const std::string raw=bridge_util::Config::getOption<std::string>(
      "experimental.m80ShaderV5","");
    char env[4]{};
    const bool e=GetEnvironmentVariableA("LDB_M80_SHADER_V5",env,sizeof(env))==1
      && env[0]=='1';
    return resolve(raw,e);
  }();
  return p;
}
inline bool enabled() {return selected().enabled;}
} // namespace ldb_m81

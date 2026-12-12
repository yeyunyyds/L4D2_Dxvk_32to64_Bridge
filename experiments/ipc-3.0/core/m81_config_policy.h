// SPDX-License-Identifier: MIT
// M81 exact, fail-closed experimental.m80ShaderV5 config precedence.
// A/B/C M78 profiles retain their original independent meanings.
#pragma once
#include <string>
namespace ldb_m81 {
enum class Source : unsigned char { Environment, Config, InvalidConfig };
struct Choice {
  bool enabled;
  Source source;
};
inline Choice resolve(const std::string& raw,bool env) noexcept {
  if(raw.empty())return {env,Source::Environment};
  if(raw=="True" || raw=="true" || raw=="1")
    return {true,Source::Config};
  if(raw=="False" || raw=="false" || raw=="0")
    return {false,Source::Config};
  return {false,Source::InvalidConfig}; // fail closed
}
inline const char* label(Source s) noexcept {
  switch(s) {
    case Source::Config:return "bridge.conf";
    case Source::InvalidConfig:return "invalid";
    default:return "environment";
  }
}
}

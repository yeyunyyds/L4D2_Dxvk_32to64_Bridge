// SPDX-License-Identifier: MIT
// M78 explicit A/B/C field profiles, pure and separately unit-testable.
// An omitted config preserves all ORIGINAL environment gates for CI.
// Invalid nonempty config refuses every controlled optimization.
#pragma once
#include <cstdint>
#include <cstring>
#include <string>

namespace ldb_m78 {
enum class Profile : uint8_t { Legacy, A, B, C, Invalid };
inline Profile parse(const std::string& s) noexcept {
  if (s.empty()) return Profile::Legacy;
  if (s=="A") return Profile::A;
  if (s=="B") return Profile::B;
  if (s=="C") return Profile::C;
  return Profile::Invalid;
}
inline const char* label(Profile x) noexcept {
  switch(x) {
    case Profile::A: return "A";
    case Profile::B: return "B";
    case Profile::C: return "C";
    case Profile::Invalid: return "invalid";
    default: return "legacy-env";
  }
}
inline bool controlled(Profile p, const char* key, bool& value) noexcept {
  if (p==Profile::Legacy) return false;
  if (!key) return false;
  if (!std::strcmp(key,"LDB_C51_DXVK_RESOURCES")) {
    value = p==Profile::B || p==Profile::C;
    return true;
  }
  if (!std::strcmp(key,"LDB_C63_BUFFER_UPLOAD_V5")) {
    value = p==Profile::A || p==Profile::B || p==Profile::C;
    return true;
  }
  if (!std::strcmp(key,"LDB_M74_TEXTURE_V4")) {
    value = p==Profile::C;
    return true;
  }
  if (!std::strcmp(key,"LDB_M75_SUMMARY")) {
    value = p==Profile::A || p==Profile::B || p==Profile::C;
    return true;
  }
  return false;
}
} // namespace ldb_m78

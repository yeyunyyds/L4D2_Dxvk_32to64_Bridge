// SPDX-License-Identifier: MIT
// M80 opt-in bounded Client->Host inline D3D9 float4 shader-constant wire.
// No pointers on the wire, no heap allocation in the protocol decoder.
#pragma once
#include <cstdint>
#include <cstring>
namespace ldb_m80 {
constexpr uint16_t VertexConstF = 142;
constexpr uint16_t PixelConstF = 157;
constexpr uint32_t MaxVec = 14;
constexpr uint32_t MaxBytes = 8 + MaxVec * 16;
inline bool isConstant(uint16_t op) noexcept {
  return op == VertexConstF || op == PixelConstF;
}
inline bool validLength(uint16_t op, uint32_t bytes) noexcept {
  return isConstant(op) && bytes >= 24 && bytes <= MaxBytes &&
    (bytes - 8) % 16 == 0;
}
inline bool valid(uint16_t op, const uint8_t* raw, uint32_t bytes) noexcept {
  if (!raw || !validLength(op, bytes)) return false;
  uint32_t start=0, count=0;
  std::memcpy(&start, raw, sizeof(start));
  std::memcpy(&count, raw + sizeof(start), sizeof(count));
  const uint32_t limit = op == VertexConstF ? 256 : 224;
  return count > 0 && count <= MaxVec && start <= limit &&
    count <= limit - start && bytes == 8 + 16 * count;
}
static_assert(MaxBytes <= 256, "native PSCS payload cap");
}

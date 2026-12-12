// SPDX-License-Identifier: MIT
// M79 bounded one-shot failure injection for genuine x64 DXVK resource
// constructors. No environment variables, automatic failures or per-draw work.
// Only a test executable that resolves the explicit export can arm one failure.
#pragma once
#include <atomic>
#include <cstdint>
namespace ldb_m79 {
inline std::atomic<uint32_t>& nextBuffer() noexcept {
  static std::atomic<uint32_t> x{0};
  return x;
}
inline std::atomic<uint32_t>& nextImage() noexcept {
  static std::atomic<uint32_t> x{0};
  return x;
}
inline bool consumeBuffer() noexcept {
  return nextBuffer().exchange(0u,std::memory_order_relaxed)!=0u;
}
inline bool consumeImage() noexcept {
  return nextImage().exchange(0u,std::memory_order_relaxed)!=0u;
}
}

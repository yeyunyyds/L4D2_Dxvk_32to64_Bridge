// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_device.h"
#include <algorithm>
#include <array>
#include <cstring>
#include <mutex>
#include <vector>

namespace ldb_device {
constexpr size_t limit = 16;
struct Request { uint64_t id; uint32_t flags; };
struct Entry { uint64_t id; LdbHev2DeviceGrant grant; };
struct Record { void* device; std::array<Entry,limit> grants; };
inline std::mutex lock;
inline std::array<Request,limit> requests{};
inline std::array<Record,limit> records{};
inline bool workerEnabled(void* device) {
  std::lock_guard<std::mutex> guard(lock);
  for (const auto& r:records) if (r.device==device)
    for (const auto& e:r.grants) if (e.grant.flags & LDB_DEVICE_WORKER) return true;
  return false;
}
inline void retire(void* device) {
  std::lock_guard<std::mutex> guard(lock);
  for (auto& r : records) if (r.device == device) r = {};
}
// Plan owns all arrays referenced by the temporary VkDeviceCreateInfo.
// Original DXVK arrays are never modified and remain valid for fallback.
struct Plan {
  std::array<Request,limit> snapshot{};
  Record record{};
  std::vector<VkDeviceQueueCreateInfo> queues;
  std::vector<const char*> names;
  std::array<float,limit+1> priorities{};
  VkDeviceCreateInfo candidate{};
  bool active = false;
  bool changed = false;
  Plan(const Plan&) = delete;
  Plan& operator=(const Plan&) = delete;

  template<class Families, class Supports>
  Plan(const VkDeviceCreateInfo& base, const Families& families, Supports supports, bool timeline) {
    {
      std::lock_guard<std::mutex> guard(lock);
      snapshot = requests;
    }
    uint32_t mask = 0;
    for (auto r : snapshot) mask |= r.flags;
    if (!mask) return;
    active = true;
    candidate = base;
    if (base.queueCreateInfoCount)
      queues.assign(base.pQueueCreateInfos, base.pQueueCreateInfos+base.queueCreateInfoCount);
    if (base.enabledExtensionCount)
      names.assign(base.ppEnabledExtensionNames, base.ppEnabledExtensionNames+base.enabledExtensionCount);
    priorities.fill(1.0f);
    uint32_t available = timeline ? LDB_DEVICE_TIMELINE : 0;
    auto enable = [&](uint32_t bit, const char* name) {
      if (!(mask & bit) || !supports(name)) return;
      available |= bit;
      for (auto s : names) if (!std::strcmp(s, name)) return;
      names.push_back(name);
      changed = true;
    };
    enable(LDB_DEVICE_TIMESTAMPS,"VK_EXT_calibrated_timestamps");
    enable(LDB_DEVICE_SEMAPHORE_NT,"VK_KHR_external_semaphore_win32");
    enable(LDB_DEVICE_MEMORY_NT,"VK_KHR_external_memory_win32");
    for (size_t i=0; i<limit; ++i) {
      const auto r = snapshot[i];
      auto& e = record.grants[i];
      e.id = r.id;
      auto& g = e.grant;
      g = {sizeof(g), (available | LDB_DEVICE_WORKER) & r.flags, UINT32_MAX, UINT32_MAX, nullptr};
      if (!(r.flags & LDB_DEVICE_COMPUTE)) continue;
      // Prefer a compute-only family, then an unused graphics/compute slot.
      for (int pass=0; pass!=2 && g.family==UINT32_MAX; ++pass) {
        for (uint32_t f=0; f<families.size(); ++f) {
          const auto& p = families[f];
          if (!(p.queueFlags & VK_QUEUE_COMPUTE_BIT) ||
              !!(p.queueFlags & VK_QUEUE_GRAPHICS_BIT) != bool(pass) || !p.queueCount) continue;
          auto it = std::find_if(queues.begin(), queues.end(),
            [f](const auto& q){return q.queueFamilyIndex==f;});
          if (it == queues.end()) {
            VkDeviceQueueCreateInfo q{};
            q.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO;
            q.queueFamilyIndex = f;
            queues.push_back(q);
            it = queues.end()-1;
          }
          if (it->flags || it->pNext || it->queueCount>=p.queueCount ||
              it->queueCount>=priorities.size()) continue;
          // Pinned DXVK uses a single 1.0 priority for each existing family.
          if (it->queueCount && it->pQueuePriorities != priorities.data() &&
              (it->queueCount!=1 || it->pQueuePriorities[0]!=1.0f)) continue;
          g.family=f;
          g.index=it->queueCount++;
          it->pQueuePriorities=priorities.data();
          changed=true;
          break;
        }
      }
    }
    candidate.pQueueCreateInfos=queues.data();
    candidate.queueCreateInfoCount=uint32_t(queues.size());
    candidate.ppEnabledExtensionNames=names.data();
    candidate.enabledExtensionCount=uint32_t(names.size());
  }
  template<class Fetch>
  void publish(void* device, Fetch fetch) {
    if (!active) return;
    record.device=device;
    for (auto& e : record.grants) {
      auto& g=e.grant;
      if (g.family!=UINT32_MAX) {
        g.queue=fetch(g.family,g.index);
        if (g.queue) g.flags|=LDB_DEVICE_COMPUTE;
      }
    }
    std::lock_guard<std::mutex> guard(lock);
    for (auto& r : records) if (!r.device) { r=record; return; }
  }
};
}

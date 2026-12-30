// SPDX-License-Identifier: MIT
#include "ldb_pass.h"
#include <atomic>
#include <mutex>

namespace dxvk::hev2pass {
  struct Slot {
    VkDevice device = VK_NULL_HANDLE;
    uint64_t owner = 0;
    LdbPassV2 api = {};
    uint32_t pending = 0;
    bool draining = false;
  };
  static Slot slots[32];
  static std::mutex gate;
  static std::atomic<uint32_t> registered{0};
  static uint64_t serial = 0;

  static void finish(Slot* s, uint64_t token, bool complete) {
    bool disable = false;
    if (token) {
      try { s->api.retired(s->api.context, token, complete ? 1u : 0u); }
      catch (...) { disable = true; }
    }
    std::lock_guard<std::mutex> lock(gate);
    s->draining |= disable;
    --s->pending;
  }

  // The submission queue signals this after waiting on its GPU timelines.
  // The queue can drop a list on failure. A dropped list never implies success.
  struct Retirement final : sync::Signal {
    Slot* slot = nullptr;
    DxvkDevice* device = nullptr;
    uint64_t token = 0;
    sync::Fence fence;
    ~Retirement() override { if (slot) finish(slot, token, false); }
    uint64_t value() const override { return fence.value(); }
    void wait(uint64_t v) override { fence.wait(v); }
    void signal(uint64_t v) override {
      if (slot) {
        finish(slot, token, device->getDeviceStatus() == VK_SUCCESS);
        slot = nullptr;
      }
      fence.signal(v);
    }
  };

  static void insert(DxvkDevice* device, DxvkCommandList* cmd, DxvkImage* src, uint64_t frame) {
    if (!registered.load(std::memory_order_acquire)) return;
    const auto vk = device->vkd()->device();
    Slot* slot = nullptr;
    uint64_t token;
    {
      std::lock_guard<std::mutex> lock(gate);
      for (auto& s : slots)
        if (s.device == vk && !s.draining && s.pending < 64) { slot = &s; break; }
      if (!slot) return;
      ++slot->pending;
      token = ++serial;
    }

    const auto& i = src->info();
    const LdbPassFrameV2 call{token, frame, vk, src->handle(), i.format,
      i.extent, i.layout, i.usage, i.sampleCount};
    VkCommandBuffer secondary = VK_NULL_HANDLE;
    try { secondary = slot->api.record(slot->api.context, &call); }
    catch (...) {
      std::lock_guard<std::mutex> lock(gate);
      slot->draining = true;
      --slot->pending;
      return;
    }
    if (!secondary) { finish(slot, 0, false); return; }
    Rc<Retirement> done;
    try { done = new Retirement; }
    catch (...) { finish(slot, token, false); return; }
    done->slot = slot;
    done->token = token;
    done->device = device;
    try { cmd->queueSignal(done, 1); }
    catch (...) { return; }

    VkMemoryBarrier2 barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
    barrier.srcStageMask = barrier.dstStageMask = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT;
    barrier.srcAccessMask = VK_ACCESS_2_MEMORY_WRITE_BIT;
    barrier.dstAccessMask = VK_ACCESS_2_MEMORY_READ_BIT | VK_ACCESS_2_MEMORY_WRITE_BIT;
    VkDependencyInfo dep{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
    dep.memoryBarrierCount = 1;
    dep.pMemoryBarriers = &barrier;
    cmd->cmdPipelineBarrier(DxvkCmdBuffer::ExecBuffer, &dep);
    cmd->cmdExecuteCommands(1, &secondary);
    cmd->cmdPipelineBarrier(DxvkCmdBuffer::ExecBuffer, &dep);
    // beginExternalRendering invalidates DXVK state. The blitter binds
    // its own pipeline and descriptors after the secondary is executed.
  }
}

extern "C" uint32_t LdbHev2RegisterPassV2(uint64_t owner, VkDevice device, const LdbPassV2* api) {
  using namespace dxvk::hev2pass;
  if (!owner || !device || !api || api->size < sizeof(*api) || api->version != 2 ||
      !api->record || !api->retired) return 0;
  std::lock_guard<std::mutex> lock(gate);
  for (const auto& s : slots) if (s.device == device) return 0;
  for (auto& s : slots) if (!s.device) {
    s = {device, owner, *api};
    registered.fetch_add(1, std::memory_order_release);
    return 1;
  }
  return 0;
}

extern "C" uint32_t LdbHev2ReleasePassV2(uint64_t owner, VkDevice device) {
  using namespace dxvk::hev2pass;
  if (!owner || !device) return 0;
  std::lock_guard<std::mutex> lock(gate);
  for (auto& s : slots) if (s.device == device && s.owner == owner) {
    s.draining = true;
    if (s.pending) return 2;
    s = {};
    registered.fetch_sub(1, std::memory_order_release);
    return 1;
  }
  return 0;
}

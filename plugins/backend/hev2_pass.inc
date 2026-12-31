// SPDX-License-Identifier: MIT
#include "ldb_pass.h"
#include <atomic>
#include <mutex>

namespace dxvk::hev2pass {
  static thread_local LdbOutputOrigin currentOrigin{};
  extern "C" void LdbHev2SetOriginV2(const uint64_t* f) {
    currentOrigin=f ? LdbOutputOrigin{f[0],f[1],f[2],f[3],f[4],f[5],f[6]} : LdbOutputOrigin{};
  }
  struct Slot {
    VkDevice device = VK_NULL_HANDLE;
    uint64_t owner = 0;
    LdbPassV2 api = {};
    uint32_t pending = 0;
    bool draining = false;
    uint32_t stages = LDB_PASS_FINAL;
    uint64_t epoch = 0;
    LdbSelectDrawV2 select=nullptr;
  };
  static Slot slots[32];
  static std::mutex gate;
  static std::atomic<uint32_t> registered{0};
  static uint64_t serial = 0;
  static uint64_t epoch = 0;
  static std::atomic<uint32_t> drawUsers{0};

  uint64_t selectDraw(DxvkDevice* device,uint64_t operation) {
    if (!drawUsers.load(std::memory_order_acquire)) return 0;
    std::unique_lock<std::mutex> lock(gate);
    for (auto& s : slots) {
      if (s.device!=device->vkd()->device() || s.draining || !(s.stages & 6u)) continue;
      if (!s.select) return s.epoch;
      // Keep the slot and callback data alive while dropping the registry lock.
      ++s.pending;
      lock.unlock();
      bool accept=false, fault=false;
      try { accept=s.select(s.api.context,operation)!=0; }
      catch (...) { fault=true; }
      lock.lock();
      --s.pending;
      s.draining |= fault;
      return accept && !s.draining ? s.epoch : 0;
    }
    return 0;
  }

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

  static void insert(DxvkDevice* device, DxvkCommandList* cmd, DxvkImage* src, uint64_t frame,
                     DxvkContext* ctx=nullptr, uint64_t operation=0, uint32_t stage=LDB_PASS_FINAL,
                     uint64_t selected=0, LdbOutputOrigin origin={}, VkImage target=VK_NULL_HANDLE) {
    if (!registered.load(std::memory_order_acquire)) return;
    const auto vk = device->vkd()->device();
    Slot* slot = nullptr;
    uint64_t token;
    {
      std::lock_guard<std::mutex> lock(gate);
      for (auto& s : slots)
        if (s.device == vk && !s.draining && s.pending < 64 &&
            (s.stages & stage) && (!ctx || s.epoch==selected)) { slot = &s; break; }
      if (!slot) return;
      ++slot->pending;
      token = ++serial;
    }

    if (ctx) {
      ctx->prepareHev2Read();
      auto objects=ctx->beginExternalRendering();
      cmd=objects.cmd.ptr();
      cmd->track(src,DxvkAccess::Read);
    }
    const auto& i = src->info();
    const LdbLinkedFrameV2 call{{{{token, frame, vk, src->handle(), i.format,
      i.extent, i.layout, i.usage, i.sampleCount},operation,stage,0},origin},target};
    VkCommandBuffer secondary = VK_NULL_HANDLE;
    try { secondary = slot->api.record(slot->api.context, &call.output.pass.base); }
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

  void drawBoundary(DxvkDevice* device,DxvkContext* ctx,uint64_t op,uint64_t selected,bool after) {
    auto* image=ctx->hev2Target();
    if (!image) return;
    const auto& i=image->info();
    if (i.numLayers!=1 || i.mipLevels!=1 || !i.layout || i.shared) return;
    insert(device,nullptr,image,0,ctx,op,after ? LDB_PASS_AFTER_DRAW : LDB_PASS_BEFORE_DRAW,selected);
  }
}

extern "C" uint32_t LdbHev2RegisterPassV2(uint64_t owner, VkDevice device, const LdbPassV2* api) {
  using namespace dxvk::hev2pass;
  if (!owner || !device || !api || api->size < sizeof(*api) || (api->version<2 || api->version>6) ||
      !api->record || !api->retired) return 0;
  uint32_t stages=LDB_PASS_FINAL;
  if (api->version>=3) {
    if (api->size<sizeof(LdbStagePassV2)) return 0;
    const auto* ext=reinterpret_cast<const LdbStagePassV2*>(api);
    if (!ext->stages || (ext->stages & ~7u) || ext->reserved) return 0;
    stages=ext->stages;
  }
  std::lock_guard<std::mutex> lock(gate);
  LdbSelectDrawV2 select=nullptr;
  if (api->version==6) {
    if (api->size<sizeof(LdbFilteredPassV2) || !(stages&6u)) return 0;
    select=reinterpret_cast<const LdbFilteredPassV2*>(api)->select;
    if (!select) return 0;
  }
  if (epoch==UINT64_MAX) return 0;
  for (const auto& s : slots) if (s.device == device) return 0;
  for (auto& s : slots) if (!s.device) {
    s = {device, owner, *api};
    s.epoch=++epoch;
    s.stages=stages;
    s.select=select;
    if (stages & 6u) drawUsers.fetch_add(1,std::memory_order_release);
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
    if (s.stages & 6u) drawUsers.fetch_sub(1,std::memory_order_release);
    s = {};
    registered.fetch_sub(1, std::memory_order_release);
    return 1;
  }
  return 0;
}

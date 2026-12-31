// SPDX-License-Identifier: MIT
// Include after CHECK and HEV2 GPU declarations, with VK_NO_PROTOTYPES.
#pragma once
#include "ldb_pass.h"
#include <atomic>

struct PassProbe {
  VkDevice device{};
  VkInstance instance{};
  PFN_vkGetInstanceProcAddr get{};
  LdbHev2ReleasePassFn detach{};
  VkCommandPool pool{};
  VkCommandBuffer secondary{},after{};
  uint64_t operation=0, rejected=0, accepted=0;
  static uint32_t selectDraw(void* ctx,uint64_t id) {
    auto& p=*static_cast<PassProbe*>(ctx);
    CHECK(id && !p.accepted);
    if (!p.rejected) { p.rejected=id; return 0; }
    p.accepted=id;
    return 1;
  }
  std::atomic<uint64_t> nativeRender{0};
  bool draw=false;
  VkBuffer buffer{};
  VkDeviceMemory memory{};
  std::atomic<uint32_t> recorded{0}, completed{0};
  std::atomic<uint64_t> submittedTokens{0}, completedTokens{0};
  static constexpr uint64_t owner = 0x50535332u;
  static constexpr uint32_t marker = 0x4c444232u;

  static VkCommandBuffer record(void* ctx, const LdbPassFrameV2* f) {
    auto& p = *static_cast<PassProbe*>(ctx);
    CHECK(f && f->token && f->device == p.device && f->image);
    auto cmd=p.secondary;
    if (p.draw) {
      const auto& e=*reinterpret_cast<const LdbStageFrameV2*>(f);
      CHECK(!f->frameId && e.operation);
      if (!p.operation) {
        CHECK(e.stage==LDB_PASS_BEFORE_DRAW);
        p.operation=e.operation;
      } else {
        CHECK(e.stage==LDB_PASS_AFTER_DRAW && e.operation==p.operation && p.recorded==1);
        cmd=p.after;
      }
    } else {
      CHECK(f->frameId);
      const auto& o=reinterpret_cast<const LdbOutputFrameV2*>(f)->origin;
      if (o.mode) {
        CHECK(o.deviceId==1 && o.presentId && o.deviceGeneration && o.renderFrameId);
        CHECK(hev2_wsi_probe::tracker.link(*reinterpret_cast<const LdbLinkedFrameV2*>(f)));
        if (o.commandUid==2 && o.mode==1) p.nativeRender=o.renderFrameId;
      }
    }
    CHECK(f->format != VK_FORMAT_UNDEFINED && f->layout != VK_IMAGE_LAYOUT_UNDEFINED);
    CHECK(f->extent.width == 64 && f->extent.height == 64);
    p.submittedTokens.fetch_xor(f->token);
    ++p.recorded;
    return cmd;
  }

  static void retired(void* ctx, uint64_t token, uint32_t done) {
    auto& p = *static_cast<PassProbe*>(ctx);
    CHECK(token && done == 1);
    p.completedTokens.fetch_xor(token);
    ++p.completed;
  }

#define PASS_VK(name) reinterpret_cast<PFN_##name>(get(instance,#name))
  void start(HMODULE module, const LDBGpuContext* c,bool staged=false) {
    draw=staged;
    auto attach = reinterpret_cast<LdbHev2RegisterPassFn>(GetProcAddress(module,"LdbHev2RegisterPassV2"));
    detach = reinterpret_cast<LdbHev2ReleasePassFn>(GetProcAddress(module,"LdbHev2ReleasePassV2"));
    CHECK(attach && detach);
    instance = static_cast<VkInstance>(c->instance);
    device = static_cast<VkDevice>(c->device);
    get = reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
    VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    b.size = 2*sizeof(marker);
    b.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    CHECK(!PASS_VK(vkCreateBuffer)(device,&b,nullptr,&buffer));
    VkMemoryRequirements req{};
    PASS_VK(vkGetBufferMemoryRequirements)(device,buffer,&req);
    VkPhysicalDeviceMemoryProperties mem{};
    PASS_VK(vkGetPhysicalDeviceMemoryProperties)(static_cast<VkPhysicalDevice>(c->physicalDevice),&mem);
    VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    alloc.allocationSize = req.size;
    constexpr auto flags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    while (alloc.memoryTypeIndex < mem.memoryTypeCount &&
           (!(req.memoryTypeBits & (1u << alloc.memoryTypeIndex)) ||
            (mem.memoryTypes[alloc.memoryTypeIndex].propertyFlags & flags) != flags))
      ++alloc.memoryTypeIndex;
    CHECK(alloc.memoryTypeIndex < mem.memoryTypeCount);
    CHECK(!PASS_VK(vkAllocateMemory)(device,&alloc,nullptr,&memory));
    CHECK(!PASS_VK(vkBindBufferMemory)(device,buffer,memory,0));
    void* data = nullptr;
    CHECK(!PASS_VK(vkMapMemory)(device,memory,0,2*sizeof(marker),0,&data));
    static_cast<uint32_t*>(data)[0]=static_cast<uint32_t*>(data)[1]=0;
    PASS_VK(vkUnmapMemory)(device,memory);
    VkCommandPoolCreateInfo p{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    p.queueFamilyIndex = c->queueFamily;
    CHECK(!PASS_VK(vkCreateCommandPool)(device,&p,nullptr,&pool));
    VkCommandBufferAllocateInfo ai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    ai.commandPool = pool;
    ai.level = VK_COMMAND_BUFFER_LEVEL_SECONDARY;
    ai.commandBufferCount = 1;
    CHECK(!PASS_VK(vkAllocateCommandBuffers)(device,&ai,&secondary));
    VkCommandBufferInheritanceInfo inherit{VK_STRUCTURE_TYPE_COMMAND_BUFFER_INHERITANCE_INFO};
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    begin.flags = VK_COMMAND_BUFFER_USAGE_SIMULTANEOUS_USE_BIT;
    begin.pInheritanceInfo = &inherit;
    CHECK(!PASS_VK(vkBeginCommandBuffer)(secondary,&begin));
    PASS_VK(vkCmdFillBuffer)(secondary,buffer,0,2*sizeof(marker),marker);
    VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    host.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
    host.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
    PASS_VK(vkCmdPipelineBarrier)(secondary,VK_PIPELINE_STAGE_TRANSFER_BIT,
      VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,0,nullptr);
    CHECK(!PASS_VK(vkEndCommandBuffer)(secondary));
    const LdbPassV2 api{sizeof(LdbPassV2),2,this,record,retired};
    if (draw) {
      CHECK(!PASS_VK(vkAllocateCommandBuffers)(device,&ai,&after));
      CHECK(!PASS_VK(vkBeginCommandBuffer)(after,&begin));
      PASS_VK(vkCmdFillBuffer)(after,buffer,4,4,marker+1);
      PASS_VK(vkCmdPipelineBarrier)(after,VK_PIPELINE_STAGE_TRANSFER_BIT,
        VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,0,nullptr);
      CHECK(!PASS_VK(vkEndCommandBuffer)(after));
      LdbStagePassV2 ext{{sizeof(LdbStagePassV2),3,this,record,retired},0,0};
      CHECK(!attach(owner,device,&ext.base));
      ext.stages=LDB_PASS_BEFORE_DRAW|LDB_PASS_AFTER_DRAW;
      LdbFilteredPassV2 filter{ext,nullptr};
      filter.stages.base.version=6;
      filter.stages.base.size=sizeof(filter);
      CHECK(!attach(owner,device,&filter.stages.base));
      filter.select=selectDraw;
      CHECK(attach(owner,device,&filter.stages.base)==1);
    } else {
      LdbStagePassV2 linked{{sizeof(LdbStagePassV2),5,this,record,retired},LDB_PASS_FINAL,0};
      CHECK(attach(owner,device,&linked.base)==1);
    }
    CHECK(attach(owner+1,device,&api) == 0);
    CHECK(detach(owner+1,device) == 0);
  }

  void finish() {
    const auto end = GetTickCount64() + 5000;
    while (!recorded.load() && GetTickCount64() < end) Sleep(1);
    uint32_t result = detach(owner,device);
    while (result == 2 && GetTickCount64() < end) {
      Sleep(1);
      result = detach(owner,device);
    }
    CHECK(result == 1 && recorded.load() && recorded.load() == completed.load());
    CHECK(submittedTokens.load() == completedTokens.load());
    void* data = nullptr;
    CHECK(!PASS_VK(vkMapMemory)(device,memory,0,2*sizeof(marker),0,&data));
    CHECK(*static_cast<uint32_t*>(data) == marker);
    if (draw) {
      CHECK(recorded==2 && static_cast<uint32_t*>(data)[1]==marker+1);
      std::printf("HEV2_DRAW_STAGE_PASS operation=%llu retired=2 markers=2\n",operation);
    }
    PASS_VK(vkUnmapMemory)(device,memory);
    PASS_VK(vkDestroyCommandPool)(device,pool,nullptr);
    PASS_VK(vkDestroyBuffer)(device,buffer,nullptr);
    PASS_VK(vkFreeMemory)(device,memory,nullptr);
    std::printf("HEV2_PASS_NATIVE_OK marker=%08x recorded=%u retired=%u\n",
      marker,recorded.load(),completed.load());
  }
#undef PASS_VK
};

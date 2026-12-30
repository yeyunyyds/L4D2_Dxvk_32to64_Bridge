// SPDX-License-Identifier: MIT
#pragma once
#include <vulkan/vulkan_core.h>

// For plugin-owned exclusive images in GENERAL. Record the release on
// 'from' and acquire on 'to', separated by a semaphore dependency at
// ALL_COMMANDS. Reverse the families to hand the same range back.
// Same-family queues need the semaphore but no family ownership barrier.
namespace ldb {
struct ImageHandoff {
  VkImageMemoryBarrier release{}, acquire{};
  bool transfer=false;
  ImageHandoff(VkImage image,VkImageSubresourceRange range,uint32_t from,uint32_t to) {
    if (from==to) return;
    transfer=true;
    release.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER;
    release.oldLayout=release.newLayout=VK_IMAGE_LAYOUT_GENERAL;
    release.srcQueueFamilyIndex=from;
    release.dstQueueFamilyIndex=to;
    release.image=image;
    release.subresourceRange=range;
    acquire=release;
    release.srcAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
    acquire.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
  }
  void record(PFN_vkCmdPipelineBarrier barrier,VkCommandBuffer src,VkCommandBuffer dst) const {
    if (!transfer) return;
    constexpr auto all=VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
    barrier(src,all,all,0,0,nullptr,0,nullptr,1,&release);
    barrier(dst,all,all,0,0,nullptr,0,nullptr,1,&acquire);
  }
};
}

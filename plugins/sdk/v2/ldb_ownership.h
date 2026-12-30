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

// LDB_GPU_BORROW_V2. Record begin before the consumer read, end afterwards.
// All four distinct primary command buffers must be recording. Submit only
// one consumer path. Rescue uses identical layout transitions without a read.
namespace ldb {
class BorrowBarriers {
  ImageHandoff outbound, inbound;
  static constexpr VkImageSubresourceRange full{VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
  static void emit(PFN_vkCmdPipelineBarrier fn,VkCommandBuffer cmd,const VkImageMemoryBarrier& b) {
    constexpr auto all=VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
    fn(cmd,all,all,0,0,nullptr,0,nullptr,1,&b);
  }
public:
  BorrowBarriers(VkImage image,VkImageLayout original,uint32_t graphics,uint32_t compute)
  : outbound(image,full,graphics,compute),inbound(image,full,compute,graphics) {
    outbound.release.oldLayout=outbound.acquire.oldLayout=original;
    inbound.release.newLayout=inbound.acquire.newLayout=original;
    outbound.acquire.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT;
    inbound.release.srcAccessMask=VK_ACCESS_MEMORY_READ_BIT;
  }
  bool begin(PFN_vkCmdPipelineBarrier fn,VkCommandBuffer graphics,VkCommandBuffer consumer,
             VkCommandBuffer rescue) const {
    if (!outbound.transfer || !outbound.release.image || !outbound.release.oldLayout ||
        !fn || !graphics || !consumer || !rescue ||
        graphics==consumer || graphics==rescue || consumer==rescue) return false;
    outbound.record(fn,graphics,consumer);
    emit(fn,rescue,outbound.acquire);
    return true;
  }
  // Consumer read uses GENERAL. Do not change layout in the read commands.
  void end(PFN_vkCmdPipelineBarrier fn,VkCommandBuffer consumer,VkCommandBuffer rescue,
           VkCommandBuffer reacquire) const {
    emit(fn,rescue,inbound.release);
    inbound.record(fn,consumer,reacquire);
  }
};
}

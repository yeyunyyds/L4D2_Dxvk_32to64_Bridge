// SPDX-License-Identifier: MIT
#include "ldb_ownership.h"
#include <cassert>
#include <cstdio>
static unsigned steps;
static VkCommandBuffer graphics=reinterpret_cast<VkCommandBuffer>(uintptr_t(1));
static VkCommandBuffer compute=reinterpret_cast<VkCommandBuffer>(uintptr_t(2));
static VkImage snapshot=reinterpret_cast<VkImage>(uintptr_t(3));
static VKAPI_ATTR void VKAPI_CALL checkBarrier(VkCommandBuffer cmd,
    VkPipelineStageFlags src,VkPipelineStageFlags dst,VkDependencyFlags,
    uint32_t,const VkMemoryBarrier*,uint32_t,const VkBufferMemoryBarrier*,
    uint32_t n,const VkImageMemoryBarrier* b) {
  assert(n==1 && b->image==snapshot && steps<4);
  assert(cmd==((steps==0 || steps==3) ? graphics : compute));
  assert(src==VK_PIPELINE_STAGE_ALL_COMMANDS_BIT && dst==src);
  assert(b->srcQueueFamilyIndex==(steps<2 ? 3u : 5u));
  assert(b->dstQueueFamilyIndex==(steps<2 ? 5u : 3u));
  assert(b->oldLayout==VK_IMAGE_LAYOUT_GENERAL && b->newLayout==b->oldLayout);
  assert(b->subresourceRange.baseMipLevel==1 && b->subresourceRange.baseArrayLayer==2);
  assert((steps%2) ? (!b->srcAccessMask && b->dstAccessMask) : (b->srcAccessMask && !b->dstAccessMask));
  ++steps;
}
static VkCommandBuffer rescue=reinterpret_cast<VkCommandBuffer>(uintptr_t(4));
static VkCommandBuffer back=reinterpret_cast<VkCommandBuffer>(uintptr_t(5));
static unsigned legs;
static VKAPI_ATTR void VKAPI_CALL capture(VkCommandBuffer cmd,VkPipelineStageFlags src,
    VkPipelineStageFlags dst,VkDependencyFlags,uint32_t,const VkMemoryBarrier*,uint32_t,
    const VkBufferMemoryBarrier*,uint32_t n,const VkImageMemoryBarrier* b) {
  VkCommandBuffer order[]={graphics,compute,rescue,rescue,compute,back};
  assert(legs<6 && cmd==order[legs] && n==1 && b->image==snapshot);
  assert(src==VK_PIPELINE_STAGE_ALL_COMMANDS_BIT && dst==src);
  assert(b->srcQueueFamilyIndex==(legs<3 ? 3u : 5u));
  assert(b->dstQueueFamilyIndex==(legs<3 ? 5u : 3u));
  assert(b->oldLayout==(legs<3 ? VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL : VK_IMAGE_LAYOUT_GENERAL));
  assert(b->newLayout==(legs<3 ? VK_IMAGE_LAYOUT_GENERAL : VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL));
  assert(!b->subresourceRange.baseMipLevel && !b->subresourceRange.baseArrayLayer);
  assert(b->subresourceRange.levelCount==1 && b->subresourceRange.layerCount==1);
  ++legs;
}
int main() {
  ldb::BorrowBarriers borrowed(snapshot,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,3,5);
  assert(!borrowed.begin(capture,graphics,compute,compute));
  assert(borrowed.begin(capture,graphics,compute,rescue));
  borrowed.end(capture,compute,rescue,back);
  assert(legs==6);
  std::puts("HEV2_BORROW_BARRIERS_MOCK_PASS normal and empty rescue");
  VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT,1,1,2,1};
  ldb::ImageHandoff(snapshot,range,3,3).record(checkBarrier,graphics,compute);
  assert(!steps);
  ldb::ImageHandoff(snapshot,range,3,5).record(checkBarrier,graphics,compute);
  ldb::ImageHandoff(snapshot,range,5,3).record(checkBarrier,compute,graphics);
  assert(steps==4);
  std::puts("HEV2_BARRIER_MOCK_PASS 3->5->3 steps=4");
}

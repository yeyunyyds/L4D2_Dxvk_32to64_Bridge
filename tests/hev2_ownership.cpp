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
int main() {
  VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT,1,1,2,1};
  ldb::ImageHandoff(snapshot,range,3,3).record(checkBarrier,graphics,compute);
  assert(!steps);
  ldb::ImageHandoff(snapshot,range,3,5).record(checkBarrier,graphics,compute);
  ldb::ImageHandoff(snapshot,range,5,3).record(checkBarrier,compute,graphics);
  assert(steps==4);
  std::puts("HEV2_BARRIER_MOCK_PASS 3->5->3 steps=4");
}

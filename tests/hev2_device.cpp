// SPDX-License-Identifier: MIT
#include <cassert>
#include <cstdint>
enum { VK_QUEUE_GRAPHICS_BIT=1, VK_QUEUE_COMPUTE_BIT=2,
       VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO=2 };
struct VkDeviceQueueCreateInfo {
  uint32_t sType;
  const void* pNext;
  uint32_t flags,queueFamilyIndex,queueCount;
  const float* pQueuePriorities;
};
struct VkDeviceCreateInfo {
  uint32_t queueCreateInfoCount;
  const VkDeviceQueueCreateInfo* pQueueCreateInfos;
  uint32_t enabledExtensionCount;
  const char* const* ppEnabledExtensionNames;
};
struct Family { uint32_t queueFlags, queueCount; };
#include "hev2_device.h"
#include "hev2_exports.inc"

int main() {
  float priority=1;
  VkDeviceQueueCreateInfo base{2,nullptr,0,0,1,&priority};
  const char* ext="VK_EXT_calibrated_timestamps";
  VkDeviceCreateInfo info{1,&base,1,&ext};
  std::vector<Family> families{{3,2},{2,1}};
  auto supports=[](const char* s){return !std::strstr(s,"external_memory");};
  ldb_device::Plan disabled(info,families,supports,true);
  assert(!disabled.active && !disabled.changed);
  assert(!LdbHev2RequestDeviceV2(0,1) && !LdbHev2RequestDeviceV2(1,64));
  for(unsigned i=1;i<=3;++i) assert(LdbHev2RequestDeviceV2(i,31));
  ldb_device::Plan plan(info,families,supports,true);
  assert(plan.changed && plan.candidate.enabledExtensionCount==2);
  assert(plan.queues.size()==2 && plan.queues[0].queueCount==2);
  assert(base.queueCount==1 && info.enabledExtensionCount==1);
  assert(plan.queues[0].pQueuePriorities[1]==1.0f);
  int q[2]={};
  auto fetch=[&](unsigned family,unsigned index){
    assert(family+index==1);
    return q+family;
  };
  plan.publish(&info,fetch);
  LdbHev2DeviceGrant g{};
  assert(!LdbHev2QueryDeviceV2(1,&info,&g));
  g.size=sizeof(g);
  assert(LdbHev2QueryDeviceV2(1,&info,&g) && g.queue==q+1 && g.flags==23);
  assert(LdbHev2QueryDeviceV2(2,&info,&g) && g.queue==q && g.flags==23);
  assert(LdbHev2QueryDeviceV2(3,&info,&g) && !g.queue && g.flags==22);
  assert(!LdbHev2QueryDeviceV2(4,&info,&g));
  ldb_device::retire(&info);
  assert(!LdbHev2QueryDeviceV2(1,&info,&g));
  plan.active=false; // fallback on native create failure
  plan.publish(&info,fetch);
  assert(!LdbHev2QueryDeviceV2(1,&info,&g));
  for(unsigned i=1;i<=3;++i) assert(LdbHev2RequestDeviceV2(i,0));
  families={{3,1}};
  assert(LdbHev2RequestDeviceV2(1,1|LDB_DEVICE_WORKER));
  ldb_device::Plan exhausted(info,families,supports,true);
  assert(!exhausted.changed && exhausted.active);
  exhausted.publish(&info,fetch);
  assert(LdbHev2QueryDeviceV2(1,&info,&g) && g.flags==LDB_DEVICE_WORKER && !g.queue);
  assert(ldb_device::workerEnabled(&info));
  ldb_device::retire(&info);
  assert(!ldb_device::workerEnabled(&info));
}

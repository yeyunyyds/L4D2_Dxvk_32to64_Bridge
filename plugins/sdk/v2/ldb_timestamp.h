// SPDX-License-Identifier: MIT
#pragma once
#include <vulkan/vulkan.h>
#include <stdint.h>

// One pair per in-flight primary, outside render passes. Only read after
// the submission token completes successfully. Never reset/reuse a live pair.
// Valid for intervals shorter than one counter wrap. Destroy before device loss
// teardown. Host frame IDs and display timestamps are independent of this clock.
namespace ldb {
struct TimestampPair {
  VkQueryPool pool{};
  uint32_t bits=0;
  double period=0;
  TimestampPair()=default;
  TimestampPair(const TimestampPair&)=delete;
  TimestampPair& operator=(const TimestampPair&)=delete;
  VkResult create(VkDevice d,const VkQueueFamilyProperties& q,
      const VkPhysicalDeviceProperties& p,PFN_vkCreateQueryPool fn) {
    if (pool || !fn || !q.timestampValidBits || q.timestampValidBits>64 ||
        !(q.queueFlags & VK_QUEUE_GRAPHICS_BIT) || !(p.limits.timestampPeriod>0))
      return VK_ERROR_FEATURE_NOT_PRESENT;
    VkQueryPoolCreateInfo ci{};
    ci.sType=VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO;
    ci.queryType=VK_QUERY_TYPE_TIMESTAMP;
    ci.queryCount=2;
    VkQueryPool tmp{};
    auto result=fn(d,&ci,nullptr,&tmp);
    if (result==VK_SUCCESS) {
      pool=tmp; bits=q.timestampValidBits; period=p.limits.timestampPeriod;
    }
    return result;
  }
  void begin(VkCommandBuffer cmd,PFN_vkCmdResetQueryPool reset,PFN_vkCmdWriteTimestamp write) const {
    reset(cmd,pool,0,2);
    write(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,pool,0);
  }
  void end(VkCommandBuffer cmd,PFN_vkCmdWriteTimestamp write) const {
    write(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,pool,1);
  }
  VkResult read(VkDevice d,PFN_vkGetQueryPoolResults fn,double& ns) const {
    if (!pool || !fn) return VK_ERROR_FEATURE_NOT_PRESENT;
    uint64_t values[2]{};
    auto result=fn(d,pool,0,2,sizeof(values),values,sizeof(uint64_t),VK_QUERY_RESULT_64_BIT);
    if (result==VK_SUCCESS)
      ns=double((values[1]-values[0]) & (UINT64_MAX >> (64-bits)))*period;
    return result;
  }
  void destroy(VkDevice d,PFN_vkDestroyQueryPool fn) {
    if (pool) fn(d,pool,nullptr);
    pool=VK_NULL_HANDLE;
  }
};
}

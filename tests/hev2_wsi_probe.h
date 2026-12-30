// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include "ldb_wsi.h"

// Real pass-through provider used only in the software raster test.
namespace hev2_wsi_probe {
struct Counters {
  std::atomic<unsigned> created{}, enumerated{}, acquired{}, presented{}, destroyed{};
};
inline Counters counts;
inline LdbHev2ReleaseWsiFn releaseWsi;
constexpr uint64_t owner=123;
inline void start(HMODULE module) {
  auto reg=reinterpret_cast<LdbHev2RegisterWsiFn>(GetProcAddress(module,"LdbHev2RegisterWsiV2"));
  releaseWsi=reinterpret_cast<LdbHev2ReleaseWsiFn>(GetProcAddress(module,"LdbHev2ReleaseWsiV2"));
  CHECK(reg && releaseWsi);
  const LdbWsiProviderV2 api{
    sizeof(LdbWsiProviderV2),2,&counts,
    [](void* arg,PFN_vkCreateSwapchainKHR f,VkDevice d,const VkSwapchainCreateInfoKHR* info,
       const VkAllocationCallbacks* a,VkSwapchainKHR* out) {
      auto result=f(d,info,a,out);
      if (result==VK_SUCCESS) ++static_cast<Counters*>(arg)->created;
      return result;
    },
    [](void* arg,PFN_vkGetSwapchainImagesKHR f,VkDevice d,VkSwapchainKHR s,
       uint32_t* size,VkImage* images) {
      auto result=f(d,s,size,images);
      if (result==VK_SUCCESS && images && *size) ++static_cast<Counters*>(arg)->enumerated;
      return result;
    },
    [](void* arg,PFN_vkAcquireNextImageKHR f,VkDevice d,VkSwapchainKHR s,uint64_t timeout,
       VkSemaphore sem,VkFence fence,uint32_t* index) {
      auto result=f(d,s,timeout,sem,fence,index);
      if (result==VK_SUCCESS || result==VK_SUBOPTIMAL_KHR) ++static_cast<Counters*>(arg)->acquired;
      return result;
    },
    [](void* arg,PFN_vkQueuePresentKHR f,VkQueue q,const VkPresentInfoKHR* info) {
      auto result=f(q,info);
      if (result==VK_SUCCESS || result==VK_SUBOPTIMAL_KHR) ++static_cast<Counters*>(arg)->presented;
      return result;
    },
    [](void* arg,PFN_vkDestroySwapchainKHR f,VkDevice d,VkSwapchainKHR s,const VkAllocationCallbacks* a) {
      f(d,s,a);
      if (s) ++static_cast<Counters*>(arg)->destroyed;
    }
  };
  CHECK(reg(owner,&api)==1);
  CHECK(reg(owner+1,&api)==0 && releaseWsi(owner+1)==0);
}
inline void finish() {
  const auto limit=GetTickCount64()+5000;
  auto rc=releaseWsi(owner);
  while (rc==2 && GetTickCount64()<limit) {
    Sleep(1);
    rc=releaseWsi(owner);
  }
  std::printf("HEV2 WSI created=%u enumerated=%u acquired=%u presented=%u destroyed=%u release=%u\n",
      counts.created.load(),counts.enumerated.load(),counts.acquired.load(),counts.presented.load(),
      counts.destroyed.load(),rc);
  CHECK(rc==1 && counts.created.load() && counts.enumerated.load());
  CHECK(counts.created.load()==counts.destroyed.load());
  CHECK(counts.acquired.load()>=counts.presented.load() && counts.presented.load()>0);
  std::puts("HEV2_WSI_PASS");
}
}

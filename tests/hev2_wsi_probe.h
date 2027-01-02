// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include "ldb_display.h"

// Real pass-through provider used only in the software raster test.
namespace hev2_wsi_probe {
struct Counters {
  std::atomic<unsigned> created{}, enumerated{}, acquired{}, presented{}, destroyed{};
};
inline Counters counts;
inline ldb::DisplayTracker tracker;
inline std::atomic<unsigned> linked{},nativeLinks{},workerLinks{},replacementLinks{};
inline std::atomic<uint64_t> workerParent{0},workerRender{0},replacedParent{0};
inline LdbHev2ReleaseWsiFn releaseWsi;
constexpr uint64_t owner=123;
// In-process adapter for the ordered transport. All dispatch, final blit and
// provider callbacks downstream of Submit use the production implementations.
constexpr uint64_t nativeClient=0x100000002ull,workerClient=0x200000002ull;
struct MarkerStream final : ldb_extension::IStream {
  IDirect3DDevice9* dev;
  explicit MarkerStream(IDirect3DDevice9* device):dev(device) {}
  HRESULT STDMETHODCALLTYPE QueryInterface(REFIID,void** out) override {
    if (out) *out=nullptr;
    return E_NOINTERFACE;
  }
  ULONG STDMETHODCALLTYPE AddRef() override { return 2; }
  ULONG STDMETHODCALLTYPE Release() override { return 1; }
  HRESULT STDMETHODCALLTYPE Activate(uint32_t) override { return E_NOTIMPL; }
  HRESULT STDMETHODCALLTYPE Submit(uint32_t channel,uint32_t type,const void* data,uint32_t size) override {
    // Deliberately reuse the same command UID for both markers.
    ldb_host::dispatchMessage(1,dev,99,channel,type,data,size);
    return S_OK;
  }
};
inline void marker(IDirect3DDevice9* device,uint64_t id) {
  ldb_host::Plugin sink{};
  sink.enabled=true;
  sink.api.onMessage=[](const LDBMessageV2* m) {
    CHECK(m->uid==99 && tracker.clientMessage(*m,41,22));
  };
  CHECK(ldb_host::routes.emplace(41,ldb_host::Route{false,{&sink}}).second);
  ++ldb_host::receivers;
  MarkerStream stream(device);
  CHECK(ldb_extension::SubmitFrame(&stream,41,22,0)==E_INVALIDARG);
  CHECK(ldb_extension::SubmitFrame(&stream,41,22,id)==S_OK);
  --ldb_host::receivers;
  ldb_host::routes.erase(41);
}
inline void start(HMODULE module) {
  auto reg=reinterpret_cast<LdbHev2RegisterWsiFn>(GetProcAddress(module,"LdbHev2RegisterWsiV2"));
  releaseWsi=reinterpret_cast<LdbHev2ReleaseWsiFn>(GetProcAddress(module,"LdbHev2ReleaseWsiV2"));
  CHECK(reg && releaseWsi);
  const LdbWsiProviderV2 api{
    sizeof(LdbWsiProviderV2),2,&counts,
    [](void* arg,PFN_vkCreateSwapchainKHR f,VkDevice d,const VkSwapchainCreateInfoKHR* info,
       const VkAllocationCallbacks* a,VkSwapchainKHR* out) {
      auto result=f(d,info,a,out);
      if (result==VK_SUCCESS) {
        CHECK(tracker.created(*out));
        ++static_cast<Counters*>(arg)->created;
      }
      return result;
    },
    [](void* arg,PFN_vkGetSwapchainImagesKHR f,VkDevice d,VkSwapchainKHR s,
       uint32_t* size,VkImage* images) {
      auto result=f(d,s,size,images);
      if (result==VK_SUCCESS && images && *size) {
        CHECK(tracker.images(d,s,*size,images));
        ++static_cast<Counters*>(arg)->enumerated;
      }
      return result;
    },
    [](void* arg,PFN_vkAcquireNextImageKHR f,VkDevice d,VkSwapchainKHR s,uint64_t timeout,
       VkSemaphore sem,VkFence fence,uint32_t* index) {
      auto result=f(d,s,timeout,sem,fence,index);
      if (result==VK_SUCCESS || result==VK_SUBOPTIMAL_KHR) {
        CHECK(tracker.acquired(s,*index).acquireId);
        ++static_cast<Counters*>(arg)->acquired;
      }
      return result;
    },
    [](void* arg,PFN_vkQueuePresentKHR f,VkQueue q,const VkPresentInfoKHR* info) {
      for (uint32_t i=0;i<info->swapchainCount;++i) {
        auto id=tracker.presenting(info->pSwapchains[i],info->pImageIndices[i]);
        CHECK(id.presentId>id.acquireId && id.acquireId>id.swapchainGeneration);
        if (id.origin.mode==1) {
          CHECK(id.origin.presentId && id.source.outputFrameId && id.source.renderFrameId);
          CHECK(id.origin.commandUid==2 || id.origin.commandUid==55 || id.origin.commandUid==56);
          if (id.origin.commandUid==2) CHECK(id.source.clientFrameId==nativeClient);
          if (id.origin.commandUid==55) {
            CHECK(id.source.clientFrameId==workerClient);
            workerParent=id.origin.presentId;
            workerRender=id.source.renderFrameId;
          }
          ++nativeLinks;
        }
        if (id.origin.mode==3) {
          CHECK(id.source.clientFrameId==workerClient);
          CHECK(id.origin.commandUid==55 && id.origin.presentId==workerParent.load());
          CHECK(id.source.renderFrameId==workerRender.load() && id.source.outputFrameId);
          CHECK(id.origin.revision==0 || id.origin.revision==2);
          if (id.origin.revision==2) {
            replacedParent=id.origin.presentId;
            ++replacementLinks;
          } else CHECK(replacedParent.load()!=id.origin.presentId);
          ++workerLinks;
        }
        ++linked;
      }
      auto result=f(q,info);
      if (result==VK_SUCCESS || result==VK_SUBOPTIMAL_KHR) ++static_cast<Counters*>(arg)->presented;
      return result;
    },
    [](void* arg,PFN_vkDestroySwapchainKHR f,VkDevice d,VkSwapchainKHR s,const VkAllocationCallbacks* a) {
      tracker.retiring(s);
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
  CHECK(linked.load()>=counts.presented.load());
  std::printf("HEV2_DISPLAY_ID_PASS attempts=%u\n",linked.load());
  CHECK(nativeLinks.load()>=3 && workerLinks.load()>replacementLinks.load() && replacementLinks.load());
  std::printf("HEV2_WORKER_ORIGIN_PASS linked=%u replacements=%u\n",workerLinks.load(),replacementLinks.load());
  std::printf("HEV2_WSI_ORIGIN_PASS native=%u\n",nativeLinks.load());
  std::puts("HEV2_MARKER_ROUTE_PASS in-process transport, native and worker UID reuse");
  std::puts("HEV2_WSI_PASS");
}
}

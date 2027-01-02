// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <thread>

namespace worker_probe {
inline void* surfaces[2]{};
inline std::atomic<unsigned> calls{0};
inline DWORD fifo=0;
inline decltype(LDBPresentCallV2::updateWorker) publish=nullptr;
inline uint64_t sourceId=0;
inline std::atomic<void*> replacement{nullptr};
inline std::atomic<unsigned> switched{0};
inline LDBOutputSurfaceV2 nativeOutput=nullptr;
inline void* expectedSwapchain=nullptr;
inline int32_t output(void* device,void* rt) {
  CHECK(GetCurrentThreadId()!=fifo);
  const bool updated=rt==replacement.load();
  if (!updated) CHECK(!switched.load() && rt==surfaces[calls.load()%2]);
  auto hr=nativeOutput(device,rt);
  if (!hr) { ++calls; if (updated) ++switched; }
  return hr;
}
inline void owner(const LDBPresentCallV2* call) {
  CHECK(call->swapchain==expectedSwapchain);
  publish=call->updateWorker;
  sourceId=call->presentId;
  CHECK(publish && call->scheduleIdle);
  CHECK(call->scheduleWorker && call->scheduleWorker(call->scheduleContext,5,surfaces,2));
  CHECK(!call->scheduleWorker(call->scheduleContext,5,surfaces,2));
  CHECK(call->presentOnce(call->context)==S_OK);
}
inline void run(HMODULE mod,IDirect3DDevice9* dev,IDirect3DSurface9* first,LDBOutputSurfaceV2 fn,
                IDirect3DSwapChain9* chain=nullptr) {
  using namespace ldb_host;
  fifo=GetCurrentThreadId();
  calls=0;
  switched=0;
  replacement=nullptr;
  publish=nullptr;
  sourceId=0;
  expectedSwapchain=chain;
  pinOutput=reinterpret_cast<PinOutput>(GetProcAddress(mod,"LdbHev2PinOutputV2"));
  dropOutput=[](void* rt){static_cast<IDirect3DSurface9*>(rt)->Release();};
  CHECK(pinOutput);
  outputSurface=output;
  nativeOutput=fn;
  IDirect3DSurface9 *second=nullptr,*back=nullptr;
  CHECK(dev->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&back)==S_OK);
  CHECK(!pinOutput(dev,back));
  back->Release();
  CHECK(dev->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&second,nullptr)==S_OK);
  CHECK(dev->ColorFill(second,nullptr,0xff5588cc)==S_OK);
  surfaces[0]=first; surfaces[1]=second;
  unsigned native=0;
  auto present=[&]{
    ++native;
    return chain ? chain->Present(nullptr,nullptr,nullptr,nullptr,0)
                 : dev->Present(nullptr,nullptr,nullptr,nullptr);
  };
  CHECK(routePresent(owner,1,55,dev,chain,0,present,[]{CHECK(false);})==S_OK);
  CHECK(native==1 && workerArmed && !idle.callback);
  CHECK(dev->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&back)==S_OK);
  auto& counter=hev2_wsi_probe::counts.presented;
  const unsigned start=counter.load();
  auto deadline=GetTickCount64()+8000;
  unsigned consumed=0;
  // Drive the FIFO-ready branch continuously. No idle tick, new game
  // Present or source update. Exercise the real DXVK lock on each command.
  while (counter.load()<start+8 && GetTickCount64()<deadline) {
    auto ready=idlePeek(100,[](uint32_t){return true;},[](){return GetTickCount64();},[]{return false;});
    DWORD state=0;
    CHECK(ready && dev->GetRenderState(D3DRS_CULLMODE,&state)==D3D_OK);
    ++consumed;
    if (!(consumed%128)) std::this_thread::yield();
  }
  const unsigned busy=counter.load()-start;
  CHECK(busy>=8 && calls.load()>=4 && consumed>0);
  IDirect3DSurface9* fresh=nullptr;
  CHECK(dev->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&fresh,nullptr)==S_OK);
  CHECK(dev->ColorFill(fresh,nullptr,0xff13579b)==S_OK);
  replacement=fresh;
  std::thread producer([&]{
    void* list[]={fresh,back};
    CHECK(!publish(sourceId+1,1,list,1));
    CHECK(!publish(sourceId,1,list,2));
    CHECK(publish(sourceId,2,list,1));
    CHECK(!publish(sourceId,2,list,1) && !publish(sourceId,1,list,1));
  });
  producer.join();
  fresh->Release(); // Host now owns the live reference
  const unsigned quietStart=counter.load();
  deadline=GetTickCount64()+8000;
  while (counter.load()<quietStart+6 && GetTickCount64()<deadline) Sleep(1);
  const unsigned quiet=counter.load()-quietStart;
  CHECK(quiet>=6 && native==1 && switched.load()>=3);
  IDirect3DSurface9* next=nullptr;
  CHECK(dev->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&next)==S_OK && next==back);
  next->Release(); back->Release();
  CHECK(routePresent(nullptr,1,56,dev,chain,0,present,[]{CHECK(false);})==S_OK);
  const unsigned finalCount=calls.load();
  Sleep(25);
  CHECK(!workerArmed && native==2 && finalCount==calls.load());
  CHECK(!publish(sourceId,3,surfaces,2));
  std::printf("HEV2_DYNAMIC_PASS fresh=%u stale=0 native=%u\n",switched.load(),native);
  second->Release();
  std::printf("HEV2_WORKER_PASS ready=%u busyWSI=%u quietWSI=%u worker=%u native=%u\n",
              consumed,busy,quiet,finalCount,native);
}
}

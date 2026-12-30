// SPDX-License-Identifier: MIT
// Build twice, with and without /DHEV2_PRODUCER. No change to game imagery.
#define LDB_BUILD_PLUGIN
#include "hev2.h"
#include "ldb_gpu.h"
#include <cstdio>
#include <cwchar>

namespace {
constexpr uint64_t producer=0x4c44424601ull;
const LDBExchangeV2* exchangeApi;
const LDBTelemetryV2* timingApi;
const LDBGpuApi* gpuApi;
#ifdef HEV2_PRODUCER
constexpr uint64_t identity=producer;
#else
constexpr uint64_t identity=producer+1;
uint64_t presented;
void pass(const LDBPresentCallV2* call) {
  call->presentOnce(call->context);
  ++presented;
}
#endif
BOOL WINAPI start(const LDBHostV2* host) {
  if (!host->queryInterface) return FALSE;
  exchangeApi=static_cast<const LDBExchangeV2*>(host->queryInterface(LDB_EXCHANGE_V2,1));
  timingApi=static_cast<const LDBTelemetryV2*>(host->queryInterface(LDB_TELEMETRY_V2,1));
  gpuApi=static_cast<const LDBGpuApi*>(host->queryInterface(LDB_GPU_V2,1));
  return exchangeApi && timingApi && gpuApi;
}
struct Stats {
  uint64_t frames=0, shared=0, timed=0, failed=0, presentNs=0, callbacksNs=0;
  bool context=false;
} stats;
void report(const LDBEventV2* e) {
  wchar_t path[32768]{};
  auto n=GetModuleFileNameW(nullptr,path,32768);
  if (!n || n>=32768) return;
  auto slash=std::wcsrchr(path,L'\\');
  if (!slash) return;
  auto available=32768-(slash+1-path);
  if (swprintf_s(slash+1,available,L"HEV2-%llu.log",identity)<0) return;
  FILE* f=nullptr;
  if (_wfopen_s(&f,path,L"a") || !f) return;
  std::fprintf(f,"event=%u device=%u gen=%llu frame=%llu vk=%u callbacks=%llu shared=%llu timed=%llu failed=%llu native_ns=%llu plugin_ns=%llu",
    e->kind,e->deviceId,e->deviceGeneration,e->renderFrameId,unsigned(stats.context),
    stats.frames,stats.shared,stats.timed,stats.failed,stats.presentNs,stats.callbacksNs);
#ifndef HEV2_PRODUCER
  std::fprintf(f," routed=%llu",presented);
#endif
  std::fputc('\n',f);
  std::fclose(f);
}
void WINAPI event(const LDBEventV2* e) {
  if (e->kind==LDB_DEVICE_CREATED || e->kind==LDB_AFTER_RESET) {
    LDBGpuContext context{};
    stats.context=gpuApi->context(e->device,&context)==S_OK;
    report(e);
  } else if (e->kind==LDB_BEFORE_PRESENT) {
    ++stats.frames;
    LDBFrameTimingV2 t{};
    if (timingApi->latest(e->deviceId,&t) && t.presentEndNs>=t.presentBeginNs) {
      ++stats.timed;
      stats.presentNs+=t.presentEndNs-t.presentBeginNs;
      stats.callbacksNs+=t.callbackNs;
    }
#ifdef HEV2_PRODUCER
    IDirect3DSurface9* color=nullptr;
    auto hr=e->swapchain ? e->swapchain->GetBackBuffer(0,D3DBACKBUFFER_TYPE_MONO,&color)
                         : e->device->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&color);
    if (SUCCEEDED(hr) && color) {
      if (exchangeApi->publish(1,color)) ++stats.shared;
      color->Release();
    }
#else
    if (exchangeApi->read(producer,1)) ++stats.shared;
#endif
  } else if (e->kind==LDB_AFTER_PRESENT) {
    if (e->result<0) ++stats.failed;
    if (stats.frames==1) report(e);
  } else report(e);
}
}
extern "C" BOOL WINAPI LDBHostExtensionGetApiV2(uint32_t version,LDBPluginV2* out) {
  if (version!=2 || !out || out->size<sizeof(*out)) return FALSE;
  *out={sizeof(*out),2,identity,LDB_CAP_EXCHANGE|LDB_CAP_TELEMETRY|LDB_CAP_GPU_QUERY,
        0,LDB_LIFECYCLE_MASK,start,event,nullptr,nullptr};
#ifndef HEV2_PRODUCER
  out->requiredCaps|=LDB_CAP_PRESENT_ONCE;
  out->onPresent=pass;
#endif
  return TRUE;
}

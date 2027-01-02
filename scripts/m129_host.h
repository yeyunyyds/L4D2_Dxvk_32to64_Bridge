// SPDX-License-Identifier: MIT
#pragma once
#include "host_extension_api.h"
#include "hev2_route.h"
#include "hev2_exchange.h"
#include <optional>
#include "host_extension_client_api.h"
#if defined(_WIN64) && !defined(LDB_HOST_TEST)
#include "hev2_gpu.h"
#endif
#include <array>
#include <charconv>
#include <deque>
#include <fstream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace ldb_host {
// Only the Host FIFO thread dispatches. Keep modules and service tables alive
// through process exit, including when a callback throws.
struct Plugin {
  std::string name;
  HMODULE handle;
  Api api;
  LDBHostV2 services;
  bool enabled;
};
struct Route { bool shared; std::vector<Plugin*> targets; };
struct Frame { uint64_t generation, render, draw; bool quarantined=false;
  LDBFrameTimingV2 current{}, latest{};
};
inline std::deque<Plugin> plugins;
inline std::unordered_map<uint32_t,Route> routes;
inline std::array<std::vector<Plugin*>,8> listeners;
inline std::unordered_map<uint32_t,Frame> frames;
inline size_t timingReaders=0;
inline BOOL WINAPI readTiming(uint32_t id,LDBFrameTimingV2* out) noexcept {
  const auto it=frames.find(id);
  if (!out || it==frames.end() || it->second.quarantined || !it->second.latest.size) return FALSE;
  *out=it->second.latest;
  return TRUE;
}
inline const LDBTelemetryV2 telemetry{sizeof(LDBTelemetryV2),1,readTiming};
inline void recordTiming(uint32_t id,const PresentTiming& t,bool hadHandler) noexcept {
  const auto it=frames.find(id);
  if (it==frames.end() || it->second.quarantined) return;
  auto& s=it->second.current;
  s.presentBeginNs=t.begin;
  s.presentEndNs=t.end;
  s.callbackNs+=t.handlerNs;
  if (hadHandler) ++s.callbackCount;
}
inline uint64_t serial=0;
inline bool wsiAvailable=false;
inline Plugin *fallback=nullptr,*presenter=nullptr;
inline size_t live=0,receivers=0;
inline bool initialized=false, exchangeEnabled=false;
inline void (*logger)(const char*)=nullptr;
inline bool active() noexcept { return live!=0; }
inline bool messagesActive() noexcept { return receivers!=0; }
inline bool drawsActive() noexcept { return active() && (!listeners[6].empty() || !listeners[7].empty()); }
inline auto& streams() { static std::unordered_set<uint32_t> ids; return ids; }

inline void note(const char* reason,const std::string& name={}) noexcept {
  if (logger) try { logger((std::string("LDB_HOST_EXTENSION V2 ")+reason+" "+name).c_str()); }
  catch (...) {}
}

inline void disable(Plugin& p) noexcept {
  if (!p.enabled) return;
  if (&p==presenter) { disarmOutput(); idle={}; }
  p.enabled=false;
  --live;
  if ((p.services.granted & LDB_CAP_TELEMETRY) && !--timingReaders) reportTiming=nullptr;
  if (p.services.granted & LDB_CAP_ORDERED) --receivers;
  note("disabled after callback exception",p.name);
}

inline LDBPresentHandlerV2 presentHandler() noexcept {
  return presenter && presenter->enabled ? presenter->api.onPresent : nullptr;
}
inline LDBPresentHandlerV2 presentHandler(uint32_t id) noexcept {
  auto handler=presentHandler();
  if (!handler) return nullptr;
  auto it=frames.find(id);
  return it!=frames.end() && !it->second.quarantined ? handler : nullptr;
}
inline void disablePresent() noexcept { if (presenter) disable(*presenter); }
inline bool isPrimarySwapchain(void* device,void* chain) noexcept {
  if (!device || !chain) return false;
  IDirect3DSwapChain9* primary=nullptr;
  try {
    if (FAILED(static_cast<IDirect3DDevice9*>(device)->GetSwapChain(0,&primary)) ||
        !primary) return false;
  } catch (...) { return false; }
  const bool same=static_cast<IDirect3DSwapChain9*>(chain)==primary;
  primary->Release();
  return same;
}

template<bool gpu,bool exchange,bool timed>
inline const void* WINAPI queryInterface(uint32_t id,uint32_t version) noexcept {
  if (timed && id==LDB_TELEMETRY_V2 && version==1) return &telemetry;
#if defined(_WIN64) && !defined(LDB_HOST_TEST)
  if (exchange && id==LDB_EXCHANGE_V2 && version==1) return &Exchange::api;
  return gpu ? ldb_gpu::queryInterface(id,version) : nullptr;
#else
  (void)id; (void)version; return nullptr;
#endif
}

template<bool timed>
inline auto selectQuery(uint64_t caps) noexcept -> decltype(LDBHostV2::queryInterface) {
  if (caps&LDB_CAP_GPU_QUERY)
    return caps&LDB_CAP_EXCHANGE ? queryInterface<true,true,timed> : queryInterface<true,false,timed>;
  if (caps&LDB_CAP_EXCHANGE) return queryInterface<false,true,timed>;
  return timed ? queryInterface<false,false,true> : nullptr;
}

struct Entry {
  std::string name;
  bool wildcard=false, present=false;
  std::unordered_map<uint32_t,bool> channels;
  bool receive() const { return wildcard || !channels.empty(); }
};

inline bool parse(const std::string& line,Entry& e) {
  std::istringstream fields(line.substr(0,line.find('#')));
  if (!(fields>>e.name)) return false;
  const auto dot=e.name.rfind('.');
  if (dot==std::string::npos || e.name.front()=='.' ||
      e.name.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-")!=std::string::npos ||
      _stricmp(e.name.c_str()+dot,".dll")!=0) {
    note("invalid DLL name",e.name); return false;
  }
  for (const auto& p:plugins)
    if (!_stricmp(e.name.c_str(),p.name.c_str())) { note("duplicate DLL",e.name); return false; }
  std::string token;
  while (fields>>token) {
    if (token=="@present" && !e.present && !presenter) { e.present=true; continue; }
    if (token=="*" && !fallback && !e.receive()) { e.wildcard=true; continue; }
    const bool shared=token.front()=='+';
    uint32_t channel=0;
    auto end=token.data()+token.size();
    auto parsed=std::from_chars(token.data()+shared,end,channel);
    auto existing=routes.find(channel);
    if (e.wildcard || parsed.ec!=std::errc{} || parsed.ptr!=end || !channel ||
        (existing!=routes.end() && !(shared && existing->second.shared)) ||
        !e.channels.emplace(channel,shared).second) {
      note("invalid or conflicting channel or presenter",e.name); return false;
    }
  }
  return true;
}

inline bool bind(const Entry& e,HMODULE module,Query query) {
  Api api{};
  api.size=sizeof(api); api.version=Version;
  bool accepted=false;
  try { accepted=query && query(Version,&api); } catch (...) {}
  if (!accepted || api.size<sizeof(Api) || api.version!=Version || !api.pluginId ||
      (api.eventMask & ~(LDB_LIFECYCLE_MASK|LDB_FIFO_DRAW_MASK)) ||
      (api.eventMask && !api.onEvent) || (e.receive() && !api.onMessage) ||
      (e.present && (!api.onPresent || !((api.requiredCaps|api.optionalCaps)&LDB_CAP_PRESENT_ONCE)))) {
    note("rejected ABI or subscription",e.name); return false;
  }
  for (const auto& p:plugins)
    if (p.api.pluginId==api.pluginId) { note("duplicate plugin ID",e.name); return false; }
  uint64_t available=LDB_CAP_LIFECYCLE|LDB_CAP_FIFO_DRAW|LDB_CAP_TELEMETRY;
#if defined(_WIN64) && !defined(LDB_HOST_TEST)
  available|=LDB_CAP_GPU_QUERY|LDB_CAP_EXCHANGE;
#endif
  if (e.receive()) available|=LDB_CAP_ORDERED;
  if (e.present) available|=LDB_CAP_PRESENT_ONCE | (wsiAvailable ? LDB_CAP_PROVIDER : 0);
  if (api.requiredCaps & ~available) { note("required capability unavailable",e.name); return false; }
  uint64_t granted=available & (api.requiredCaps|api.optionalCaps);
  if (e.receive()) granted|=LDB_CAP_ORDERED;
  if (api.eventMask & LDB_LIFECYCLE_MASK) granted|=LDB_CAP_LIFECYCLE;
  if (api.eventMask & LDB_FIFO_DRAW_MASK) granted|=LDB_CAP_FIFO_DRAW;
  plugins.push_back({e.name,module,api,{sizeof(LDBHostV2),Version,granted,
                     granted&LDB_CAP_TELEMETRY ? selectQuery<true>(granted) : selectQuery<false>(granted)},false});
  auto& p=plugins.back();
  try { accepted=!api.onStart || api.onStart(&p.services); } catch (...) { accepted=false; }
  if (!accepted) { plugins.pop_back(); note("startup rejected",e.name); return false; }
  p.enabled=true;
  if (granted&LDB_CAP_TELEMETRY) {
    ++timingReaders;
    reportTiming=recordTiming;
  }
  if (granted&LDB_CAP_EXCHANGE) exchangeEnabled=true;
  ++live;
  if (e.present) presenter=&p;
  if (e.receive()) ++receivers;
  if (e.wildcard) fallback=&p;
  for (auto ch:e.channels)
    routes.try_emplace(ch.first,Route{ch.second,{}}).first->second.targets.push_back(&p);
  for (size_t i=0;i<listeners.size();++i)
    if ((api.eventMask>>i)&1u) listeners[i].push_back(&p);
  note("active",e.name);
  return true;
}

#if defined(_WIN64) && !defined(LDB_HOST_TEST)
inline void loadEntry(const std::wstring& directory,const std::string& line) {
  Entry e;
  if (!parse(line,e)) return;
  const auto path=directory+std::wstring(e.name.begin(),e.name.end());
  HMODULE module=LoadLibraryExW(path.c_str(),nullptr,
    LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if (!module) { note("load failed",e.name); return; }
  for (const auto& p:plugins) if (module==p.handle) {
    FreeLibrary(module); note("duplicate module",e.name); return;
  }
  auto query=reinterpret_cast<Query>(GetProcAddress(module,"LDBHostExtensionGetApiV2"));
  if (!bind(e,module,query)) FreeLibrary(module);
}
#endif

inline void initialize(bool enabled,void(*log)(const char*)) noexcept {
#if defined(_WIN64) && !defined(LDB_HOST_TEST)
  if (!enabled || initialized) return;
  initialized=true;
  logger=log;
  try {
    wchar_t filename[32768]{};
    DWORD n=GetModuleFileNameW(nullptr,filename,32768);
    if (!n || n>=32768) { note("invalid executable path"); return; }
    std::wstring path(filename,n);
    auto pos=path.find_last_of(L"\\/");
    if (pos==std::wstring::npos) return;
    path.resize(pos+1);
    path+=L"HostPlugins\\";
    const auto manifest=path+L"plugins.txt";
    std::ifstream input(manifest.c_str(),std::ios::binary);
    if (!input) { note("manifest unavailable"); return; }
    std::string line;
    while (std::getline(input,line)) {
      if (line.compare(0,3,"\xEF\xBB\xBF")==0) line.erase(0,3);
      loadEntry(path,line);
    }
    if (input.bad()) note("manifest read failed");
  } catch (...) { note("initialization exception"); }
#else
  (void)enabled; (void)log;
#endif
}

template<class Call>
inline void invokeTimed(Plugin& p,Frame& f,Call fn) noexcept {
  const bool timed=timingReaders!=0;
  const auto start=timed ? hostNs() : 0;
  bool failed=false;
  try { fn(); } catch (...) { failed=true; }
  if (timed) {
    f.current.callbackNs+=hostNs()-start;
    ++f.current.callbackCount;
  }
  if (failed) disable(p);
}

inline void dispatch(Kind kind,uint32_t id,IDirect3DDevice9* device,uint32_t uid,
                     HRESULT hr=S_OK,uint32_t flags=0,IDirect3DSwapChain9* chain=nullptr) noexcept {
  if (kind==BeforePresent || kind==BeforeReset || kind==DeviceDestroy) {
    disarmOutput();
    idle={};
  }
  if (!device || !id || (!active() && !initialized)) return;
#if defined(_WIN64) && !defined(LDB_HOST_TEST)
  if ((kind==BeforeReset || kind==DeviceDestroy) && !ldb_gpu::retire(device)) {
    auto entry=frames.find(id);
    if (entry!=frames.end()) entry->second.quarantined=true;
    note("GPU drain incomplete; retaining resources and suspending callbacks for device");
  }
  if (kind==BeforePresent) ldb_gpu::poll();
  ldb_gpu::ReadScope gpuScope(kind==BeforePresent ? device : nullptr);
#endif
  if (kind==DeviceCreated && active()) {
    resolveOrigin=[](OutputOrigin& o) {
      auto it=frames.find(uint32_t(o.device));
      if (it!=frames.end() && !it->second.quarantined) {
        o.generation=it->second.generation;
        o.render=it->second.render;
      }
    };
    try { frames[id]={++serial,++serial,0}; }
    catch (...) { note("frame registration failed"); return; }
  }
  auto found=frames.find(id);
  if (found==frames.end()) return;
  auto& f=found->second;
  if (f.quarantined) {
    if (kind==DeviceDestroy) frames.erase(found);
    return;
  }
  if (kind==AfterReset && SUCCEEDED(hr)) f={++serial,++serial,0};
#if defined(_WIN64) && !defined(LDB_HOST_TEST)
  if (kind==BeforePresent) ldb_gpu::readGeneration=f.generation;
#endif
  if (kind==BeforeDraw) f.draw=++serial;
  Event event{sizeof(Event),Version,kind,id,uid,static_cast<int32_t>(hr),flags,0,
              device,chain,f.render,(kind==BeforeDraw || kind==AfterDraw) ? f.draw : 0,f.generation};
  std::optional<Exchange> exchange;
  if (exchangeEnabled && kind==BeforePresent) exchange.emplace(device);
  auto invoke=[&](Plugin* p){
    if (!p->enabled) return;
    if (exchange && (p->services.granted&LDB_CAP_EXCHANGE)) exchange->enter(p->api.pluginId);
    invokeTimed(*p,f,[&]{p->api.onEvent(&event);});
    if (exchange) exchange->leave(p->enabled);
  };
  const auto& list=listeners[kind-1];
  if (kind==AfterPresent || kind==AfterReset || kind==DeviceDestroy || kind==AfterDraw) {
    for (auto it=list.rbegin();it!=list.rend();++it) invoke(*it);
  } else {
    for (auto* p:list) invoke(p);
  }
  if (kind==AfterPresent) {
    if (timingReaders) {
      auto& t=f.current;
      t.size=sizeof(t);
      t.deviceId=id;
      t.commandUid=uid;
      t.result=static_cast<int32_t>(hr);
      t.renderFrameId=f.render;
      t.deviceGeneration=f.generation;
      f.latest=t;
      t={};
    }
    f.render=++serial;
  }
  if (kind==DeviceDestroy) frames.erase(found);
}

inline void dispatchMessage(uint32_t id,IDirect3DDevice9* device,uint32_t uid,
                            uint32_t channel,uint32_t type,const void* bytes,uint32_t size) noexcept {
  if (!messagesActive() || !device || !id || !channel || !type || !bytes ||
      !size || size>ldb_extension::MaxPayload) return;
  auto found=frames.find(id);
  if (found==frames.end() || found->second.quarantined) return;
  Message m{sizeof(Message),Version,id,uid,channel,type,size,0,device,bytes,
            found->second.render,found->second.generation};
  auto send=[&](Plugin* p){
    if (p && p->enabled) invokeTimed(*p,found->second,[&]{p->api.onMessage(&m);});
  };
  auto route=routes.find(channel);
  if (route==routes.end()) send(fallback);
  else for (auto* p:route->second.targets) send(p);
}
}

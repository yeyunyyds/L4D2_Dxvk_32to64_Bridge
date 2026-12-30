// SPDX-License-Identifier: MIT
#pragma once
#include "host_extension_api.h"
#include "host_extension_client_api.h"
#include <algorithm>
#include <charconv>
#include <fstream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace ldb_host {
#ifndef _WIN64
static_assert(sizeof(Event)==40 && sizeof(Message)==40 && sizeof(Api)==12,"host ABI x86");
#endif
struct Plugin {
  std::string name;
  HMODULE handle;
  OnEvent event;
  OnMessage message;
};

// Built once before device creation. Only the Host FIFO reader invokes callbacks.
inline std::vector<Plugin> plugins;
inline std::unordered_map<uint32_t,size_t> routes;
inline size_t fallback = SIZE_MAX;
inline size_t live = 0, receivers = 0;
inline bool initialized = false;
inline void (*logger)(const char*) = nullptr;
inline bool active() noexcept { return live != 0; }
inline bool messagesActive() noexcept { return receivers != 0; }
inline auto& streams() { static std::unordered_set<uint32_t> ids; return ids; }

inline void note(const char* reason, const std::string& name = {}) noexcept {
  if (!logger) return;
  try {
    logger((std::string("LDB_HOST_EXTENSION ") + reason + " " + name).c_str());
  } catch (...) {}
}

inline void disable(Plugin& plugin) noexcept {
  --live;
  if (plugin.message) --receivers;
  plugin.event = nullptr;
  plugin.message = nullptr;
  note("disabled after callback exception",plugin.name);
}

inline void loadEntry(const std::wstring& directory, const std::string& line, bool legacy=false) {
  std::istringstream fields(line);
  std::string name, token;
  if (!(fields >> name)) return;
  const auto dot = name.rfind('.');
  if (dot == std::string::npos || dot == 0 || name.front()=='.' ||
      name.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-") != std::string::npos ||
      _stricmp(name.c_str()+dot,".dll") != 0) {
    note("invalid DLL name",name);
    return;
  }
  for (const auto& p : plugins) {
    if (!_stricmp(name.c_str(),p.name.c_str())) {
      note("duplicate DLL",name);
      return;
    }
  }
  bool wildcard = legacy;
  std::unordered_set<uint32_t> channels;
  while (fields >> token) {
    if (token == "*" && !wildcard && channels.empty()) {
      wildcard = true;
      continue;
    }
    uint32_t channel = 0;
    auto end = token.data()+token.size();
    auto parsed = std::from_chars(token.data(),end,channel);
    if (wildcard || parsed.ec != std::errc{} || parsed.ptr != end || !channel ||
        routes.count(channel) || !channels.insert(channel).second) {
      note("invalid or conflicting channel",name);
      return;
    }
  }
  if (wildcard && fallback != SIZE_MAX) {
    note("duplicate fallback",name);
    return;
  }
  const auto path = directory + std::wstring(name.begin(),name.end());
  HMODULE candidate = LoadLibraryExW(path.c_str(), nullptr,
    LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if (!candidate) { note("load failed",name); return; }
  for (const auto& p : plugins) {
    if (candidate == p.handle) {
      FreeLibrary(candidate);
      note("duplicate module",name);
      return;
    }
  }
  auto query = reinterpret_cast<Query>(GetProcAddress(candidate,"LDBHostExtensionGetApiV1"));
  auto message = reinterpret_cast<OnMessage>(GetProcAddress(candidate,"LDBHostExtensionOnMessageV1"));
  Api result{};
  bool accepted = false;
  try { accepted = query && query(Version,&result); } catch (...) {}
  if (!accepted || result.size != sizeof(Api) || result.version != Version || !result.onEvent ||
      (!legacy && (wildcard || !channels.empty()) && !message)) {
    FreeLibrary(candidate);
    note("rejected ABI or missing message export",name);
    return;
  }
  const size_t index = plugins.size();
  if (!wildcard && channels.empty()) message = nullptr;
  plugins.push_back({name,candidate,result.onEvent,message});
  ++live;
  if (message) {
    ++receivers;
    if (wildcard) fallback = index;
    for (auto channel : channels) routes.emplace(channel,index);
  }
  note("V1 active",name);
}

inline void initialize(bool enabled,void(*log)(const char*)) noexcept {
  if (!enabled || initialized) return;
  initialized = true;
  logger = log;
  try {
    wchar_t filename[32768]{};
    DWORD n = GetModuleFileNameW(nullptr,filename,32768);
    if (!n || n>=32768) { note("invalid executable path"); return; }
    std::wstring path(filename,n);
    auto pos = path.find_last_of(L"\\/");
    if (pos == std::wstring::npos) return;
    path.resize(pos+1);
#ifdef _WIN64
    path += L"HostPlugins\\";
#else
    path += L"HostPlugins\\x86\\";
#endif
    const auto manifest = path + L"plugins.txt";
    if (GetFileAttributesW(manifest.c_str()) == INVALID_FILE_ATTRIBUTES) {
      const DWORD error = GetLastError();
      if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND)
        loadEntry(path,"LDBHostExtension.dll",true);
      else note("manifest inaccessible");
      return;
    }
    std::ifstream input(manifest.c_str(),std::ios::binary);
    if (!input) { note("manifest open failed"); return; }
    std::string line;
    while (std::getline(input,line)) {
      if (line.compare(0,3,"\xEF\xBB\xBF")==0) line.erase(0,3);
      const auto comment = line.find('#');
      if (comment != std::string::npos) line.resize(comment);
      loadEntry(path,line);
    }
    if (input.bad()) note("manifest read failed");
  } catch (...) { note("initialization exception"); }
}

inline void invoke(Plugin& plugin,const Event& event) noexcept {
  if (!plugin.event) return;
  try { plugin.event(&event); } catch (...) { disable(plugin); }
}

inline void dispatch(Kind kind,uint32_t id,IDirect3DDevice9* device,uint32_t uid,
                     HRESULT hr=S_OK,uint32_t flags=0,IDirect3DSwapChain9* chain=nullptr) noexcept {
  if (!active() || !device || !id) return;
  Event event{};
  event.kind=kind; event.deviceId=id; event.uid=uid; event.result=static_cast<int32_t>(hr);
  event.flags=flags; event.device=device; event.swapchain=chain;
  if (plugins.size()==1) { invoke(plugins.front(),event); return; }
  if (kind==AfterPresent || kind==AfterReset || kind==DeviceDestroy) {
    for (auto it=plugins.rbegin(); it!=plugins.rend(); ++it) invoke(*it,event);
  } else {
    for (auto& plugin : plugins) invoke(plugin,event);
  }
}

inline void dispatchMessage(uint32_t id,IDirect3DDevice9* device,uint32_t uid,
                            uint32_t channel,uint32_t type,const void* bytes,uint32_t size) noexcept {
  if (!messagesActive() || !device || !id || !channel || !type || !bytes ||
      !size || size>ldb_extension::MaxPayload) return;
  auto index = fallback;
  if (!routes.empty()) {
    auto it = routes.find(channel);
    if (it != routes.end()) index = it->second;
  }
  if (index==SIZE_MAX) return;
  auto& plugin = plugins[index];
  if (!plugin.message) return;
  Message m{};
  m.deviceId=id; m.uid=uid; m.channel=channel; m.type=type; m.bytes=size; m.device=device; m.data=bytes;
  try { plugin.message(&m); } catch (...) { disable(plugin); }
}
}

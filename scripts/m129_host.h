// SPDX-License-Identifier: MIT
#pragma once
#include "host_extension_api.h"
#include "host_extension_client_api.h"
#include <string>
#include <unordered_set>
namespace ldb_host {
#ifndef _WIN64
static_assert(sizeof(Event)==40 && sizeof(Message)==40 && sizeof(Api)==12,"host ABI x86");
#endif
inline Api api{};
// Construct only for message-capable plugins, on the Device FIFO reader.
inline auto& streams(){static std::unordered_set<uint32_t> ids;return ids;}
inline OnMessage onMessage=nullptr;
inline bool messagesActive() noexcept {return api.onEvent&&onMessage;}
inline HMODULE module=nullptr;
inline void(*logger)(const char*)=nullptr;
inline bool active() noexcept {return api.onEvent!=nullptr;}
inline void note(const char* line) noexcept {if(logger)try{logger(line);}catch(...){}}
// Single explicitly named trusted local plugin, one per architecture. No directory scan,
// no current-directory DLL resolution, no runtime unloading or worker.
inline void initialize(bool enabled,void(*log)(const char*)) noexcept {
 if(!enabled||module)return;
 logger=log;
 try{
  wchar_t filename[32768]{};
  DWORD n=GetModuleFileNameW(nullptr,filename,32768);
  if(!n||n>=32768){note("LDB_HOST_EXTENSION refused executable path");return;}
  std::wstring path(filename,n);
  auto pos=path.find_last_of(L"\\/");
  if(pos==std::wstring::npos)return;
  path.resize(pos+1);
#ifdef _WIN64
  path+=L"HostPlugins\\LDBHostExtension.dll";
#else
  path+=L"HostPlugins\\x86\\LDBHostExtension.dll";
#endif
  HMODULE candidate=LoadLibraryExW(path.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if(!candidate){note("LDB_HOST_EXTENSION unavailable (native rendering retained)");return;}
  auto query=reinterpret_cast<Query>(GetProcAddress(candidate,"LDBHostExtensionGetApiV1"));
  Api result{};
  bool accepted=false;
  if(query)try{accepted=query(Version,&result)!=FALSE;}catch(...){}
  if(!accepted||result.size!=sizeof(Api)||result.version!=Version||!result.onEvent){
   FreeLibrary(candidate);note("LDB_HOST_EXTENSION rejected ABI");return;
  }
  // Keep code loaded until process exit, even after a callback exception.
  module=candidate;api=result;
  onMessage=reinterpret_cast<OnMessage>(GetProcAddress(candidate,"LDBHostExtensionOnMessageV1"));
  note("LDB_HOST_EXTENSION V1 active");
 }catch(...){note("LDB_HOST_EXTENSION initialization failed");}
}
inline void dispatch(Kind kind,uint32_t id,IDirect3DDevice9* device,uint32_t uid,
                     HRESULT hr=S_OK,uint32_t flags=0,IDirect3DSwapChain9* chain=nullptr) noexcept {
 auto callback=api.onEvent;
 if(!callback||!device||!id)return;
 Event event{};event.kind=kind;event.deviceId=id;event.uid=uid;event.result=static_cast<int32_t>(hr);
 event.flags=flags;event.device=device;event.swapchain=chain;
 try{callback(&event);}catch(...){api.onEvent=nullptr;onMessage=nullptr;note("LDB_HOST_EXTENSION disabled after C++ exception");}
}
inline void dispatchMessage(uint32_t id,IDirect3DDevice9* device,uint32_t uid,uint32_t channel,uint32_t type,const void* bytes,uint32_t size) noexcept {
 if(!messagesActive()||!device||!id||!channel||!type||!bytes||!size||size>ldb_extension::MaxPayload)return;
 Message m{};m.deviceId=id;m.uid=uid;m.channel=channel;m.type=type;m.bytes=size;m.device=device;m.data=bytes;
 try{onMessage(&m);}catch(...){api.onEvent=nullptr;onMessage=nullptr;note("LDB_HOST_EXTENSION disabled after message exception");}
}
}

// SPDX-License-Identifier: MIT
#pragma once
#include "ldgf_command_trace_core.h"
#include <windows.h>
#include <cstdio>
#include <cwchar>
// The production Bridge provides its own bridge.conf parser. Standalone
// observer unit tests build without that dependency.
#if __has_include("config/config.h")
#include "config/config.h"
#define LDGF_D3D9_HAS_BRIDGE_CONFIG 1
#endif

// Opt-in, x86 Bridge Client D3D9 API *attempt* trace. All hot calls perform
// only bounded integer accounting; up to 64 Present attempts can append
// aggregate text. Never install hooks, take game pointers, or send a D3D9
// command across IPC from here. This cannot prove a renderer phase or GPU
// execution, nor safely expose scene images to FSR3.
namespace ldgf_d3d9_trace {
inline bool enabled() noexcept {
 static const bool active=[]{
   wchar_t v[3]{};
   const DWORD n=GetEnvironmentVariableW(
       L"LDGF_BRIDGE_D3D9_COMMAND_TRACE",v,3);
   if(n)return n==1&&v[0]==L'1'&&v[1]==L'\0';
#if defined(LDGF_D3D9_HAS_BRIDGE_CONFIG)
   // Cached once per process, never parsed inside D3D9 hot paths.
   return bridge_util::Config::getOption<bool>(
       "client.ldgfD3d9CommandTrace",false);
#else
   return false;
#endif
 }();
 return active;
}
inline HANDLE output() noexcept {
 static HANDLE file=[]() -> HANDLE {
   HMODULE module=nullptr;
   if(!GetModuleHandleExW(
       GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
       GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
       reinterpret_cast<LPCWSTR>(&output),&module))return INVALID_HANDLE_VALUE;
   wchar_t path[MAX_PATH]{};
   const DWORD n=GetModuleFileNameW(module,path,MAX_PATH);
   if(!n||n>=MAX_PATH)return INVALID_HANDLE_VALUE;
   wchar_t* slash=std::wcsrchr(path,L'\\');
   if(!slash)return INVALID_HANDLE_VALUE;
   static constexpr wchar_t name[]=L"LDBCommandTrace.log";
   const size_t prefix=static_cast<size_t>(slash-path)+1;
   if(prefix+(sizeof(name)/sizeof(name[0]))>MAX_PATH)
     return INVALID_HANDLE_VALUE;
   std::wmemcpy(path+prefix,name,sizeof(name)/sizeof(name[0]));
   // One log belongs to one Client process run. Never silently append
   // earlier game sessions with reused thread/Present ordinals.
   return CreateFileW(path,FILE_APPEND_DATA,FILE_SHARE_READ,
       nullptr,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
 }();
 return file;
}
inline ldgf_command_trace::Tracker& threadTracker() noexcept {
 thread_local ldgf_command_trace::Tracker trace;
 return trace;
}
inline void observe(ldgf_command_trace::Op kind,
                    uint32_t clientUid=0,uint32_t swapchainId=0) noexcept {
 if(!enabled())return; // default OFF; no file, observer state or IPC
 ldgf_command_trace::Receipt r{};
 if(!threadTracker().observe(kind,r)||r.presentAttempt>64)return;
 HANDLE file=output();
 if(file==INVALID_HANDLE_VALUE)return;
 char msg[768]{};
 const int n=std::snprintf(msg,sizeof(msg),
  "LDB_D3D9_COMMAND schema=3 origin=client_publish "
  "thread=%lu epoch=%u present_attempt=%llu client_uid=%u swapchain_id=%u published=1 "
  "first=%llu last=%llu last_target=%llu last_depth=%llu "
  "first_draw=%llu last_draw=%llu begin=%u end=%u "
  "set_rt0=%u set_depth=%u draw=%u draw_indexed=%u "
  "clear=%u scenes=%u last_scene_draws=%u max_scene_draws=%u "
  "last_scene_end=%llu balanced=%u native_gpu_executed=0 "
  "world_verified=0 prehud_verified=0 depth_pixels_verified=0 "
  "sdk_dispatch=0\n",
  static_cast<unsigned long>(GetCurrentThreadId()),r.epoch,
  static_cast<unsigned long long>(r.presentAttempt),clientUid,swapchainId,
  static_cast<unsigned long long>(r.first),
  static_cast<unsigned long long>(r.last),
  static_cast<unsigned long long>(r.lastTarget),
  static_cast<unsigned long long>(r.lastDepth),
  static_cast<unsigned long long>(r.firstDraw),
  static_cast<unsigned long long>(r.lastDraw),
  r.begins,r.ends,r.targets,r.depths,r.draws,r.indexed,r.clears,
  r.completedScenes,r.lastSceneDraws,r.maxSceneDraws,
  static_cast<unsigned long long>(r.lastSceneEnd),
  unsigned(r.sceneBalanced));
 if(n<=0||static_cast<size_t>(n)>=sizeof(msg))return;
 DWORD wrote=0;
 (void)WriteFile(file,msg,static_cast<DWORD>(n),&wrote,nullptr);
}
inline void observePublishedPresent(uint32_t clientUid,uint32_t swapchainId) noexcept {
 observe(ldgf_command_trace::Op::Present,clientUid,swapchainId);
}
} // namespace ldgf_d3d9_trace

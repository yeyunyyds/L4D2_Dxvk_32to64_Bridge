// SPDX-License-Identifier: MIT
// C47 standalone Win64 Vulkan loader preflight (no SDK headers required).
// Tests the exact global function pointers DXVK loads at Direct3DCreate9.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdint>
#include <cstdio>
using GetInstanceProc=void* (WINAPI *)(void*,const char*);
using EnumerateLayers=int32_t (WINAPI *)(uint32_t*,void*);
using EnumerateExtensions=int32_t (WINAPI *)(const char*,uint32_t*,void*);
int main() {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  HMODULE h=LoadLibraryW(L"vulkan-1.dll");
  if(!h){std::printf("C47_VK_LOADER_DLL_MISSING win32=%lu\n",GetLastError());return 2;}
  char path[MAX_PATH]{};
  GetModuleFileNameA(h,path,MAX_PATH);
  auto gpa=reinterpret_cast<GetInstanceProc>(GetProcAddress(h,"vkGetInstanceProcAddr"));
  std::printf("C47_VK_LOADER_PATH=%s gpa=%p\n",path,reinterpret_cast<void*>(gpa));
  if(!gpa)return 3;
  auto layers=reinterpret_cast<EnumerateLayers>(gpa(nullptr,"vkEnumerateInstanceLayerProperties"));
  auto exts=reinterpret_cast<EnumerateExtensions>(gpa(nullptr,"vkEnumerateInstanceExtensionProperties"));
  auto create=gpa(nullptr,"vkCreateInstance");
  std::printf("C47_VK_GLOBAL_FUNCS layers=%p extensions=%p createInstance=%p\n",
    reinterpret_cast<void*>(layers),reinterpret_cast<void*>(exts),create);
  if(!layers||!exts||!create)return 4;
  uint32_t nLayers=0,nExtensions=0;
  const int32_t rl=layers(&nLayers,nullptr);
  const int32_t re=exts(nullptr,&nExtensions,nullptr);
  std::printf("C47_VK_GLOBAL_CALLS layerResult=%d layers=%u extResult=%d extensions=%u\n",
    rl,nLayers,re,nExtensions);
  FreeLibrary(h);
  if(rl!=0||re!=0)return 5;
  std::puts("C47_VK_LOADER_GLOBAL_PREFLIGHT_PASS");
  return 0;
}

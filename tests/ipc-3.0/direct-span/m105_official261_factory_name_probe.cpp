// SPDX-License-Identifier: MIT
// ONLY official261 factory module/name comparison; NOT a game or FIFO test.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include <d3d9.h>
#include <cstdio>
#include <cstdint>
int wmain(int argc,wchar_t**argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stderr,nullptr,_IONBF,0);
  if(argc!=2){std::fprintf(stderr,"M105_FACTORY_PROBE_BAD_ARGS\n");return 3;}
  std::fprintf(stderr,"M105_FACTORY_PROBE_STAGE_0_ENTRY\n");
  HMODULE dll=LoadLibraryExW(argv[1],nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if(!dll){
    std::fprintf(stderr,"M105_FACTORY_PROBE_LOAD_FAIL error=%lu\n",
                 GetLastError());return 4;
  }
  auto* v2=GetProcAddress(dll,"LdbDxvkM105QueryDirectSpanReceiverV2");
  if(!v2){std::fprintf(stderr,"M105_FACTORY_PROBE_UID_V2_MISSING\n");return 5;}
  using Factory=IDirect3D9*(WINAPI*)(UINT);
  const auto factory=reinterpret_cast<Factory>(
        GetProcAddress(dll,"Direct3DCreate9"));
  if(!factory){std::fprintf(stderr,"M105_FACTORY_PROBE_D3D9_MISSING\n");return 6;}
  HMODULE pointerOwner=nullptr;
  const BOOL valid=GetModuleHandleExW(
      GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|
      GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
      reinterpret_cast<LPCWSTR>(factory),&pointerOwner);
  std::fprintf(stderr,"M105_FACTORY_PROBE_STAGE_1_BOUND"
       " same_module=%u\n",unsigned(valid&&pointerOwner==dll));
  if(!valid||pointerOwner!=dll)return 7;
  // If the factory crashes, the caller prints process 0xC0000005. The
  // standalone probe cannot hide this by forging a positive COM result.
  std::fprintf(stderr,"M105_FACTORY_PROBE_STAGE_2_BEFORE_CALL\n");
  IDirect3D9* d3d=factory(D3D_SDK_VERSION);
  std::fprintf(stderr,"M105_FACTORY_PROBE_STAGE_3_AFTER_CALL"
       " returned_nonnull=%u\n",unsigned(d3d!=nullptr));
  if(!d3d)return 8;
  d3d->Release();
  FreeLibrary(dll);
  std::fprintf(stderr,"M105_OFFICIAL261_FACTORY_CANONICAL_PROCESS_PASS"
       " export_v2=1 canonical_vtable_export=1 factory_nonnull=1\n");
  return 0;
}

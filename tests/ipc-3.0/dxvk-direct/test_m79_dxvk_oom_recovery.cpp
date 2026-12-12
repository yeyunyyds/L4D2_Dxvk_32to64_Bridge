// SPDX-License-Identifier: MIT
// M79 genuine x64 DXVK/Windows Vulkan OOM failure+recovery regression.
// The only failure injection is one-shot, opt-in by explicit DXVK export.
// No fabricated HRESULT and no process exit is accepted as success.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <initializer_list>
#include <stdexcept>
template<class T>struct Com {
  T* p=nullptr;
  ~Com(){if(p)p->Release();}
  T** out(){return &p;}
  T* operator->()const{return p;}
};
static void demand(bool condition,const char* reason) {
  if(!condition)throw std::runtime_error(reason);
}
static void check(HRESULT hr,const char* reason) {
  if(FAILED(hr)){std::fprintf(stderr,"M79_FAILURE %s 0x%08lx\n",
      reason,static_cast<unsigned long>(hr));throw std::runtime_error(reason);}
}
int wmain(int argc,wchar_t** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  try {
    demand(argc==2,"M79 must load EXACT candidate x64 DLL");
    HMODULE library=LoadLibraryExW(argv[1],nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    demand(library!=nullptr,"M79 failed to load real x64 DXVK");
    using Arm=uint32_t(__cdecl*)(uint32_t);
    auto arm=reinterpret_cast<Arm>(
      GetProcAddress(library,"LdbDxvkM79ArmNextAllocationNullV1"));
    auto create=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
      GetProcAddress(library,"Direct3DCreate9"));
    demand(arm&&create,"M79 real DXVK fault injector/factory missing");
    demand(arm(0u)==0u&&arm(3u)==0u,"M79 unknown injection kind accepted");
    HWND window=CreateWindowA("STATIC","M79 failure recovery",
      WS_OVERLAPPEDWINDOW,0,0,128,128,nullptr,nullptr,
      GetModuleHandleA(nullptr),nullptr);
    demand(window!=nullptr,"M79 window");
    ShowWindow(window,SW_SHOW);
    {
      Com<IDirect3D9> api;api.p=create(D3D_SDK_VERSION);
      demand(api.p!=nullptr,"M79 factory");
      D3DPRESENT_PARAMETERS pp{};
      pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
      pp.BackBufferWidth=128;pp.BackBufferHeight=128;
      pp.BackBufferFormat=D3DFMT_A8R8G8B8;pp.hDeviceWindow=window;
      pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
      Com<IDirect3DDevice9> device;
      check(api.p->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,window,
        D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,device.out()),"CreateDevice");
      // A 1x1 DXT1 top-level texture should fail INVALIDCALL independently
      // of the OOM guard. Do not turn invalid texture sizes into successes.
      {
        Com<IDirect3DTexture9> illegal;
        const HRESULT hr=device.p->CreateTexture(1,1,1,0,D3DFMT_DXT1,
           D3DPOOL_MANAGED,illegal.out(),nullptr);
        demand(hr==D3DERR_INVALIDCALL && !illegal.p,
          "M79 DXT1 normalization changed");
      }
      // Each simulated allocator failure goes through actual D3D9 CreateTexture
      // and releases constructor-owned objects. Subsequent identical creations
      // must still succeed and permit real LockRect/unlock operations.
      for(unsigned round=0;round<8;++round)
        for(uint32_t kind: {2u,1u}) {
          demand(arm(kind)==1u,"M79 fault arm failed");
          Com<IDirect3DTexture9> failed;
          const HRESULT hr=device.p->CreateTexture(64,64,1,0,
            D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,failed.out(),nullptr);
          demand(hr==D3DERR_OUTOFVIDEOMEMORY && !failed.p,
            "M79 failed allocation didn't return original OOM HRESULT");
          Com<IDirect3DTexture9> recovered;
          check(device.p->CreateTexture(64,64,1,0,
             D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,recovered.out(),nullptr),
             "successful texture after OOM");
          D3DLOCKED_RECT pixels{};
          check(recovered.p->LockRect(0,&pixels,nullptr,0),"recovery LockRect");
          demand(pixels.pBits!=nullptr,"recovered texture unmappable");
          check(recovered.p->UnlockRect(0),"recovery UnlockRect");
        }
      std::puts("M79_ACTUAL_DXVK_BUFFER_IMAGE_OOM_RECOVERY_AND_DXT1_PARITY_PASS");
    }
    DestroyWindow(window);
    FreeLibrary(library);
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"M79_ACTUAL_DXVK_OOM_RECOVERY_FAIL %s\n",e.what());
    return 1;
  }
}

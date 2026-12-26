// SPDX-License-Identifier: MIT
// C65 real customized DXVK: original 19 ordered dynamic VB/IB Lock/Unlock
// updates versus 2 conservative coalesced DISCARD initializations via v5.
// This test does NOT enable coalescing in the real Bridge Host.
#define wmain c62_uninvoked_probe_entrypoint
#include "test_c62_real_buffer_upload.cpp"
#undef wmain
#include "c65_discard_patch_coalescer.h"

namespace {
void runC65(HMODULE dll){
  auto query=reinterpret_cast<ldb_c62::Query>(
    GetProcAddress(dll,"LdbDxvkQueryBufferUploadsV5"));
  require(query!=nullptr,"C65 missing actual x64 DXVK v5 receiver");
  const auto* receiver=query(ldb_c62::Abi,ldb_c62::Fingerprint);
  require(ldb_c62::compatible(receiver),"C65 actual DXVK v5 ABI");
  auto create=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
    GetProcAddress(dll,"Direct3DCreate9"));
  require(create!=nullptr,"C65 customized DXVK D3D9 factory missing");
  HWND win=CreateWindowA("STATIC","C65 real dynamic VB/IB coalescing",
    WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,nullptr,
    GetModuleHandleA(nullptr),nullptr);
  require(win!=nullptr,"C65 CreateWindow");
  ShowWindow(win,SW_SHOW);
  {
    Com<IDirect3D9> api;
    api.p=create(D3D_SDK_VERSION);
    require(api.p!=nullptr,"C65 DXVK factory");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.hDeviceWindow=win;
    pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> device;
    checked(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
      D3DCREATE_SOFTWARE_VERTEXPROCESSING|D3DCREATE_MULTITHREADED,
      &pp,device.out()),"C65 real DXVK device");
    Com<IDirect3DSurface9> rt,sys;
    checked(device->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
      D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"C65 RT");
    checked(device->SetRenderTarget(0,rt.p),"C65 RT bind");
    checked(device->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
      D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"C65 system memory");
    checked(device->SetFVF(Fvf),"C65 FVF");
    checked(device->SetRenderState(D3DRS_ZENABLE,FALSE),"C65 Z");
    checked(device->SetRenderState(D3DRS_LIGHTING,FALSE),"C65 light");
    checked(device->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"C65 cull");
    for(unsigned cycle=0;cycle<4;++cycle) {
      Com<IDirect3DVertexBuffer9> oldVB,mergedVB;
      Com<IDirect3DIndexBuffer9> oldIB,mergedIB;
      checked(device->CreateVertexBuffer(sizeof(Triangle),
         D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_DEFAULT,
         oldVB.out(),nullptr),"C65 baseline VB");
      checked(device->CreateIndexBuffer(sizeof(Indices),
         D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,
         D3DPOOL_DEFAULT,oldIB.out(),nullptr),"C65 baseline IB");
      checked(device->CreateVertexBuffer(sizeof(Triangle),
         D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_DEFAULT,
         mergedVB.out(),nullptr),"C65 optimized VB");
      checked(device->CreateIndexBuffer(sizeof(Indices),
         D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,
         D3DPOOL_DEFAULT,mergedIB.out(),nullptr),"C65 optimized IB");
      const auto changes=makeUpdates(cycle);
      require(changes.size()==19,"C65 expected 19 original Unlocks");
      ordinaryUpload(oldVB.p,oldIB.p,changes);
      draw(device.p,oldVB.p,oldIB.p);
      const auto baseline=pixels(device.p,rt.p,sys.p);
      std::vector<ldb_c65::Input> candidates;
      candidates.reserve(changes.size());
      for(const auto& u:changes)
        candidates.push_back({u.kind==ldb_c62::VertexBuffer?21u:22u,
          u.kind,u.offset,static_cast<uint32_t>(u.bytes.size()),
          u.flags,u.bytes.data()});
      std::vector<ldb_c65::Output> compacted;
      require(ldb_c65::coalesce(candidates.data(),
         static_cast<uint32_t>(candidates.size()),compacted)==
           ldb_c65::Status::Safe && compacted.size()==2,
           "C65 19 ordered updates not coalesced into 2 known intervals");
      std::array<ldb_c62::Update,2> direct{};
      for(unsigned i=0;i<2;++i) {
        auto& merged=compacted[i];
        direct[i]={merged.id,merged.kind,merged.offset,
          static_cast<uint32_t>(merged.bytes.size()),merged.flags,
          merged.kind==ldb_c62::VertexBuffer?
            static_cast<IUnknown*>(mergedVB.p):
            static_cast<IUnknown*>(mergedIB.p),merged.bytes.data()};
      }
      std::array<ldb_c62::Result,2> results{};
      uint32_t executed=99;
      const auto result=receiver->submit(device.p,300,direct.data(),
        static_cast<uint32_t>(direct.size()),results.data(),
        static_cast<uint32_t>(results.size()),&executed);
      require(result==ldb_c62::Status::Ok && executed==2,
              "C65 real DXVK merged v5 buffer upload rejected");
      for(unsigned i=0;i<2;++i)
        require(results[i].id==direct[i].id &&
                SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
                "C65 real DXVK merged upload result mismatch");
      draw(device.p,mergedVB.p,mergedIB.p);
      const auto actual=pixels(device.p,rt.p,sys.p);
      require(actual==baseline,"C65 19-to-2 real DXVK full-frame pixel mismatch");
      unsigned colored=0;
      std::uint64_t hash=14695981039346656037ull;
      for(uint32_t p:actual) {
        if(p!=Background)++colored;
        hash=(hash^p)*1099511628211ull;
      }
      require(colored>4500 && colored<5000,
              "C65 real DXVK 19-to-2 buffer upload produced no triangle");
      checked(device->SetStreamSource(0,nullptr,0,0),"C65 unbind VB");
      checked(device->SetIndices(nullptr),"C65 unbind IB");
      std::printf("C65_REAL_DXVK_19_TO_2_VB_IB_UPLOAD_PIXEL_PARITY_PASS "
                  "cycle=%u original=19 merged=2 colored=%u hash=%016llx\n",
                  cycle,colored,static_cast<unsigned long long>(hash));
    }
    std::puts("C65_REAL_DXVK_19_TO_2_FOUR_LIFECYCLES_PASS");
  }
  DestroyWindow(win);
}
}
int wmain(int argc,wchar_t** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try {
    require(argc==2,"C65 requires actual built x64 DXVK DLL");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(dll!=nullptr,"C65 real custom DXVK load failed");
    runC65(dll);
    FreeLibrary(dll);
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"C65_REAL_DXVK_MERGED_UPLOAD_FAIL %s win32=%lu\n",
      e.what(),GetLastError());
    return 1;
  }
}

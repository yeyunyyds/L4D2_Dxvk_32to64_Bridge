// SPDX-License-Identifier: MIT
// C50: original PSCS Native state->Draw goes into DXVK internal Draw bodies.
// The baseline and test run on the SAME customized DLL and D3D9 device.
// This verifies actual GPU-command output, NOT merely setter readback.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include "c50_bridge_receiver.h"
#include <vector>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <stdexcept>
#include <chrono>
using namespace ldb_c50;
static void require(bool ok,const char* msg) {
  if(!ok)throw std::runtime_error(msg);
}
static void ok(HRESULT hr,const char* msg) {
  if(FAILED(hr)) {
    std::fprintf(stderr,"C50_COM_ERROR %s 0x%08lx\n",msg,static_cast<unsigned long>(hr));
    throw std::runtime_error(msg);
  }
}
template<class T>struct Com {
  T* p=nullptr;
  ~Com(){if(p)p->Release();}
  T** out(){return &p;}
  T* operator->()const {return p;}
  operator T*()const {return p;}
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
};
static void add(std::vector<uint8_t>& raw,uint16_t op,uint32_t uid,
                uint32_t id,std::initializer_list<uint32_t> body) {
  Record h{op,ldb_c45::NativeLane,uid,id,static_cast<uint32_t>(4*body.size())};
  const auto* ptr=reinterpret_cast<const uint8_t*>(&h);
  raw.insert(raw.end(),ptr,ptr+sizeof(h));
  for(uint32_t v:body) {
    ptr=reinterpret_cast<const uint8_t*>(&v);
    raw.insert(raw.end(),ptr,ptr+sizeof(v));
  }
}
struct TLVertex{float x,y,z,rhw;DWORD color;};
constexpr UINT Size=128;
static std::vector<uint32_t> readPixels(IDirect3DDevice9* d,IDirect3DSurface9* src,
                                       IDirect3DSurface9* sys) {
  ok(d->GetRenderTargetData(src,sys),"GetRenderTargetData");
  D3DLOCKED_RECT lr{};
  ok(sys->LockRect(&lr,nullptr,D3DLOCK_READONLY),"LockRect(sysmem)");
  std::vector<uint32_t> output(Size*Size);
  for(UINT row=0;row<Size;++row)
    std::memcpy(output.data()+row*Size,
      static_cast<const uint8_t*>(lr.pBits)+row*lr.Pitch,Size*4);
  ok(sys->UnlockRect(),"UnlockRect");
  return output;
}
static void draw(IDirect3DDevice9* d,const ReceiverV2* receiver,
                 uint32_t deviceId,bool indexed,bool useReceiver,
                 const std::vector<uint8_t>& bytes,uint32_t count) {
  ok(d->Clear(0,nullptr,D3DCLEAR_TARGET,D3DCOLOR_ARGB(255,2,4,6),1.f,0),"Clear");
  ok(d->BeginScene(),"BeginScene");
  if(useReceiver) {
    PerRecordResult result[16]{};
    uint32_t executed=0;
    auto state=receiver->submit(d,deviceId,bytes.data(),static_cast<uint32_t>(bytes.size()),
                                count,result,16,&executed);
    if(state!=Status::Ok || executed!=count) {
      std::fprintf(stderr,"C50_SUBMIT_FAILED status=%u executed=%u\n",
        static_cast<unsigned>(state),executed);
      throw std::runtime_error("C50 Native state+Draw receiver failed");
    }
    for(uint32_t i=0;i<count;++i)
      ok(static_cast<HRESULT>(result[i].hresult),"C50 per-op HRESULT");
    for(uint32_t i=1;i<count;++i)
      require(result[i].uid==result[i-1].uid+uint32_t(1),"C50 UID ordering or rollover");
  } else {
    ok(d->SetRenderState(D3DRS_ZENABLE,FALSE),"ZEnable");
    ok(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"CullMode");
    ok(d->SetRenderState(D3DRS_LIGHTING,FALSE),"Lighting");
    ok(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"Sampler");
    if(indexed)ok(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),"Direct indexed Draw");
    else ok(d->DrawPrimitive(D3DPT_TRIANGLELIST,0,1),"Direct Draw");
  }
  ok(d->EndScene(),"EndScene");
}
static void test(HMODULE module) {
  auto query=reinterpret_cast<QueryV2>(
    GetProcAddress(module,"LdbDxvkQueryDrawBatchV2"));
  require(query!=nullptr,"C50 versioned DXVK entrypoint missing");
  require(query(Abi+1,ProtocolFingerprint)==nullptr,"ABI mismatch accepted");
  require(query(Abi,ProtocolFingerprint^1)==nullptr,"fingerprint mismatch accepted");
  const auto* receiver=query(Abi,ProtocolFingerprint);
  require(compatible(receiver),"C50 receiver contract mismatch");
  auto create=reinterpret_cast<IDirect3D9* (WINAPI*)(UINT)>(
    GetProcAddress(module,"Direct3DCreate9"));
  require(create!=nullptr,"DXVK Direct3DCreate9 missing");
  HWND win=CreateWindowW(L"STATIC",L"C50 Draw",WS_OVERLAPPEDWINDOW,0,0,Size,Size,
                         nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
  require(win!=nullptr,"CreateWindow");
  Com<IDirect3D9> d3d;
  d3d.p=create(D3D_SDK_VERSION);
  require(d3d.p!=nullptr,"DXVK Direct3DCreate9 failed");
  D3DPRESENT_PARAMETERS pp{};
  pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
  pp.BackBufferFormat=D3DFMT_A8R8G8B8;
  pp.BackBufferWidth=Size;pp.BackBufferHeight=Size;
  pp.hDeviceWindow=win;pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
  Com<IDirect3DDevice9> d;
  ok(d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
          D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,d.out()),"CreateDevice");
  std::puts("C50_REAL_DXVK_DEVICE_CREATED");
  Com<IDirect3DSurface9> rt,sys;
  ok(d->CreateRenderTarget(Size,Size,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,
                           FALSE,rt.out(),nullptr),"CreateRenderTarget");
  ok(d->SetRenderTarget(0,rt),"SetRenderTarget");
  ok(d->CreateOffscreenPlainSurface(Size,Size,D3DFMT_A8R8G8B8,
                                     D3DPOOL_SYSTEMMEM,sys.out(),nullptr),
     "CreateOffscreenPlainSurface");
  const TLVertex vertices[3]{
    {14.5f,14.5f,0.5f,1.0f,D3DCOLOR_ARGB(255,40,180,70)},
    {112.5f,14.5f,0.5f,1.0f,D3DCOLOR_ARGB(255,40,180,70)},
    {64.5f,111.5f,0.5f,1.0f,D3DCOLOR_ARGB(255,40,180,70)}
  };
  const uint16_t indices[3]{0,1,2};
  Com<IDirect3DVertexBuffer9> vb;
  Com<IDirect3DIndexBuffer9> ib;
  const DWORD fvf=D3DFVF_XYZRHW|D3DFVF_DIFFUSE;
  ok(d->CreateVertexBuffer(sizeof(vertices),0,fvf,D3DPOOL_DEFAULT,vb.out(),nullptr),
     "CreateVertexBuffer");
  void* ptr=nullptr;
  ok(vb->Lock(0,0,&ptr,0),"VB Lock");
  std::memcpy(ptr,vertices,sizeof(vertices));
  ok(vb->Unlock(),"VB Unlock");
  ok(d->CreateIndexBuffer(sizeof(indices),0,D3DFMT_INDEX16,D3DPOOL_DEFAULT,
                          ib.out(),nullptr),"CreateIndexBuffer");
  ptr=nullptr;
  ok(ib->Lock(0,0,&ptr,0),"IB Lock");
  std::memcpy(ptr,indices,sizeof(indices));
  ok(ib->Unlock(),"IB Unlock");
  ok(d->SetStreamSource(0,vb,0,sizeof(TLVertex)),"SetStreamSource");
  ok(d->SetIndices(ib),"SetIndices");
  ok(d->SetFVF(fvf),"SetFVF");
  constexpr uint32_t deviceId=42;
  for(int indexed=0;indexed<2;++indexed) {
    std::vector<uint8_t> bytes;
    const uint32_t uid=UINT32_MAX-3;
    add(bytes,RenderState,uid,deviceId,{D3DRS_ZENABLE,FALSE});
    add(bytes,RenderState,uid+1,deviceId,{D3DRS_CULLMODE,D3DCULL_NONE});
    add(bytes,RenderState,uid+2,deviceId,{D3DRS_LIGHTING,FALSE});
    add(bytes,SamplerState,uid+3,deviceId,{0,D3DSAMP_MINFILTER,D3DTEXF_POINT});
    if(indexed)
      add(bytes,DrawIndexedPrimitive,uid+4,deviceId,{D3DPT_TRIANGLELIST,0,0,3,0,1});
    else
      add(bytes,DrawPrimitive,uid+4,deviceId,{D3DPT_TRIANGLELIST,0,1});
    // Reject a malformed trailing record BEFORE the first state change/Draw.
    auto malformed=bytes;
    add(malformed,0xFFFFu,7,deviceId,{123});
    DWORD before=0,after=0;
    ok(d->GetRenderState(D3DRS_CULLMODE,&before),"Read initial CullMode");
    uint32_t executed=999;
    PerRecordResult results[8]{};
    auto invalid=receiver->submit(d,deviceId,malformed.data(),
      static_cast<uint32_t>(malformed.size()),6,results,8,&executed);
    ok(d->GetRenderState(D3DRS_CULLMODE,&after),"Read unchanged CullMode");
    require(invalid==Status::Unsupported&&executed==0&&before==after,
            "C50 all-block preflight must not mutate prefix");
    draw(d,receiver,deviceId,indexed!=0,false,bytes,5);
    auto baseline=readPixels(d,rt,sys);
    draw(d,receiver,deviceId,indexed!=0,true,bytes,5);
    auto viaNative=readPixels(d,rt,sys);
    require(baseline==viaNative,"C50 DXVK Native Draw pixels differ from COM Draw");
    unsigned colored=0;
    for(uint32_t px:baseline)if(px!=D3DCOLOR_ARGB(255,2,4,6))++colored;
    std::printf("C50_REAL_DRAW_PIXEL_PARITY_PASS indexed=%u nonBackground=%u pixels=%zu\n",
                indexed,colored,baseline.size());
    require(colored>500,"C50 triangle did not actually render pixels");
  }
  // Ensure DXVK device finalization completes while all D3D9 resources
  // still use normal COM lifetime; no foreign C++ objects crossed IPC.
  std::puts("C50_REAL_DRAW_VERIFICATION_PASS");
  DestroyWindow(win);
}
int wmain(int argc,wchar_t** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try {
    require(argc==2,"usage: c50_draw.exe <patched DXVK d3d9.dll>");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
       LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(dll!=nullptr,"C50 DXVK DLL load failed");
    test(dll);
    FreeLibrary(dll);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"C50_REAL_DRAW_VERIFICATION_FAIL %s win32=%lu\n",
      e.what(),GetLastError());
    return 1;
  }
}

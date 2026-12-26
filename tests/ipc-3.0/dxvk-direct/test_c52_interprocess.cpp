// SPDX-License-Identifier: MIT
// C52: actual x86 PSCS producer -> x64 PSCS receiver -> real DXVK v3.
// The payload is the ORIGINAL Native-lane byte sequence in a bounded PSCS
// envelope. This is a process-seam test, NOT the production Bridge dispatcher.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include "pscs-core/stream.h"
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include <unordered_map>
#ifdef _WIN64
#include <d3d9.h>
#include "c51_bridge_receiver.h"
#include "c53_host_resource_snapshot.h"
#endif

namespace {
using namespace pscs_core;
constexpr uint16_t Request=0xC52,Response=0xC53;
constexpr uint32_t DeviceId=42, Size=128, Count=9;
struct NativeHeader {uint16_t opcode,lane;uint32_t uid,object,bytes;};
struct Item {uint32_t uid;int32_t hr;};
struct Reply {uint32_t status,executed;Item items[Count];};
static_assert(sizeof(NativeHeader)==16 && sizeof(Item)==8 && sizeof(Reply)==80,
              "C52 wire must be identical on x86 and x64");
void need(bool p,const char* why){if(!p)throw std::runtime_error(why);}
std::unique_ptr<Channel> connect(const std::string& name,
                                  const ldb_ipc_v2::Config& cfg,bool create){
  const auto start=ldb_ipc_v2::milliseconds();
  for(;;){
    try{return std::make_unique<Channel>(name,cfg,create);}
    catch(...){
      if(create||ldb_ipc_v2::milliseconds()-start>=5000)throw;
      std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
  }
}
void append(std::vector<uint8_t>& bytes,uint16_t op,uint32_t uid,
            std::initializer_list<uint32_t> words){
  NativeHeader h{op,4,uid,DeviceId,uint32_t(words.size()*4)};
  const auto* p=reinterpret_cast<const uint8_t*>(&h);
  bytes.insert(bytes.end(),p,p+sizeof(h));
  for(auto v:words){
    p=reinterpret_cast<const uint8_t*>(&v);
    bytes.insert(bytes.end(),p,p+4);
  }
}
std::vector<uint8_t> makeBatch(bool indexed){
  std::vector<uint8_t> b;
  const uint32_t uid=UINT32_MAX-5;
  append(b,105,uid,  {7,0});   // D3DRS_ZENABLE = FALSE
  append(b,105,uid+1,{22,1});  // D3DRS_CULLMODE = NONE
  append(b,105,uid+2,{137,0}); // D3DRS_LIGHTING = FALSE
  append(b,117,uid+3,{0,6,1}); // D3DSAMP_MINFILTER = POINT
  append(b,148,uid+4,{0,21,0,20}); // original x86 VB resource ID
  append(b,152,uid+5,{22});        // original x86 IB resource ID
  append(b,140,uid+6,{0});         // null vertex shader
  append(b,155,uid+7,{0});         // null pixel shader
  if(indexed) append(b,130,uid+8,{4,0,0,3,0,1});
  else        append(b,129,uid+8,{4,0,1});
  need(b.size()<=MaxBody,"native batch too large for PSCS envelope");
  return b;
}
#ifdef _WIN64
void ok(HRESULT hr,const char* message){
  if(FAILED(hr)){std::fprintf(stderr,"C52_HRESULT %s 0x%08lx\n",
       message,static_cast<unsigned long>(hr));throw std::runtime_error(message);}
}
template<class T>struct Com {
  T* p=nullptr;
  ~Com(){if(p)p->Release();}
  T** out(){return &p;}
  T* operator->()const{return p;}
  operator T*()const{return p;}
  Com()=default;Com(const Com&)=delete;Com& operator=(const Com&)=delete;
};
struct Vertex {float x,y,z,rhw;DWORD color;};
std::vector<uint32_t> pixels(IDirect3DDevice9* d,IDirect3DSurface9* rt,
                             IDirect3DSurface9* sys){
  ok(d->GetRenderTargetData(rt,sys),"readback");
  D3DLOCKED_RECT r{};
  ok(sys->LockRect(&r,nullptr,D3DLOCK_READONLY),"lock pixels");
  std::vector<uint32_t> v(Size*Size);
  for(uint32_t y=0;y<Size;++y)
    std::memcpy(v.data()+y*Size,
      reinterpret_cast<const uint8_t*>(r.pBits)+y*r.Pitch,Size*4);
  ok(sys->UnlockRect(),"unlock pixels");
  return v;
}
void loadVB(IDirect3DVertexBuffer9* vb,const Vertex* v){
  void* p=nullptr;ok(vb->Lock(0,0,&p,0),"VB lock");
  std::memcpy(p,v,3*sizeof(Vertex));ok(vb->Unlock(),"VB unlock");
}
void loadIB(IDirect3DIndexBuffer9* ib,const uint16_t* values){
  void* p=nullptr;ok(ib->Lock(0,0,&p,0),"IB lock");
  std::memcpy(p,values,6);ok(ib->Unlock(),"IB unlock");
}
void host(Channel& fwd,Channel& reverse,const char* dllPath){
  HMODULE dll=LoadLibraryExA(dllPath,nullptr,
    LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  need(dll!=nullptr,"custom DXVK DLL not loaded");
  auto query=reinterpret_cast<ldb_c51::QueryV3>(
       GetProcAddress(dll,"LdbDxvkQueryResourceDrawBatchV3"));
  need(query!=nullptr,"C51 v3 ABI export missing");
  const auto* api=query(ldb_c51::Abi,ldb_c51::Fingerprint);
  need(ldb_c51::compatible(api),"C51 v3 ABI mismatch");
  auto create=reinterpret_cast<IDirect3D9* (WINAPI*)(UINT)>(
       GetProcAddress(dll,"Direct3DCreate9"));
  need(create!=nullptr,"D3D9 device factory missing");
  HWND win=CreateWindowA("STATIC","C52 Interprocess",WS_OVERLAPPEDWINDOW,
    0,0,Size,Size,nullptr,nullptr,GetModuleHandleA(nullptr),nullptr);
  need(win!=nullptr,"test window");
  {
    Com<IDirect3D9> d3d;d3d.p=create(D3D_SDK_VERSION);
    need(d3d.p!=nullptr,"DXVK Direct3DCreate9");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.BackBufferWidth=Size;pp.BackBufferHeight=Size;
    pp.hDeviceWindow=win;pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> d;
    ok(d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
      D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,d.out()),"CreateDevice");
    Com<IDirect3DSurface9> rt,sys;
    ok(d->CreateRenderTarget(Size,Size,D3DFMT_A8R8G8B8,
      D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"RT");
    ok(d->SetRenderTarget(0,rt.p),"SetRT");
    ok(d->CreateOffscreenPlainSurface(Size,Size,D3DFMT_A8R8G8B8,
      D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"sys surface");
    const DWORD fvf=D3DFVF_XYZRHW|D3DFVF_DIFFUSE;
    const Vertex vertices[3]={
      {14.5f,14.5f,.5f,1.f,D3DCOLOR_ARGB(255,40,180,70)},
      {112.5f,14.5f,.5f,1.f,D3DCOLOR_ARGB(255,40,180,70)},
      {64.5f,111.5f,.5f,1.f,D3DCOLOR_ARGB(255,40,180,70)}
    };
    const Vertex degenerate[3]={
      {-2.f,-2.f,.5f,1.f,0},{-2.f,-2.f,.5f,1.f,0},{-2.f,-2.f,.5f,1.f,0}};
    const uint16_t inds[3]={0,1,2},badInds[3]={0,0,0};
    Com<IDirect3DVertexBuffer9> vb,alternate;
    Com<IDirect3DIndexBuffer9> ib,altIndex;
    ok(d->CreateVertexBuffer(sizeof(vertices),0,fvf,D3DPOOL_DEFAULT,vb.out(),nullptr),"VB");
    ok(d->CreateVertexBuffer(sizeof(vertices),0,fvf,D3DPOOL_DEFAULT,alternate.out(),nullptr),"alt VB");
    ok(d->CreateIndexBuffer(6,0,D3DFMT_INDEX16,D3DPOOL_DEFAULT,ib.out(),nullptr),"IB");
    ok(d->CreateIndexBuffer(6,0,D3DFMT_INDEX16,D3DPOOL_DEFAULT,altIndex.out(),nullptr),"alt IB");
    loadVB(vb.p,vertices);loadVB(alternate.p,degenerate);
    loadIB(ib.p,inds);loadIB(altIndex.p,badInds);
    ok(d->SetFVF(fvf),"FVF");
    // Same mapping structure and lookup code as the production Bridge Host.
    // Original x86 IDs are never interpreted as pointers in this process.
    std::unordered_map<uint32_t,IDirect3DResource9*> resources{
      {21,vb.p},{22,ib.p}
    };
    std::unordered_map<uint32_t,IDirect3DVertexShader9*> shadersVS;
    std::unordered_map<uint32_t,IDirect3DPixelShader9*> shadersPS;
    StreamReader rx(fwd);StreamWriter tx(reverse,1);
    for(int index=0;index<2;++index){
      const bool indexed=index!=0;
      ok(d->Clear(0,nullptr,D3DCLEAR_TARGET,D3DCOLOR_ARGB(255,2,4,6),1.f,0),"clear A");
      ok(d->BeginScene(),"begin A");
      ok(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"bind VB");
      ok(d->SetIndices(ib.p),"bind IB");
      ok(d->SetVertexShader(nullptr),"null VS");
      ok(d->SetPixelShader(nullptr),"null PS");
      ok(d->SetRenderState(D3DRS_ZENABLE,FALSE),"Z");
      ok(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"cull");
      ok(d->SetRenderState(D3DRS_LIGHTING,FALSE),"light");
      ok(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"sampler");
      if(indexed)ok(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),"baseline DIP");
      else ok(d->DrawPrimitive(D3DPT_TRIANGLELIST,0,1),"baseline DP");
      ok(d->EndScene(),"end A");
      const auto expected=pixels(d.p,rt.p,sys.p);
      unsigned colored=0;
      for(uint32_t px:expected)if(px!=D3DCOLOR_ARGB(255,2,4,6))++colored;
      need(colored>500,"baseline did not draw triangle");
      ok(d->Clear(0,nullptr,D3DCLEAR_TARGET,D3DCOLOR_ARGB(255,2,4,6),1.f,0),"clear B");
      ok(d->BeginScene(),"begin B");
      ok(d->SetStreamSource(0,alternate.p,0,sizeof(Vertex)),"alt VB");
      ok(d->SetIndices(altIndex.p),"alt IB");
      rx.consume([&](const Header& h,const uint8_t* raw){
        need(h.opcode==Request&&h.lane==Lane::Generic&&
          h.object==DeviceId&&h.uid==uint32_t(index+1),"request envelope");
        need(h.bytes>=Count*sizeof(NativeHeader),"native record bounds");
        Reply reply{};
        ldb_c51::PerRecordResult result[Count]{};
        ldb_c53::Snapshot snapshot{};
        need(ldb_c53::build(raw,h.bytes,Count,resources,shadersVS,
                              shadersPS,snapshot),
             "real Host resource-ID snapshot failed");
        need(snapshot.count==2 &&
             snapshot.refs[0].id==21 && snapshot.refs[1].id==22,
             "Host resource-ID snapshot changed");
        reply.status=uint32_t(api->submit(d.p,DeviceId,raw,h.bytes,Count,
                    snapshot.refs.data(),snapshot.count,
                    result,Count,&reply.executed));
        need(reply.status==uint32_t(ldb_c51::Status::Ok)&&
             reply.executed==Count,"v3 receiver execution failed");
        for(uint32_t j=0;j<Count;++j){
          reply.items[j]={result[j].uid,result[j].hresult};
          need(result[j].hresult>=0,"native HRESULT failed");
        }
        tx.append({Response,Lane::Generic,h.uid,DeviceId,sizeof(reply)},&reply);
        return true;
      },1);
      ok(d->EndScene(),"end B");
      need(expected==pixels(d.p,rt.p,sys.p),"interprocess pixels differ");
      std::printf("C52_INTERPROCESS_DXVK_PIXEL_PARITY_PASS indexed=%d pixels=%u\n",
                  index,Size*Size);
    }
    // The final reply credit must be acknowledged before the Host exits.
    auto goal=reverse.shared().producer.published.load(std::memory_order_acquire);
    ldb_ipc_v2::Metrics metrics{};
    need(reverse.wait(true,[&]{
      return reverse.shared().consumer.completed.load(std::memory_order_seq_cst)==goal ||
        !reverse.healthy(std::memory_order_seq_cst);
    },5000,128,reverse.shared().cold.consumerPid.load(),metrics)==ldb_ipc_v2::Result::Success,
       "reply completion");
  }
  DestroyWindow(win);FreeLibrary(dll);
}
#endif
void client(Channel& fwd,Channel& reverse){
  // The real DXVK device may need several seconds to initialize a Vulkan
  // driver. Do not start the per-message 5-second PSCS wait until the
  // actual x64 DXVK Host has constructed its reply publisher.
  const auto start=ldb_ipc_v2::milliseconds();
  while(!reverse.shared().cold.producerPid.load(std::memory_order_acquire)){
    need(ldb_ipc_v2::milliseconds()-start<45000,
         "x64 DXVK Host initialization timeout");
    need(fwd.healthy()&&reverse.healthy(),"x64 Host failed before ready");
    std::this_thread::sleep_for(std::chrono::milliseconds(10));
  }
  StreamWriter tx(fwd,1);StreamReader rx(reverse);
  for(uint32_t index=0;index<2;++index){
    auto bytes=makeBatch(index!=0);
    tx.append({Request,Lane::Generic,index+1,DeviceId,uint32_t(bytes.size())},
              bytes.data());
    rx.consume([&](const Header& h,const uint8_t* data){
      need(h.opcode==Response&&h.lane==Lane::Generic&&
           h.uid==index+1&&h.object==DeviceId&&h.bytes==sizeof(Reply),
           "response envelope");
      Reply response{};std::memcpy(&response,data,sizeof(response));
      need(response.status==0&&response.executed==Count,"v3 status/record count");
      for(uint32_t i=0;i<Count;++i){
        need(response.items[i].uid==uint32_t(UINT32_MAX-5+i),
             "cross-process UID rollover/order");
        need(response.items[i].hr>=0,"per-UID HRESULT");
      }
      return true;
    },1);
    std::printf("C52_X86_CLIENT_UID_REPLY_PASS indexed=%u count=%u\n",index,Count);
  }
}
} // namespace

int main(int argc,char** argv){
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  std::unique_ptr<pscs_core::Channel> fwd,reverse;
  try{
    need(argc==4,"usage: c52.exe client|host <session> <dxvk-dll>");
    const bool isClient=std::strcmp(argv[1],"client")==0;
    need(isClient||std::strcmp(argv[1],"host")==0,"invalid role");
    ldb_ipc_v2::Config cfg{};
    cfg.blockCount=8;cfg.blockBytes=4096;
    cfg.build[0]^=pscs_core::BuildTag^0xC5202026u;
    const std::string base=std::string("ldb-c52-")+argv[2];
    fwd=connect(base+"-fwd",cfg,isClient);
    cfg.direction=1;
    reverse=connect(base+"-rev",cfg,isClient);
    if(isClient)client(*fwd,*reverse);
    else{
#ifdef _WIN64
      host(*fwd,*reverse,argv[3]);
#else
      need(false,"Host must be x64");
#endif
    }
    std::printf("C52_CROSS_PROCESS_PASS role=%s bits=%u\n",
                argv[1],uint32_t(sizeof(void*)*8));
    return 0;
  }catch(const std::exception& e){
    if(fwd)fwd->fault(ldb_ipc_v2::Fault::Handler);
    if(reverse)reverse->fault(ldb_ipc_v2::Fault::Handler);
    std::fprintf(stderr,"C52_CROSS_PROCESS_FAIL %s win32=%lu\n",
                 e.what(),GetLastError());
    return 1;
  }
}

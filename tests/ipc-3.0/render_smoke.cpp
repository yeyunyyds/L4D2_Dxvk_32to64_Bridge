// SPDX-License-Identifier: MIT
// Standalone graphics experiment, not a drop-in game bridge.
// Host is the only process that loads a D3D9 backend or owns GPU resources.
#include "ipc_full/upload_pool.h"
#include "pscs-core/d3d9_backend.h"
#include "pscs-core/production_opcodes.h"
#include <cstdio>
#include <filesystem>
#include <memory>
#include <thread>
#include <vector>
using namespace pscs_core;
using ldb_full::UploadPool;
using ldb_full::Descriptor;
using namespace Commands;
namespace {
constexpr uint32_t PoolBytes=2*1024*1024, DeviceId=42, VB=11, IB=12;
constexpr uint16_t UploadFixture=0x7f01, FinishFixture=0x7f02;
constexpr uint32_t Red=0x00ff0000, Green=0x0000ff00, Background=0x000000ff;
struct Vertex {float x,y,z,rhw;uint32_t color;};
static_assert(sizeof(Vertex)==20,"fixture vertex");
const Vertex vertices[]={{4,4,.5f,1,0xffff0000},{28,4,.5f,1,0xffff0000},{4,28,.5f,1,0xffff0000},
  {36,36,.5f,1,0xff00ff00},{60,36,.5f,1,0xff00ff00},{36,60,.5f,1,0xff00ff00}};
const uint16_t indices[]={3,4,5};
std::unique_ptr<Channel> open(const std::string& name,const ldb_ipc_v2::Config& cfg,bool create){
  const auto start=ldb_ipc_v2::milliseconds();
  for(;;){
    try{return std::make_unique<Channel>(name,cfg,create);}
    catch(...){
      if(create||ldb_ipc_v2::milliseconds()-start>=15000)throw;
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
  }
}
void hrCheck(HRESULT hr,const char* why){
  if(FAILED(hr)){
    std::fprintf(stderr,"%s HRESULT=0x%08x\n",why,uint32_t(hr));throw std::runtime_error(why);
  }
}
#ifdef PSCS_RENDER_HOST
struct BackendUnavailable:std::runtime_error{using std::runtime_error::runtime_error;};
template<class T>struct Release {void operator()(T* p)const{if(p)p->Release();}};
template<class T>using Com=std::unique_ptr<T,Release<T>>;
struct Library{
  HMODULE h=nullptr;
  explicit Library(const std::wstring& path){
    if(path==L"system")h=LoadLibraryExW(L"d3d9.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    else{
      const std::filesystem::path p(path);
      require(p.is_absolute()&&std::filesystem::is_regular_file(p),"backend must be an existing absolute DLL path");
      h=LoadLibraryExW(p.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    }
    require(h!=nullptr,"load selected x64 D3D9 backend");
  }
  ~Library(){if(h)FreeLibrary(h);}
};
struct Window{
  HWND h=nullptr;
  Window(){
    h=CreateWindowExW(0,L"STATIC",L"PSCS Render Smoke",WS_OVERLAPPEDWINDOW,
      CW_USEDEFAULT,CW_USEDEFAULT,128,128,nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
    if(!h)throw BackendUnavailable("window creation unavailable");
  }
  ~Window(){if(h)DestroyWindow(h);}
};
struct Renderer{
  Library library;
  Window window;
  Com<IDirect3D9> d3d;
  Com<IDirect3DDevice9> dev;
  Com<IDirect3DSurface9> target,readback;
  Com<IDirect3DVertexBuffer9> vb;
  Com<IDirect3DIndexBuffer9> ib;
  bool scene=false;
  explicit Renderer(const std::wstring& path):library(path){
    using Factory=IDirect3D9*(WINAPI*)(UINT);
    auto factory=reinterpret_cast<Factory>(GetProcAddress(library.h,"Direct3DCreate9"));
    require(factory!=nullptr,"Direct3DCreate9 export");
    d3d.reset(factory(D3D_SDK_VERSION));
    if(!d3d)throw BackendUnavailable("Direct3DCreate9 unavailable");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.hDeviceWindow=window.h;
    pp.BackBufferWidth=64;pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_UNKNOWN;
    IDirect3DDevice9* p=nullptr;
    auto hr=d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,window.h,
        D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,&p);
    if(FAILED(hr)||!p){
      std::fprintf(stderr,"CreateDevice HRESULT=0x%08x\n",uint32_t(hr));
      throw BackendUnavailable("HAL D3D9 device unavailable");
    }
    dev.reset(p);
    IDirect3DSurface9* surface=nullptr;
    hrCheck(dev->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&surface,nullptr),"target");
    target.reset(surface);surface=nullptr;
    hrCheck(dev->CreateOffscreenPlainSurface(64,64,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&surface,nullptr),"readback");
    readback.reset(surface);
    hrCheck(dev->SetRenderTarget(0,target.get()),"bind target");
    D3DVIEWPORT9 viewport{0,0,64,64,0,1};
    hrCheck(dev->SetViewport(&viewport),"viewport");
    hrCheck(dev->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1),"color op");
    hrCheck(dev->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_DIFFUSE),"color arg");
    hrCheck(dev->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1),"alpha op");
    hrCheck(dev->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_DIFFUSE),"alpha arg");
    hrCheck(dev->SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_DISABLE),"disable stage1");
  }
  IDirect3DDevice9* device(uint32_t id){return id==DeviceId?dev.get():nullptr;}
  IDirect3DVertexBuffer9* vertexBuffer(uint32_t id){return id==VB?vb.get():nullptr;}
  IDirect3DIndexBuffer9* indexBuffer(uint32_t id){return id==IB?ib.get():nullptr;}
  IDirect3DBaseTexture9* texture(uint32_t){return nullptr;}
  IDirect3DVertexShader9* vertexShader(uint32_t){return nullptr;}
  IDirect3DPixelShader9* pixelShader(uint32_t){return nullptr;}
  void upload(uint32_t id,const uint8_t* data,uint32_t bytes){
    require(!scene,"upload inside scene");
    if(id==VB){
      require(!vb&&bytes==sizeof(vertices),"vertex resource shape");
      IDirect3DVertexBuffer9* p=nullptr;
      hrCheck(dev->CreateVertexBuffer(bytes,D3DUSAGE_WRITEONLY,D3DFVF_XYZRHW|D3DFVF_DIFFUSE,D3DPOOL_DEFAULT,&p,nullptr),"create VB");
      vb.reset(p);void* dst=nullptr;
      hrCheck(vb->Lock(0,bytes,&dst,0),"lock VB");
      std::memcpy(dst,data,bytes);hrCheck(vb->Unlock(),"unlock VB");
    }else if(id==IB){
      require(!ib&&bytes==sizeof(indices),"index resource shape");
      IDirect3DIndexBuffer9* p=nullptr;
      hrCheck(dev->CreateIndexBuffer(bytes,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&p,nullptr),"create IB");
      ib.reset(p);void* dst=nullptr;
      hrCheck(ib->Lock(0,bytes,&dst,0),"lock IB");
      std::memcpy(dst,data,bytes);hrCheck(ib->Unlock(),"unlock IB");
    }else throw std::runtime_error("unknown upload object");
  }
  void finish(uint32_t (&pixels)[3]){
    require(!scene&&vb&&ib,"scene/resource completion");
    hrCheck(dev->GetRenderTargetData(target.get(),readback.get()),"GPU readback");
    D3DLOCKED_RECT rect{};
    hrCheck(readback->LockRect(&rect,nullptr,D3DLOCK_READONLY),"lock readback");
    const auto* p=static_cast<const uint8_t*>(rect.pBits);
    const uint32_t xy[3][2]={{9,9},{41,41},{32,32}};
    for(uint32_t i=0;i<3;++i){
      std::memcpy(&pixels[i],p+xy[i][1]*rect.Pitch+xy[i][0]*4,4);
      pixels[i]&=0x00ffffff;
    }
    hrCheck(readback->UnlockRect(),"unlock readback");
    require(pixels[0]==Red&&pixels[1]==Green&&pixels[2]==Background,"pixel verification");
  }
};
#endif
}
int wmain(int argc,wchar_t** argv){
  std::unique_ptr<Channel> forward,reverse;
  try{
#ifdef PSCS_RENDER_HOST
    static_assert(sizeof(void*)==8,"x64 host");
    require(argc==3,"host session backend-path-or-system");
#else
    static_assert(sizeof(void*)==4,"x86 client");
    require(argc==2,"client session");
#endif
    const std::wstring id=argv[1];
    require(!id.empty()&&id.size()<80,"session id");
    const std::string name="pscs-render-"+std::string(id.begin(),id.end());
    ldb_ipc_v2::Config cfg;cfg.blockCount=64;cfg.blockBytes=4096;cfg.build[0]^=BuildTag^0x52454e44u;
    const auto codes=productionOpcodes();
    require(codes.lookup(UploadFixture)==DeviceOp::Count&&codes.lookup(FinishFixture)==DeviceOp::Count,"fixture opcode collision");
#ifdef PSCS_RENDER_HOST
    // If the CI machine has no display/HAL, classify that separately from a
    // transport or render failure. Local DXVK mode requires successful rendering.
    Renderer renderer(argv[2]);
    forward=open(name+"-forward",cfg,false);
    cfg.direction=1;reverse=open(name+"-reverse",cfg,false);
    UploadPool pool(name+"-pool",PoolBytes,false,cfg);
    StreamWriter replies(*reverse,1);StreamReader reader(*forward);
    D3D9Backend<Renderer> backend(renderer);
    uint32_t uid=0,draws=0,uploads=0;bool done=false;
    while(!done){
      reader.consume([&](const pscs_core::Header& h,const uint8_t* p){
        require(!done&&h.uid==uid++,"render command order");
        if(h.opcode==UploadFixture){
          require(h.lane==Lane::Upload&&h.bytes==sizeof(Descriptor),"upload descriptor");
          Descriptor d{};std::memcpy(&d,p,sizeof(d));
          renderer.upload(h.object,pool.acquire(d),d.bytes);
          require(pool.release(d)&&forward->notifyCredits(),"upload release");++uploads;
        }else if(h.opcode==FinishFixture){
          require(h.lane==Lane::Control&&!h.bytes&&h.object==DeviceId&&draws==2&&uploads==2,"finish fence");
          uint32_t pixels[3]{};renderer.finish(pixels);
          replies.append({FinishFixture,Lane::Control,h.uid,DeviceId,sizeof(pixels)},pixels);
          done=true;
        }else if(h.lane==Lane::Scalar){
          const auto op=codes.lookup(h.opcode);
          if(op==DeviceOp::Draw||op==DeviceOp::DrawIndexed){require(renderer.scene,"draw outside scene");++draws;}
          require(dispatchDevice(codes,backend,[](const pscs_core::Header&,int32_t hr){hrCheck(hr,"typed D3D9 operation");},h,p)
            ==DispatchResult::Executed,"typed dispatch");
        }else{
          require(h.lane==Lane::Control&&h.object==DeviceId,"control header");
          if(h.opcode==IDirect3DDevice9Ex_SetFVF&&h.bytes==4){
            uint32_t f=0;std::memcpy(&f,p,4);hrCheck(renderer.dev->SetFVF(f),"FVF");
          }else if(h.opcode==IDirect3DDevice9Ex_Clear&&h.bytes==0){
            hrCheck(renderer.dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xff0000ff,1,0),"clear");
          }else if(h.opcode==IDirect3DDevice9Ex_BeginScene&&!h.bytes&&!renderer.scene){
            hrCheck(renderer.dev->BeginScene(),"begin scene");renderer.scene=true;
          }else if(h.opcode==IDirect3DDevice9Ex_EndScene&&!h.bytes&&renderer.scene){
            hrCheck(renderer.dev->EndScene(),"end scene");renderer.scene=false;
          }else return false;
        }
        return true;
      },128);
    }
    std::printf("PSCS_RENDER_HOST_PASS bits=64 commands=%u draws=%u uploads=%u\n",uid,draws,uploads);
#else
    forward=open(name+"-forward",cfg,true);
    cfg.direction=1;reverse=open(name+"-reverse",cfg,true);
    UploadPool pool(name+"-pool",PoolBytes,true,cfg);
    StreamWriter writer(*forward,8);StreamReader replies(*reverse);
    const auto t=ldb_ipc_v2::milliseconds();
    while(!forward->shared().cold.consumerPid.load(std::memory_order_acquire)||
      !reverse->shared().cold.producerPid.load(std::memory_order_acquire)){
      require(ldb_ipc_v2::milliseconds()-t<15000,"Host startup");std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    uint32_t uid=0;
    auto emit=[&](uint16_t op,Lane lane,std::initializer_list<uint32_t> words){
      writer.flushDue();writer.append({op,lane,uid++,DeviceId,uint32_t(words.size()*4)},words.begin());
    };
    auto upload=[&](uint32_t object,const void* bytes,uint32_t size){
      Descriptor d{};require(pool.allocate(size,d),"allocate upload");
      std::memcpy(pool.pointer(d),bytes,size);d.bytes=size;pool.publish(d);
      writer.append({UploadFixture,Lane::Upload,uid++,object,sizeof(d)},&d);
    };
    upload(VB,vertices,sizeof(vertices));upload(IB,indices,sizeof(indices));
    emit(IDirect3DDevice9Ex_SetVertexShader,Lane::Scalar,{0});
    emit(IDirect3DDevice9Ex_SetPixelShader,Lane::Scalar,{0});
    emit(IDirect3DDevice9Ex_SetTexture,Lane::Scalar,{0,0});
    emit(IDirect3DDevice9Ex_SetRenderState,Lane::Scalar,{D3DRS_LIGHTING,FALSE});
    emit(IDirect3DDevice9Ex_SetRenderState,Lane::Scalar,{D3DRS_CULLMODE,D3DCULL_NONE});
    emit(IDirect3DDevice9Ex_SetRenderState,Lane::Scalar,{D3DRS_ZENABLE,D3DZB_FALSE});
    emit(IDirect3DDevice9Ex_SetRenderState,Lane::Scalar,{D3DRS_ALPHABLENDENABLE,FALSE});
    emit(IDirect3DDevice9Ex_SetRenderState,Lane::Scalar,{D3DRS_SRGBWRITEENABLE,FALSE});
    emit(IDirect3DDevice9Ex_SetFVF,Lane::Control,{D3DFVF_XYZRHW|D3DFVF_DIFFUSE});
    emit(IDirect3DDevice9Ex_SetStreamSource,Lane::Scalar,{0,VB,0,sizeof(Vertex)});
    emit(IDirect3DDevice9Ex_SetIndices,Lane::Scalar,{IB});
    emit(IDirect3DDevice9Ex_Clear,Lane::Control,{});
    emit(IDirect3DDevice9Ex_BeginScene,Lane::Control,{});
    emit(IDirect3DDevice9Ex_DrawPrimitive,Lane::Scalar,{D3DPT_TRIANGLELIST,0,1});
    emit(IDirect3DDevice9Ex_DrawIndexedPrimitive,Lane::Scalar,{D3DPT_TRIANGLELIST,0,3,3,0,1});
    emit(IDirect3DDevice9Ex_EndScene,Lane::Control,{});
    const uint32_t fence=uid;
    emit(FinishFixture,Lane::Control,{});
    replies.consume([&](const pscs_core::Header& h,const uint8_t* p){
      uint32_t pixels[3]{};
      if(h.opcode!=FinishFixture||h.lane!=Lane::Control||h.uid!=fence||h.object!=DeviceId||h.bytes!=sizeof(pixels))return false;
      std::memcpy(pixels,p,sizeof(pixels));
      return pixels[0]==Red&&pixels[1]==Green&&pixels[2]==Background;
    },1);
    const uint32_t last=forward->shared().producer.published.load(std::memory_order_acquire);
    Metrics m;
    require(forward->wait(true,[&]{return !forward->healthy(std::memory_order_seq_cst)||
      forward->shared().consumer.completed.load(std::memory_order_seq_cst)==last;},
      5000,128,forward->shared().cold.consumerPid.load(),m)==ldb_ipc_v2::Result::Success&&
      forward->healthy()&&forward->shared().consumer.completed.load()==last,"final forward credit");
    std::printf("PSCS_RENDER_CLIENT_PASS bits=32 commands=%u red=ff0000 green=00ff00 background=0000ff mapped_bytes=%u\n",
        uid,forward->bytes()+reverse->bytes()+PoolBytes);
#endif
    return 0;
#ifdef PSCS_RENDER_HOST
  }catch(const BackendUnavailable& e){
    std::fprintf(stderr,"PSCS_RENDER_BACKEND_UNAVAILABLE %s\n",e.what());return 77;
#endif
  }catch(const std::exception& e){
    if(forward)forward->fault(Fault::Handler);
    if(reverse)reverse->fault(Fault::Handler);
    std::fprintf(stderr,"PSCS_RENDER_FAIL %s\n",e.what());return 1;
  }
}

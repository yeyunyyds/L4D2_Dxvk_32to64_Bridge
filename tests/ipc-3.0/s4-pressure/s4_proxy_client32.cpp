// SPDX-License-Identifier: MIT
// S4 mixed-command pressure proxy using only public Direct3D9 interfaces.
// Requires an authentic x86 Bridge Client DLL, a real x64 Host, custom DXVK.
// Synthetic workload only: these measurements are NOT game FPS.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <inttypes.h>
#include <array>
#include <algorithm>
#include <string>

namespace {
void require(bool ok,const char* reason) {
  if(!ok) throw std::runtime_error(reason);
}
void checked(HRESULT hr,const char* operation) {
  if(FAILED(hr)) {
    std::fprintf(stderr,"S4_HRESULT operation=%s hr=0x%08lx\n",
                 operation,static_cast<unsigned long>(hr));
    throw std::runtime_error(operation);
  }
}
template<class T> struct Com {
  T* p=nullptr;
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
  ~Com() { clear(); }
  void clear() { if(p) {p->Release();p=nullptr;} }
  T** out() {require(!p,"COM output must start empty");return &p;}
  T* operator->()const{return p;}
};
constexpr unsigned Side=128;
constexpr unsigned Banks=4;
constexpr D3DCOLOR Background=D3DCOLOR_ARGB(255,2,4,6);
constexpr DWORD Fvf=D3DFVF_XYZRHW|D3DFVF_DIFFUSE;
struct Vertex {float x,y,z,rhw;DWORD color;};
static_assert(sizeof(Vertex)==20,"Unexpected D3D9 vertex packing");
constexpr uint16_t Indices[3]={0,1,2};
const Vertex Shape[3]={
  {14.5f,14.5f,0.5f,1.f,0},
  {112.5f,14.5f,0.5f,1.f,0},
  {64.5f,111.5f,0.5f,1.f,0}
};
std::uint64_t qpc() {
  LARGE_INTEGER t{};
  require(QueryPerformanceCounter(&t)!=FALSE,"QPC failed");
  return static_cast<std::uint64_t>(t.QuadPart);
}
double toUs(std::uint64_t delta) {
  static double hz=[]() {LARGE_INTEGER f{};
    require(QueryPerformanceFrequency(&f)!=FALSE && f.QuadPart>0,"QPF failed");
    return static_cast<double>(f.QuadPart);
  }();
  return (double(delta)*1000000.)/hz;
}
std::uint64_t filetimeTicks(FILETIME ft) {
  ULARGE_INTEGER u{};
  u.LowPart=ft.dwLowDateTime;u.HighPart=ft.dwHighDateTime;
  return u.QuadPart;
}
std::uint64_t processCpuTicks() {
  FILETIME created{},exited{},kernel{},user{};
  require(GetProcessTimes(GetCurrentProcess(),&created,&exited,&kernel,&user)!=FALSE,
          "GetProcessTimes failed");
  return filetimeTicks(kernel)+filetimeTicks(user);
}
unsigned parseInt(const char* s,unsigned min,unsigned max) {
  require(s && *s && s[0]!='-', "invalid unsigned argument");
  char* end=nullptr;
  const unsigned long value=std::strtoul(s,&end,10);
  require(end && *end=='\0' && value>=min && value<=max, "argument out of bounds");
  return static_cast<unsigned>(value);
}
struct FrameStats {
  std::uint64_t total=0,upload=0,state=0,draw=0,readback=0,create=0;
  unsigned colored=0;
  std::uint64_t hash=14695981039346656037ull;
};
struct BufferPair {
  Com<IDirect3DVertexBuffer9> vb;
  Com<IDirect3DIndexBuffer9> ib;
};
DWORD cycleColor(unsigned seed,unsigned cycle,unsigned draw) {
  const unsigned r=30u+(seed+cycle*29u+draw*13u)%180u;
  const unsigned g=30u+(seed*3u+cycle*11u+draw*7u)%180u;
  const unsigned b=30u+(seed*5u+cycle*17u+draw*5u)%180u;
  return D3DCOLOR_ARGB(255,r,g,b);
}
void upload(BufferPair& pair,unsigned seed,unsigned cycle,unsigned draw) {
  Vertex finalVerts[3]{};
  Vertex discardVerts[3]{};
  std::memcpy(finalVerts,Shape,sizeof(Shape));
  std::memcpy(discardVerts,Shape,sizeof(Shape));
  const DWORD color=cycleColor(seed,cycle,draw);
  for(unsigned i=0;i<3;++i) {
    finalVerts[i].color=color;
    discardVerts[i].color=D3DCOLOR_ARGB(255,214,17,197);
  }
  const uint16_t invalid[3]={0,0,0};
  void* dst=nullptr;
  checked(pair.vb->Lock(0,sizeof(discardVerts),&dst,D3DLOCK_DISCARD),"VB DISCARD");
  std::memcpy(dst,discardVerts,sizeof(discardVerts));
  checked(pair.vb->Unlock(),"VB DISCARD Unlock");
  checked(pair.ib->Lock(0,sizeof(invalid),&dst,D3DLOCK_DISCARD),"IB DISCARD");
  std::memcpy(dst,invalid,sizeof(invalid));
  checked(pair.ib->Unlock(),"IB DISCARD Unlock");
  // 17 interleaved tiny NOOVERWRITE patches restore actual draw contents:
  // 6 x 2-byte VB, 3 x 2-byte IB, 8 x 1-byte VB = 19 Unlocks total.
  for(unsigned i=0;i<3;++i) {
    for(unsigned half=0;half<2;++half) {
      const unsigned ofs=static_cast<unsigned>(i*sizeof(Vertex)+offsetof(Vertex,color)+2*half);
      const auto* bytes=reinterpret_cast<const uint8_t*>(&finalVerts[i].color);
      checked(pair.vb->Lock(ofs,2,&dst,D3DLOCK_NOOVERWRITE),"patch VB 2");
      std::memcpy(dst,bytes+2*half,2);
      checked(pair.vb->Unlock(),"patch VB Unlock");
    }
    checked(pair.ib->Lock(i*2u,2,&dst,D3DLOCK_NOOVERWRITE),"patch IB");
    std::memcpy(dst,Indices+i,2);
    checked(pair.ib->Unlock(),"patch IB Unlock");
  }
  for(unsigned i=0;i<8;++i) {
    const unsigned v=(i+cycle+draw)%3, byte=i%4;
    const unsigned ofs=static_cast<unsigned>(v*sizeof(Vertex)+offsetof(Vertex,color)+byte);
    const auto* bytes=reinterpret_cast<const uint8_t*>(&finalVerts[v].color);
    checked(pair.vb->Lock(ofs,1,&dst,D3DLOCK_NOOVERWRITE),"patch VB 1");
    std::memcpy(dst,bytes+byte,1);
    checked(pair.vb->Unlock(),"patch VB 1 Unlock");
  }
}
void collect(IDirect3DDevice9* d, IDirect3DSurface9* rt,
             IDirect3DSurface9* sys,FrameStats& out) {
  checked(d->GetRenderTargetData(rt,sys),"GetRenderTargetData");
  D3DLOCKED_RECT lock{};
  checked(sys->LockRect(&lock,nullptr,D3DLOCK_READONLY),"RT readback Lock");
  for(unsigned y=0;y<Side;++y) {
    const auto* line=reinterpret_cast<const uint8_t*>(lock.pBits)+y*lock.Pitch;
    for(unsigned x=0;x<Side;++x) {
      std::uint32_t pixel=0;
      std::memcpy(&pixel,line+4*x,4);
      if(pixel!=Background) ++out.colored;
      out.hash=(out.hash^std::uint64_t(pixel))*1099511628211ull;
    }
  }
  checked(sys->UnlockRect(),"RT readback Unlock");
}
void frame(IDirect3DDevice9* d, IDirect3DSurface9* rt,
           IDirect3DSurface9* sys,unsigned cycle,unsigned draws,unsigned seed) {
  const auto begin=qpc(),cpuBefore=processCpuTicks();
  FrameStats stat{};
  std::array<BufferPair,Banks> bank;
  auto t0=qpc();
  for(auto& b:bank) {
    checked(d->CreateVertexBuffer(sizeof(Shape),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
              Fvf,D3DPOOL_DEFAULT,b.vb.out(),nullptr),"CreateVertexBuffer");
    checked(d->CreateIndexBuffer(sizeof(Indices),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
              D3DFMT_INDEX16,D3DPOOL_DEFAULT,b.ib.out(),nullptr),"CreateIndexBuffer");
  }
  stat.create+=qpc()-t0;
  checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"Clear");
  checked(d->BeginScene(),"BeginScene");
  for(unsigned i=0;i<draws;++i) {
    auto& buffer=bank[(i+cycle)%Banks];
    t0=qpc();
    upload(buffer,seed,cycle,i);
    stat.upload+=qpc()-t0;
    t0=qpc();
    checked(d->SetFVF(Fvf),"SetFVF");
    checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"Set Z");
    checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"Set Cull");
    checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"Set Lighting");
    checked(d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE),"Set Blend");
    checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"Set Sampler");
    checked(d->SetTexture(0,nullptr),"SetTexture null");
    checked(d->SetStreamSource(0,buffer.vb.p,0,sizeof(Vertex)),"SetStreamSource");
    checked(d->SetIndices(buffer.ib.p),"SetIndices");
    // Null VS/PS reassertion only. Actual non-null shader switches belong
    // to the S1 feature gate, and MUST NOT be claimed by this S4 fixture.
    checked(d->SetVertexShader(nullptr),"SetVertexShader null");
    checked(d->SetPixelShader(nullptr),"SetPixelShader null");
    stat.state+=qpc()-t0;
    t0=qpc();
    if((cycle+i)&1u) {
      checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
              "DrawIndexedPrimitive");
    } else {
      checked(d->DrawPrimitive(D3DPT_TRIANGLELIST,0,1),"DrawPrimitive");
    }
    stat.draw+=qpc()-t0;
  }
  checked(d->EndScene(),"EndScene");
  t0=qpc();
  collect(d,rt,sys,stat);
  stat.readback+=qpc()-t0;
  require(stat.colored==4753,"unexpected triangle pixel count");
  checked(d->SetStreamSource(0,nullptr,0,0),"unbind stream");
  checked(d->SetIndices(nullptr),"unbind IB");
  const auto end=qpc(),cpuAfter=processCpuTicks();
  stat.total=end-begin;
  const auto f=[&](std::uint64_t ticks)->unsigned long long {
    return static_cast<unsigned long long>(toUs(ticks)+0.5);
  };
  std::printf(
     "S4_REAL_FRAME cycle=%u draws=%u colored=%u hash=%016" PRIx64
     " wall_us=%llu client_cpu_us=%llu create_api_us=%llu upload_api_us=%llu"
     " state_api_us=%llu draw_api_us=%llu readback_api_us=%llu"
     " unlocks=%u payload_bytes=%u shader_mode=null\n",
     cycle,draws,stat.colored,stat.hash,
     f(stat.total),
     static_cast<unsigned long long>((cpuAfter-cpuBefore)/10),
     f(stat.create),f(stat.upload),f(stat.state),f(stat.draw),f(stat.readback),
     draws*19u,draws*92u);
}
} // namespace

int main(int argc,char** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try {
    require(argc==5,"usage: s4_proxy_client32.exe <bridge_dll> <cycles:2..32> <draws:1..256> <seed:1..65535>");
    const unsigned cycles=parseInt(argv[2],2,32);
    const unsigned draws=parseInt(argv[3],1,256);
    const unsigned seed=parseInt(argv[4],1,65535);
    require(cycles%2==0,"cycles must permit a middle Reset");
    std::printf("S4_REAL_BEGIN cycles=%u draws=%u seed=%u reset_after=%u banks=%u\n",
                cycles,draws,seed,cycles/2,Banks);
    HMODULE dll=LoadLibraryExA(argv[1],nullptr,
         LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(dll!=nullptr,"real x86 Bridge client DLL failed LoadLibrary");
    using Factory=IDirect3D9* (WINAPI*)(UINT);
    const auto factory=reinterpret_cast<Factory>(GetProcAddress(dll,"Direct3DCreate9"));
    require(factory!=nullptr,"Bridge client missing Direct3DCreate9 export");
    HWND win=CreateWindowA("STATIC","S4 Bridge pressure",WS_OVERLAPPEDWINDOW,
                  0,0,Side,Side,nullptr,nullptr,GetModuleHandleA(nullptr),nullptr);
    require(win!=nullptr,"CreateWindow failed");
    ShowWindow(win,SW_SHOW);
    {
      Com<IDirect3D9> d3d;
      d3d.p=factory(D3D_SDK_VERSION);
      require(d3d.p!=nullptr,"Direct3DCreate9 returned null");
      D3DPRESENT_PARAMETERS pp{};
      pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
      pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
      pp.BackBufferFormat=D3DFMT_A8R8G8B8;pp.hDeviceWindow=win;
      pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
      Com<IDirect3DDevice9> d;
      checked(d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
                  D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,d.out()),"CreateDevice");
      Com<IDirect3DSurface9> rt,sys,backbuffer;
      checked(d->GetRenderTarget(0,backbuffer.out()),"GetRenderTarget");
      auto targets=[&]() {
        checked(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
               D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"CreateRenderTarget");
        checked(d->SetRenderTarget(0,rt.p),"SetRenderTarget");
        checked(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
               D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"CreateSysSurface");
      };
      targets();
      for(unsigned i=0;i<cycles/2;++i) frame(d.p,rt.p,sys.p,i,draws,seed);
      checked(d->SetRenderTarget(0,backbuffer.p),"restore backbuffer");
      rt.clear();sys.clear();backbuffer.clear();
      checked(d->Reset(&pp),"actual Reset");
      std::puts("S4_REAL_RESET_PASS");
      checked(d->GetRenderTarget(0,backbuffer.out()),"GetRenderTarget after Reset");
      targets();
      for(unsigned i=cycles/2;i<cycles;++i) frame(d.p,rt.p,sys.p,i,draws,seed);
      checked(d->Present(nullptr,nullptr,nullptr,nullptr),"Present");
    }
    DestroyWindow(win);
    FreeLibrary(dll);
    std::printf("S4_REAL_COMPLETE cycles=%u draws=%u\n",cycles,draws);
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"S4_REAL_FAIL reason=%s win32=%lu\n",e.what(),GetLastError());
    return 1;
  }
}

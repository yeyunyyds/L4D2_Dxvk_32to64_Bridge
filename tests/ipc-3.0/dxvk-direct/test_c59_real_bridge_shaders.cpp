// SPDX-License-Identifier: MIT
// C59: synthetic x86 game drives REAL Bridge x86 DLL -> REAL x64 Host ->
// custom DXVK v3, with new non-null VS/PS before and AFTER D3D9 Reset.
// No simulated IPC, no SDK-generated D3D9 fallback, no game installation.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <d3dcompiler.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>
namespace {
template<class T>struct Com {
  T* p=nullptr;
  ~Com(){if(p)p->Release();}
  T** out(){return &p;}
  T* operator->()const{return p;}
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
};
void require(bool b,const char* reason) {
  if(!b)throw std::runtime_error(reason);
}
void checked(HRESULT h,const char* name) {
  if(FAILED(h)) {
    std::fprintf(stderr,"C59_HRESULT name=%s hr=0x%08lx\n",
        name,static_cast<unsigned long>(h));
    throw std::runtime_error(name);
  }
}
constexpr unsigned Side=128;
constexpr D3DCOLOR Background=D3DCOLOR_ARGB(255,2,4,6);
struct Vertex {float position[4];float color[4];};
const Vertex Triangle[3]{
  {{-.8f,-.8f,.5f,1.f},{.1f,.8f,.25f,1.f}},
  {{0.f,.8f,.5f,1.f},{.9f,.3f,.15f,1.f}},
  {{.8f,-.8f,.5f,1.f},{.25f,.15f,.95f,1.f}}
};
const uint16_t Indices[3]{0,1,2};
const char* VsText=R"(
  struct In {float4 position: POSITION0; float4 color: COLOR0;};
  struct Out {float4 position: POSITION0; float4 color: COLOR0;};
  Out main(In i) {Out o; o.position=i.position; o.color=i.color; return o;}
)";
const char* PsText=R"(
  float4 main(float4 color: COLOR0): COLOR0 {return color;}
)";
using CompileFn=decltype(&D3DCompile);
void compile(CompileFn compiler,const char* text,const char* profile,
             Com<ID3DBlob>& code) {
  Com<ID3DBlob> errors;
  HRESULT h=compiler(text,std::strlen(text),"c59-inline-hlsl",
            nullptr,nullptr,"main",profile,D3DCOMPILE_OPTIMIZATION_LEVEL3,
            0,code.out(),errors.out());
  if(FAILED(h)&&errors.p)
    std::fprintf(stderr,"C59_COMPILE_ERROR %s: %.*s\n",profile,
        static_cast<int>(errors->GetBufferSize()),
        static_cast<const char*>(errors->GetBufferPointer()));
  checked(h,"C59 D3DCompile");
}
void upload(IDirect3DVertexBuffer9* vb) {
  void* p=nullptr;
  checked(vb->Lock(0,0,&p,0),"VB Lock");
  std::memcpy(p,Triangle,sizeof(Triangle));
  checked(vb->Unlock(),"VB Unlock");
}
void upload(IDirect3DIndexBuffer9* ib) {
  void* p=nullptr;
  checked(ib->Lock(0,0,&p,0),"IB Lock");
  std::memcpy(p,Indices,sizeof(Indices));
  checked(ib->Unlock(),"IB Unlock");
}
struct Frame {
  unsigned colored=0;
  uint64_t hash=14695981039346656037ull;
};
Frame readPixels(IDirect3DDevice9* d,IDirect3DSurface9* rt,
                 IDirect3DSurface9* sys) {
  checked(d->GetRenderTargetData(rt,sys),"C59 GetRenderTargetData");
  D3DLOCKED_RECT locked{};
  checked(sys->LockRect(&locked,nullptr,D3DLOCK_READONLY),"C59 Sysmem Lock");
  Frame result{};
  for(unsigned row=0;row<Side;++row) {
    const auto* bytes=static_cast<const uint8_t*>(locked.pBits)+locked.Pitch*row;
    for(unsigned x=0;x<Side;++x) {
      uint32_t px{};
      std::memcpy(&px,bytes+4*x,4);
      if(px!=Background)++result.colored;
      result.hash=(result.hash^px)*1099511628211ull;
    }
  }
  checked(sys->UnlockRect(),"C59 Sysmem Unlock");
  return result;
}
void runFrame(IDirect3DDevice9* d,IDirect3DSurface9* rt,
              IDirect3DSurface9* sys,
              const DWORD* vsTokens,const DWORD* psTokens,
              unsigned cycle) {
  // New Host-local VB, IB, nonnull VS, nonnull PS and declaration
  // are made each time, destroyed only AFTER a complete Draw/readback.
  Com<IDirect3DVertexBuffer9> vb;
  Com<IDirect3DIndexBuffer9> ib;
  Com<IDirect3DVertexShader9> vs;
  Com<IDirect3DPixelShader9> ps;
  Com<IDirect3DVertexDeclaration9> declaration;
  checked(d->CreateVertexBuffer(sizeof(Triangle),0,0,
          D3DPOOL_DEFAULT,vb.out(),nullptr),"C59 CreateVB");
  checked(d->CreateIndexBuffer(sizeof(Indices),0,D3DFMT_INDEX16,
          D3DPOOL_DEFAULT,ib.out(),nullptr),"C59 CreateIB");
  upload(vb.p);upload(ib.p);
  checked(d->CreateVertexShader(vsTokens,vs.out()),"C59 Create nonnull VS");
  checked(d->CreatePixelShader(psTokens,ps.out()),"C59 Create nonnull PS");
  const D3DVERTEXELEMENT9 vertexElements[]{
    {0,0,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_POSITION,0},
    {0,16,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_COLOR,0},
    D3DDECL_END()
  };
  checked(d->CreateVertexDeclaration(vertexElements,declaration.out()),
          "C59 CreateVertexDeclaration");
  checked(d->SetVertexDeclaration(declaration.p),"C59 SetVertexDeclaration");
  checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"C59 Clear");
  checked(d->BeginScene(),"C59 BeginScene");
  // Nine continuous original Bridge Native commands. The experimental
  // Host is only allowed to bypass D3D9 replay on a real v3 Draw batch.
  checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"C59 Z off");
  checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"C59 Cull off");
  checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"C59 Lighting off");
  checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"C59 Sampler");
  checked(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"C59 stream VB");
  checked(d->SetIndices(ib.p),"C59 indices IB");
  checked(d->SetVertexShader(vs.p),"C59 bind nonnull VS");
  checked(d->SetPixelShader(ps.p),"C59 bind nonnull PS");
  checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),"C59 Draw");
  checked(d->EndScene(),"C59 EndScene");
  const Frame frame=readPixels(d,rt,sys);
  require(frame.colored>500 && frame.colored<Side*Side/2,
          "C59 actual shader draw absent/full surface corruption");
  std::printf("C59_REAL_BRIDGE_NON_NULL_SHADER_PIXEL_PASS cycle=%u "
              "colored=%u hash=%016llx\n",
              cycle,frame.colored,
              static_cast<unsigned long long>(frame.hash));
  // Explicitly break all bindings, including BOTH shader programs, before
  // releasing the COM objects through the genuine x86 Bridge wrappers.
  checked(d->SetVertexShader(nullptr),"C59 unbind VS");
  checked(d->SetPixelShader(nullptr),"C59 unbind PS");
  checked(d->SetStreamSource(0,nullptr,0,0),"C59 unbind VB");
  checked(d->SetIndices(nullptr),"C59 unbind IB");
  checked(d->SetVertexDeclaration(nullptr),"C59 unbind declaration");
}
}
int main(int argc,char** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try {
    if(argc==2 && std::strcmp(argv[1],"--compile-hlsl-only")==0) {
      HMODULE compiler=LoadLibraryW(L"d3dcompiler_47.dll");
      require(compiler!=nullptr,"C59 x86 D3DCompiler47 missing");
      auto fn=reinterpret_cast<CompileFn>(GetProcAddress(compiler,"D3DCompile"));
      require(fn!=nullptr,"C59 x86 D3DCompile unavailable");
      Com<ID3DBlob> vsCode,psCode;
      compile(fn,VsText,"vs_3_0",vsCode);
      compile(fn,PsText,"ps_3_0",psCode);
      vsCode.p->Release();vsCode.p=nullptr;
      psCode.p->Release();psCode.p=nullptr;
      FreeLibrary(compiler);
      std::puts("C59_X86_HLSL_VS3_PS3_REAL_COMPILER_PASS");
      return 0;
    }
    require(argc==2,"usage: c59 client.exe <real x86 Bridge dxvk_d3d9.dll>");
    HMODULE bridge=LoadLibraryExA(argv[1],nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(bridge!=nullptr,"C59 actual x86 Bridge DLL LoadLibrary failed");
    auto factory=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
      GetProcAddress(bridge,"Direct3DCreate9"));
    require(factory!=nullptr,"C59 Bridge factory export not found");
    HMODULE compiler=LoadLibraryW(L"d3dcompiler_47.dll");
    require(compiler!=nullptr,"C59 x86 Windows D3DCompiler47 unavailable");
    auto fn=reinterpret_cast<CompileFn>(GetProcAddress(compiler,"D3DCompile"));
    require(fn!=nullptr,"C59 D3DCompiler export missing");
    Com<ID3DBlob> vsCode,psCode;
    compile(fn,VsText,"vs_3_0",vsCode);
    compile(fn,PsText,"ps_3_0",psCode);
    HWND win=CreateWindowA("STATIC","C59 real Bridge shaders",
           WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,nullptr,
           GetModuleHandleA(nullptr),nullptr);
    require(win!=nullptr,"C59 HWND not created");
    ShowWindow(win,SW_SHOW);
    {
      Com<IDirect3D9> api;
      api.p=factory(D3D_SDK_VERSION);
      require(api.p!=nullptr,"C59 Bridge factory failed");
      D3DPRESENT_PARAMETERS pp{};
      pp.Windowed=TRUE;
      pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
      pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
      pp.BackBufferFormat=D3DFMT_A8R8G8B8;
      pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
      pp.hDeviceWindow=win;
      Com<IDirect3DDevice9> device;
      checked(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,
         win,D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,device.out()),
         "C59 actual paired Bridge CreateDevice");
      std::puts("C59_REAL_BRIDGE_CLIENT_AND_HOST_DEVICE_CREATED");
      Com<IDirect3DSurface9> rt,sys,backbuffer;
      checked(device->GetRenderTarget(0,backbuffer.out()),"C59 original backbuffer");
      auto makeSurfaces=[&] {
        checked(device->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
            D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"C59 Create RT");
        checked(device->SetRenderTarget(0,rt.p),"C59 Bind RT");
        checked(device->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
            D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"C59 sysmem surface");
      };
      makeSurfaces();
      for(unsigned i=0;i<4;++i)
        runFrame(device.p,rt.p,sys.p,
          reinterpret_cast<const DWORD*>(vsCode->GetBufferPointer()),
          reinterpret_cast<const DWORD*>(psCode->GetBufferPointer()),i);
      checked(device->SetRenderTarget(0,backbuffer.p),"C59 restore backbuffer");
      rt.p->Release();rt.p=nullptr;
      sys.p->Release();sys.p=nullptr;
      backbuffer.p->Release();backbuffer.p=nullptr;
      checked(device->Reset(&pp),"C59 real Host D3D9 Reset");
      std::puts("C59_REAL_BRIDGE_SHADER_RESET_BARRIER_PASS");
      makeSurfaces();
      for(unsigned i=4;i<8;++i)
        runFrame(device.p,rt.p,sys.p,
          reinterpret_cast<const DWORD*>(vsCode->GetBufferPointer()),
          reinterpret_cast<const DWORD*>(psCode->GetBufferPointer()),i);
      checked(device->Present(nullptr,nullptr,nullptr,nullptr),"C59 Present");
    }
    DestroyWindow(win);
    // Both compiled bytecode Blobs use the compiler DLL's COM vtables.
    // Never FreeLibrary until the last Blob has been Released.
    vsCode.p->Release();vsCode.p=nullptr;
    psCode.p->Release();psCode.p=nullptr;
    FreeLibrary(compiler);
    std::puts("C59_REAL_BRIDGE_NON_NULL_VS_PS_RESET_REBIND_LIFECYCLE_PASS");
    FreeLibrary(bridge);
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"C59_REAL_BRIDGE_SHADER_LIFECYCLE_FAIL %s win32=%lu\n",
                 e.what(),GetLastError());
    return 1;
  }
}

// SPDX-License-Identifier: MIT
// C64: synthetic D3D9 workload against the ACTUAL x86 Bridge Client DLL.
// The real Client must launch the real Bridge x64 Host; the Host must load
// the customized x64 DXVK. No simulated Host maps or PSCS packet publisher.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <d3dcompiler.h>
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>
#include <inttypes.h>

namespace {
void require(bool good,const char* reason) {
  if (!good)throw std::runtime_error(reason);
}
void checked(HRESULT h,const char* reason) {
  if (FAILED(h)) {
    std::fprintf(stderr,"C64_HRESULT %s 0x%08lx\n",
                 reason,static_cast<unsigned long>(h));
    throw std::runtime_error(reason);
  }
}
template<class T> struct Com {
  T* p=nullptr;
  ~Com() { if(p)p->Release(); }
  T** out() { return &p; }
  T* operator->()const { return p; }
  operator T*()const { return p; }
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
};
constexpr unsigned Side=128;
constexpr D3DCOLOR Background=D3DCOLOR_ARGB(255,2,4,6);
struct Vertex {float x,y,z,rhw;DWORD color;};
constexpr DWORD Fvf=D3DFVF_XYZRHW|D3DFVF_DIFFUSE;
const Vertex Triangle[3]={
  {14.5f,14.5f,0.5f,1.f,D3DCOLOR_ARGB(255,40,180,70)},
  {112.5f,14.5f,0.5f,1.f,D3DCOLOR_ARGB(255,40,180,70)},
  {64.5f,111.5f,0.5f,1.f,D3DCOLOR_ARGB(255,40,180,70)}
};
const uint16_t TriangleIndices[3]={0,1,2};
void fill(IDirect3DVertexBuffer9* vb,const Vertex (&initial)[3]){
  void* dst=nullptr;
  checked(vb->Lock(0,sizeof(initial),&dst,D3DLOCK_DISCARD),"VB Lock");
  std::memcpy(dst,initial,sizeof(initial));
  checked(vb->Unlock(),"VB Unlock");
}
void fill(IDirect3DIndexBuffer9* ib,const uint16_t (&initial)[3]){
  void* dst=nullptr;
  checked(ib->Lock(0,sizeof(initial),&dst,D3DLOCK_DISCARD),"IB Lock");
  std::memcpy(dst,initial,sizeof(initial));
  checked(ib->Unlock(),"IB Unlock");
}
// Actual programmable PixelShader samples the live bound D3D9 texture and
// consumes c2 float4. This is deliberately DIFFERENT from fixed-function
// M74 output and MUST match the scalar reference under the full Bridge path.
void m80CompilePixelShader(IDirect3DDevice9* device,
                           Com<IDirect3DPixelShader9>& output) {
  auto module=LoadLibraryW(L"d3dcompiler_47.dll");
  require(module!=nullptr,"M80 real Windows HLSL compiler missing");
  auto compile=reinterpret_cast<decltype(&D3DCompile)>(
    GetProcAddress(module,"D3DCompile"));
  require(compile!=nullptr,"M80 real D3DCompile export missing");
  static const char source[]=R"(
    sampler2D texSampler : register(s0);
    float4 tint : register(c2);
    float4 main(float4 diffuse : COLOR0) : COLOR0 {
      return tex2D(texSampler,float2(0.25,0.25)) * diffuse * tint;
    }
  )";
  {
    // The returned D3DBlob has a COM Release vtable in d3dcompiler_47.dll.
    // Release all Blob objects BEFORE allowing FreeLibrary to unload it.
    Com<ID3DBlob> code,errors;
    HRESULT hr=compile(source,sizeof(source)-1,"m80-real-paired-shader",
       nullptr,nullptr,"main","ps_3_0",
       D3DCOMPILE_OPTIMIZATION_LEVEL3,0,code.out(),errors.out());
    if(FAILED(hr) && errors.p)
      std::fprintf(stderr,"M80_HLSL_ERROR %.*s\n",
          static_cast<int>(errors->GetBufferSize()),
          static_cast<const char*>(errors->GetBufferPointer()));
    checked(hr,"M80 real PixelShader HLSL compilation");
    checked(device->CreatePixelShader(
        static_cast<const DWORD*>(code.p->GetBufferPointer()),
        output.out()),"M80 actual D3D9 PixelShader creation");
  }
  FreeLibrary(module);
}
struct PixelResult {unsigned colored=0;std::uint64_t hash=14695981039346656037ull;};
PixelResult countPixels(IDirect3DDevice9* d,IDirect3DSurface9* rt,
                     IDirect3DSurface9* sys) {
  checked(d->GetRenderTargetData(rt,sys),"GetRenderTargetData");
  D3DLOCKED_RECT lr{};
  checked(sys->LockRect(&lr,nullptr,D3DLOCK_READONLY),"RT LockRect");
  PixelResult result{};
  for(unsigned y=0;y<Side;++y) {
    const auto* row=reinterpret_cast<const uint8_t*>(lr.pBits)+lr.Pitch*y;
    for(unsigned x=0;x<Side;++x) {
      uint32_t px=0;
      std::memcpy(&px,row+4*x,4);
      if(px!=Background)++result.colored;
      result.hash=(result.hash^std::uint64_t(px))*1099511628211ull;
    }
  }
  checked(sys->UnlockRect(),"RT UnlockRect");
  return result;
}
void cycle(IDirect3DDevice9* d,IDirect3DSurface9* rt,
           IDirect3DSurface9* sys,bool indexed,unsigned iteration,
           bool m74Texture,bool m80Shader) {
  Com<IDirect3DVertexBuffer9> vb;
  Com<IDirect3DIndexBuffer9> ib;
  Com<IDirect3DTexture9> texture;
  Com<IDirect3DPixelShader9> m80PixelShader;
  if(m74Texture) {
    // M74: default-pool texture exercises the actual Host resource map.
    checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
                            D3DPOOL_DEFAULT,texture.out(),nullptr),
            "M74 CreateTexture");
    D3DLOCKED_RECT lr{};
    checked(texture->LockRect(0,&lr,nullptr,D3DLOCK_DISCARD),"M74 Texture Lock");
    for(unsigned y=0;y<2;++y) {
      uint32_t* px=reinterpret_cast<uint32_t*>(
          reinterpret_cast<uint8_t*>(lr.pBits)+y*lr.Pitch);
      for(unsigned x=0;x<2;++x)px[x]=D3DCOLOR_ARGB(255,176,216,244);
    }
    checked(texture->UnlockRect(0),"M74 Texture Unlock");
  }
  checked(d->CreateVertexBuffer(sizeof(Triangle),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_DEFAULT,
                                vb.out(),nullptr),"CreateVertexBuffer");
  checked(d->CreateIndexBuffer(sizeof(TriangleIndices),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,
                               D3DPOOL_DEFAULT,ib.out(),nullptr),"CreateIndexBuffer");
  // M72: Make the DISCARD contents intentionally WRONG and cycle-dependent
  // final colors intentionally DIFFERENT. A Draw that sees stale staging,
  // misses the post-DISCARD patches, or reuses pre-Reset data must not match
  // the ordinary Host's correct per-cycle rendered hash.
  Vertex finalVertices[3]{};
  Vertex initialVertices[3]{};
  std::memcpy(finalVertices,Triangle,sizeof(finalVertices));
  std::memcpy(initialVertices,Triangle,sizeof(initialVertices));
  const DWORD currentColor=D3DCOLOR_ARGB(255,
      30u+iteration*19u,170u-iteration*13u,50u+iteration*21u);
  for(unsigned i=0;i<3;++i) {
    finalVertices[i].color=currentColor;
    initialVertices[i].color=D3DCOLOR_ARGB(255,214,17,197);
  }
  // A zeroed index list is degenerate until the three IB patches arrive.
  const uint16_t invalidIndices[3]={0,0,0};
  fill(vb.p,initialVertices);fill(ib.p,invalidIndices);
  // 17 additional tiny updates, interleaved Lock/Unlock messages.
  // D3DLOCK_NOOVERWRITE is valid because these are fresh unused dynamic
  // buffers and no Draw has yet consumed the current allocation.
  for(unsigned i=0;i<3;++i) {
    for(unsigned half=0;half<2;++half) {
      const uint32_t offset=static_cast<uint32_t>(
          i*sizeof(Vertex)+offsetof(Vertex,color)+2*half);
      const auto* bytes=reinterpret_cast<const uint8_t*>(&finalVertices[i].color);
      void* dst=nullptr;
      checked(vb->Lock(offset,2,&dst,D3DLOCK_NOOVERWRITE),"tiny VB Lock");
      std::memcpy(dst,bytes+2*half,2);
      checked(vb->Unlock(),"tiny VB Unlock");
    }
    void* dst=nullptr;
    checked(ib->Lock(i*sizeof(uint16_t),2,&dst,D3DLOCK_NOOVERWRITE),"tiny IB Lock");
    std::memcpy(dst,TriangleIndices+i,2);
    checked(ib->Unlock(),"tiny IB Unlock");
  }
  for(unsigned i=0;i<8;++i) {
    const unsigned vertex=(i+iteration)%3;
    const unsigned byteIndex=i%4;
    const uint32_t offset=static_cast<uint32_t>(
       vertex*sizeof(Vertex)+offsetof(Vertex,color)+byteIndex);
    void* dst=nullptr;
    checked(vb->Lock(offset,1,&dst,D3DLOCK_NOOVERWRITE),"single-byte VB Lock");
    const auto* src=reinterpret_cast<const uint8_t*>(&finalVertices[vertex].color);
    std::memcpy(dst,src+byteIndex,1);
    checked(vb->Unlock(),"single-byte VB Unlock");
  }
  if(m80Shader)m80CompilePixelShader(d,m80PixelShader);
  checked(d->SetFVF(Fvf),"SetFVF");
  checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"Clear");
  checked(d->BeginScene(),"BeginScene");
  // 9 contiguous original Bridge Native commands ending in one Draw.
  checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"ZEnable");
  checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"CullMode");
  checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"Lighting");
  checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"Sampler");
  if(m74Texture) {
    checked(d->SetTexture(0,nullptr),"M74 native null texture rebind");
    checked(d->SetTexture(0,texture.p),"M74 native nonnull texture rebind");
  }
  checked(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"SetStreamSource");
  checked(d->SetIndices(ib.p),"SetIndices");
  checked(d->SetVertexShader(nullptr),"SetVertexShader");
  checked(d->SetPixelShader(nullptr),"SetPixelShader");
  if(m80Shader) {
    checked(d->SetPixelShader(m80PixelShader.p),"M80 bind nonnull PixelShader");
    float vs[14*4]{};
    float ps[4]{.5f,.75f,.9f,1.f};
    for(unsigned j=0;j<14*4;++j)
      vs[j]=float((iteration+1u)*(j+1u))/256.f;
    ps[0]=float(iteration+1u)/8.f;
    const UINT vectors=iteration&1u?14u:1u;
    checked(d->SetVertexShaderConstantF(5,vs,vectors),"M80 real x86 VS float4");
    checked(d->SetPixelShaderConstantF(2,ps,1),"M80 real x86 PS float4");
  }
  if(indexed)
    checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "DrawIndexedPrimitive");
  else
    checked(d->DrawPrimitive(D3DPT_TRIANGLELIST,0,1),"DrawPrimitive");
  checked(d->EndScene(),"EndScene");
  if(m80Shader)
    checked(d->SetPixelShader(nullptr),"M80 unbind PixelShader before release");
  const auto pix=countPixels(d,rt,sys);
  require(pix.colored>500 && pix.colored<Side*Side/2,
          "Bridge/DXVK raster output missing or full-screen corruption");
  std::printf("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=%u indexed=%u uploads=19 colored=%u hash=%016" PRIx64 "\n",
              iteration,indexed?1u:0u,pix.colored,pix.hash);
  // Explicitly break buffer bindings before the COM objects are released.
  if(m74Texture)
    checked(d->SetTexture(0,nullptr),"M74 unbind texture before Release");
  checked(d->SetStreamSource(0,nullptr,0,0),"unbind VB");
  checked(d->SetIndices(nullptr),"unbind IB");
}
}

int main(int argc,char** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try {
    require(argc==2,"usage: C64 client.exe <actual Bridge x86 DLL>");
    HMODULE dll=LoadLibraryExA(argv[1],nullptr,
               LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!dll) {
      std::fprintf(stderr,"C64_CLIENT_LOAD_ERROR win32=%lu\n",GetLastError());
      throw std::runtime_error("actual x86 Bridge DLL failed LoadLibrary");
    }
    using Factory=IDirect3D9* (WINAPI*)(UINT);
    auto factory=reinterpret_cast<Factory>(GetProcAddress(dll,"Direct3DCreate9"));
    require(factory!=nullptr,"real Bridge Client lacks Direct3DCreate9");
    HWND win=CreateWindowA("STATIC","C64 Bridge-DXVK",WS_OVERLAPPEDWINDOW,
                           0,0,Side,Side,nullptr,nullptr,
                           GetModuleHandleA(nullptr),nullptr);
    require(win!=nullptr,"CreateWindow failed");
    ShowWindow(win,SW_SHOW);
    {
      Com<IDirect3D9> d3d;
      d3d.p=factory(D3D_SDK_VERSION);
      require(d3d.p!=nullptr,"real x86 Client D3D9 factory failed");
      D3DPRESENT_PARAMETERS pp{};
      pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
      pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
      pp.BackBufferFormat=D3DFMT_A8R8G8B8;
      pp.hDeviceWindow=win;pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
      Com<IDirect3DDevice9> d;
      checked(d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
                                D3DCREATE_SOFTWARE_VERTEXPROCESSING,
                                &pp,d.out()),"real Bridge Client CreateDevice");
      std::puts("C64_REAL_BRIDGE_CLIENT_AND_HOST_DEVICE_CREATED");
      Com<IDirect3DSurface9> rt,sys,backbuffer;
      checked(d->GetRenderTarget(0,backbuffer.out()),"original backbuffer");
      auto createTargets=[&]() {
        checked(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
                   D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),
                "CreateRenderTarget");
        checked(d->SetRenderTarget(0,rt.p),"SetRenderTarget");
        checked(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
                   D3DPOOL_SYSTEMMEM,sys.out(),nullptr),
                "SystemMemSurface");
      };
      createTargets();
      const bool m80Shader=[] {
        char flag[4]{};
        return GetEnvironmentVariableA("LDB_M80_SHADER_TEST",flag,sizeof(flag))==1
          && flag[0]=='1';
      }();
      const bool m74Texture=[]{
        char flag[4]{};
        return GetEnvironmentVariableA("LDB_M74_TEXTURE_TEST",flag,sizeof(flag))==1
          && flag[0]=='1';
      }();
      if(m74Texture) {
        // Keep diffuse vertex colors cycle-dependent while actual texture
        // contents tint every rendered pixel (modulate, not opaque white).
        checked(d->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_MODULATE),
                "M74 Texture ColorOp");
        checked(d->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_TEXTURE),
                "M74 Texture ColorArg1");
        checked(d->SetTextureStageState(0,D3DTSS_COLORARG2,D3DTA_DIFFUSE),
                "M74 Texture ColorArg2");
        checked(d->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1),
                "M74 Texture AlphaOp");
        checked(d->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_DIFFUSE),
                "M74 Texture AlphaArg1");
      }
      // Each cycle creates, sends, binds, draws, unbinds, and RELEASES
      // both D3DPOOL_DEFAULT resources through the real Bridge Host maps.
      for(unsigned i=0;i<4;++i)
        cycle(d.p,rt.p,sys.p,bool(i&1),i,m74Texture,m80Shader);
      checked(d->SetRenderTarget(0,backbuffer.p),"restore backbuffer before Reset");
      // Reset must not see default-pool user resources (nor held backbuffer
      // references). Recreate all raster targets after the synchronous barrier.
      rt.p->Release();rt.p=nullptr;
      sys.p->Release();sys.p=nullptr;
      backbuffer.p->Release();backbuffer.p=nullptr;
      checked(d->Reset(&pp),"real Client/Host D3D9 Reset barrier");
      std::puts("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS");
      createTargets();
      for(unsigned i=4;i<8;++i)
        cycle(d.p,rt.p,sys.p,bool(i&1),i,m74Texture,m80Shader);
      // RenderTarget release happens after the device exits this scope;
      // no further Reset follows, so D3D9 default-pool lifetime is valid.
      checked(d->Present(nullptr,nullptr,nullptr,nullptr),"Present");
    }
    DestroyWindow(win);
    std::puts("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS");
    FreeLibrary(dll);
    return 0;
  } catch(const std::exception& err) {
    std::fprintf(stderr,"C64_REAL_BRIDGE_FAIL reason=%s win32=%lu\n",
                 err.what(),GetLastError());
    return 1;
  }
}

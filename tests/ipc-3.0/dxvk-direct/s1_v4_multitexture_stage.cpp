// SPDX-License-Identifier: MIT
// S1 2.0: actual custom DXVK v4 TWO texture stages (0 and 1) with
// StateBlock barriers, distinct typed COM lifetimes, negative Stage1 pixels,
// and exact equality with genuine per-command D3D9 full raster pixels.
// Does not load or change any production Bridge Client or Host.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <stdexcept>
#include <vector>
#include <initializer_list>
#include "c61_bridge_receiver_contract.h"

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
void require(bool good,const char* reason){
  if(!good)throw std::runtime_error(reason);
}
void checked(HRESULT hr,const char* reason){
  if(FAILED(hr)){
    std::fprintf(stderr,"C61_DXVK_COM_ERROR %s hr=0x%08lx\n",
          reason,static_cast<unsigned long>(hr));
    throw std::runtime_error(reason);
  }
}
constexpr unsigned Side=128;
constexpr uint32_t DeviceId=77;
constexpr uint32_t Background=0xff020406u;
struct Vertex {float x,y,z,rhw;DWORD diffuse;float u,v;};
constexpr DWORD Fvf=D3DFVF_XYZRHW|D3DFVF_DIFFUSE|D3DFVF_TEX1;
const Vertex Triangle[3]={
  {14.5f,14.5f,.5f,1.f,0xffffffffu,0.f,0.f},
  {112.5f,14.5f,.5f,1.f,0xffffffffu,1.f,0.f},
  {64.5f,111.5f,.5f,1.f,0xffffffffu,.5f,1.f}
};
const uint16_t Indices[3]={0,1,2};
void upload(IDirect3DVertexBuffer9* vb){
  void* p=nullptr;checked(vb->Lock(0,0,&p,0),"VB Lock");
  std::memcpy(p,Triangle,sizeof(Triangle));
  checked(vb->Unlock(),"VB Unlock");
}
void upload(IDirect3DIndexBuffer9* ib){
  void* p=nullptr;checked(ib->Lock(0,0,&p,0),"IB Lock");
  std::memcpy(p,Indices,sizeof(Indices));
  checked(ib->Unlock(),"IB Unlock");
}
void upload(IDirect3DTexture9* tex) {
  D3DLOCKED_RECT lock{};
  checked(tex->LockRect(0,&lock,nullptr,D3DLOCK_DISCARD),"texture LockRect");
  for(unsigned y=0;y<2;++y){
    auto* p=reinterpret_cast<uint32_t*>(
      static_cast<uint8_t*>(lock.pBits)+lock.Pitch*y);
    for(unsigned x=0;x<2;++x)
      p[x]=((x+y)&1)?0xff2250e8u:0xffe02828u;
  }
  checked(tex->UnlockRect(0),"texture UnlockRect");
}
void uploadSecond(IDirect3DTexture9* tex) {
  D3DLOCKED_RECT lock{};
  checked(tex->LockRect(0,&lock,nullptr,D3DLOCK_DISCARD),
          "Stage1 texture LockRect");
  for(unsigned y=0;y<2;++y) {
    auto* pixel=reinterpret_cast<uint32_t*>(
       static_cast<uint8_t*>(lock.pBits)+lock.Pitch*y);
    for(unsigned x=0;x<2;++x)
      pixel[x]=((x+y)&1)?0xffa0e0a0u:0xffe0b8f0u;
  }
  checked(tex->UnlockRect(0),"Stage1 texture UnlockRect");
}
std::vector<uint32_t> pixels(IDirect3DDevice9* d,
   IDirect3DSurface9* rt,IDirect3DSurface9* sys){
  checked(d->GetRenderTargetData(rt,sys),"readback");
  D3DLOCKED_RECT lock{};
  checked(sys->LockRect(&lock,nullptr,D3DLOCK_READONLY),"sysmem lock");
  std::vector<uint32_t> out(Side*Side);
  for(unsigned y=0;y<Side;++y)
    std::memcpy(out.data()+y*Side,
      static_cast<const uint8_t*>(lock.pBits)+lock.Pitch*y,Side*4);
  checked(sys->UnlockRect(),"sysmem unlock");
  return out;
}
unsigned checkColors(const std::vector<uint32_t>& data) {
  unsigned colored=0,red=0,blue=0;
  for(uint32_t p:data){
    if(p!=Background){
      ++colored;
      const unsigned r=(p>>16)&255,b=p&255;
      if(r>b*2)++red;
      if(b>r*2)++blue;
    }
  }
  require(colored>500 && colored<Side*Side/2 && red>150 && blue>150,
          "C61 no real red-blue textured triangle");
  return colored;
}
void add(std::vector<uint8_t>& out,uint16_t op,uint32_t uid,
         std::initializer_list<uint32_t> values){
  require(values.size()==ldb_c61::words(op),"Native v4 record word width");
  ldb_c61::Record h{op,ldb_c45::NativeLane,uid,DeviceId,
                    static_cast<uint32_t>(4*values.size())};
  const size_t offset=out.size();
  out.resize(offset+sizeof(h)+4*values.size());
  std::memcpy(out.data()+offset,&h,sizeof(h));
  std::memcpy(out.data()+offset+sizeof(h),values.begin(),4*values.size());
}
void render(HMODULE module){
  auto query4=reinterpret_cast<ldb_c61::QueryV4>(
      GetProcAddress(module,"LdbDxvkQueryTextureDrawBatchV4"));
  require(query4!=nullptr,"missing real native DXVK v4 export");
  auto receiver=query4(ldb_c61::Abi,ldb_c61::Fingerprint);
  require(ldb_c61::compatible(receiver),"real DXVK v4 ABI incompatible");
  auto factory=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
      GetProcAddress(module,"Direct3DCreate9"));
  require(factory!=nullptr,"DXVK Direct3DCreate9 missing");
  HWND win=CreateWindowA("STATIC","C61 texture-v4",
           WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,nullptr,
           GetModuleHandleA(nullptr),nullptr);
  require(win!=nullptr,"CreateWindow");
  ShowWindow(win,SW_SHOW);
  {
    Com<IDirect3D9> api;
    api.p=factory(D3D_SDK_VERSION);
    require(api.p!=nullptr,"DXVK factory failed");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;
    pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.hDeviceWindow=win;
    pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> d;
    checked(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
      D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,d.out()),"DXVK CreateDevice");
    Com<IDirect3DSurface9> rt,sys;
    checked(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
      D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"Create RT");
    checked(d->SetRenderTarget(0,rt.p),"bind RT");
    checked(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
      D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"create system memory RT");
    checked(d->SetFVF(Fvf),"FVF");
    checked(d->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1),
            "fixed color op");
    checked(d->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_TEXTURE),
            "fixed color arg");
    checked(d->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1),
            "fixed alpha op");
    checked(d->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_TEXTURE),
            "fixed alpha arg");
    checked(d->SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP),"clamp U");
    checked(d->SetSamplerState(0,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP),"clamp V");
    checked(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),"mag point");
    // Stage1 explicitly samples the same UVs and modulates Stage0's current
    // color. With a non-white second texture, removing this binding MUST
    // change actual pixels. No synthetic texture stage assumption.
    checked(d->SetTextureStageState(1,D3DTSS_TEXCOORDINDEX,0),
            "S1 stage1 UV channel 0");
    checked(d->SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_MODULATE),
            "S1 stage1 fixed-function modulate");
    checked(d->SetTextureStageState(1,D3DTSS_COLORARG1,D3DTA_TEXTURE),
            "S1 stage1 texture source");
    checked(d->SetTextureStageState(1,D3DTSS_COLORARG2,D3DTA_CURRENT),
            "S1 stage1 stage0 color source");
    checked(d->SetTextureStageState(1,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1),
            "S1 stage1 alpha op");
    checked(d->SetTextureStageState(1,D3DTSS_ALPHAARG1,D3DTA_CURRENT),
            "S1 stage1 alpha source");
    checked(d->SetSamplerState(1,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP),
            "S1 stage1 clamp U");
    checked(d->SetSamplerState(1,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP),
            "S1 stage1 clamp V");
    checked(d->SetSamplerState(1,D3DSAMP_MAGFILTER,D3DTEXF_POINT),
            "S1 stage1 mag point");
    checked(d->SetSamplerState(1,D3DSAMP_MINFILTER,D3DTEXF_POINT),
            "S1 stage1 min point");
    for(unsigned cycle=0;cycle<4;++cycle){
      Com<IDirect3DVertexBuffer9> vb;
      Com<IDirect3DIndexBuffer9> ib;
      Com<IDirect3DTexture9> texture,secondTexture;
      checked(d->CreateVertexBuffer(sizeof(Triangle),0,Fvf,
        D3DPOOL_DEFAULT,vb.out(),nullptr),"create VB");
      checked(d->CreateIndexBuffer(sizeof(Indices),0,D3DFMT_INDEX16,
        D3DPOOL_DEFAULT,ib.out(),nullptr),"create IB");
      checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
        D3DPOOL_DEFAULT,texture.out(),nullptr),"create texture");
      checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
        D3DPOOL_DEFAULT,secondTexture.out(),nullptr),
        "S1 create independent Stage1 texture");
      upload(vb.p);upload(ib.p);upload(texture.p);uploadSecond(secondTexture.p);
      const ldb_c61::ResourceRef refs[]{
        {21,ldb_c51::VertexBuffer,static_cast<IUnknown*>(vb.p)},
        {22,ldb_c51::IndexBuffer,static_cast<IUnknown*>(ib.p)},
        {41,ldb_c61::TextureKind,static_cast<IUnknown*>(texture.p)},
        {42,ldb_c61::TextureKind,static_cast<IUnknown*>(secondTexture.p)}
      };
      uint32_t uid=600+cycle*20;
      std::vector<uint8_t> native;
      add(native,ldb_c50::RenderState,uid++,{D3DRS_ZENABLE,FALSE});
      add(native,ldb_c50::RenderState,uid++,{D3DRS_CULLMODE,D3DCULL_NONE});
      add(native,ldb_c50::RenderState,uid++,{D3DRS_LIGHTING,FALSE});
      add(native,ldb_c50::SamplerState,uid++,{0,D3DSAMP_MINFILTER,D3DTEXF_POINT});
      add(native,ldb_c61::Texture,uid++,{0,0}); // Legal null texture, no sidecar.
      add(native,ldb_c61::Texture,uid++,{0,41}); // Same-batch rebind.
      add(native,ldb_c61::Texture,uid++,{1,0}); // Stage1 null fence.
      add(native,ldb_c61::Texture,uid++,{1,42}); // Same-batch Stage1 rebind.
      add(native,ldb_c51::StreamSource,uid++,{0,21,0,sizeof(Vertex)});
      add(native,ldb_c51::Indices,uid++,{22});
      add(native,ldb_c51::VertexShader,uid++,{0});
      add(native,ldb_c51::PixelShader,uid++,{0});
      add(native,ldb_c50::DrawIndexedPrimitive,uid++,{D3DPT_TRIANGLELIST,0,0,3,0,1});
      require(uid==613+cycle*20,"S1 v4 two-stage command count drift");
      checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"clear normal");
      checked(d->BeginScene(),"BeginScene normal");
      checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"Z state normal");
      checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"cull normal");
      checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"lighting normal");
      checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"min normal");
      checked(d->SetTexture(0,texture.p),"normal SetTexture");
      checked(d->SetTexture(1,secondTexture.p),"normal Stage1 SetTexture");
      checked(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"normal stream");
      checked(d->SetIndices(ib.p),"normal indices");
      checked(d->SetVertexShader(nullptr),"normal VS");
      checked(d->SetPixelShader(nullptr),"normal PS");
      checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),"normal Draw");
      checked(d->EndScene(),"EndScene normal");
      const auto baseline=pixels(d.p,rt.p,sys.p);
      const unsigned colored=checkColors(baseline);
      checked(d->SetTexture(1,nullptr),"S1 Stage1 negative unbind");
      checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
              "S1 Stage1 negative clear");
      checked(d->BeginScene(),"S1 Stage1 negative begin");
      checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
              "S1 Stage1 negative Draw");
      checked(d->EndScene(),"S1 Stage1 negative end");
      require(pixels(d.p,rt.p,sys.p)!=baseline,
              "S1 Stage1 missing texture did not change actual pixels");
      // StateBlock is a flush/barrier, NOT an opcode added to native v4.
      // Capture a NULL texture and enabled color writes, then deliberately
      // disable writes; Apply restores them before the direct v4 batch.
      Com<IDirect3DStateBlock9> block;
      checked(d->SetTexture(0,nullptr),"S1 clear texture before capture");
      checked(d->SetTexture(1,nullptr),"S1 clear Stage1 before capture");
      checked(d->SetRenderState(D3DRS_COLORWRITEENABLE,0xf),"S1 capture color write");
      checked(d->CreateStateBlock(D3DSBT_ALL,block.out()),"S1 CreateStateBlock");
      checked(d->SetRenderState(D3DRS_COLORWRITEENABLE,0),"S1 disable color write");
      checked(block->Apply(),"S1 StateBlock Apply barrier");
      DWORD restored=0;
      checked(d->GetRenderState(D3DRS_COLORWRITEENABLE,&restored),
              "S1 GetRenderState after StateBlock");
      require(restored==0xf,"S1 StateBlock did not restore color writes");
      Com<IDirect3DBaseTexture9> restoredTexture;
      checked(d->GetTexture(0,restoredTexture.out()),"S1 GetTexture after StateBlock");
      require(restoredTexture.p==nullptr,"S1 StateBlock did not restore null texture");
      Com<IDirect3DBaseTexture9> restoredSecond;
      checked(d->GetTexture(1,restoredSecond.out()),
              "S1 GetTexture Stage1 after StateBlock");
      require(restoredSecond.p==nullptr,
              "S1 StateBlock did not restore null Stage1 texture");
      checked(d->SetStreamSource(0,nullptr,0,0),"unbind stream before v4");
      checked(d->SetIndices(nullptr),"unbind indices before v4");
      checked(d->SetTexture(0,nullptr),"unbind texture before v4");
      checked(d->SetTexture(1,nullptr),"unbind Stage1 before v4");
      checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"clear direct");
      checked(d->BeginScene(),"BeginScene direct");
      ldb_c61::PerRecordResult results[16]{};
      uint32_t executed=0;
      auto status=receiver->submit(d.p,DeviceId,native.data(),
           static_cast<uint32_t>(native.size()),13,
           refs,4,results,16,&executed);
      require(status==ldb_c61::Status::Ok && executed==13,
           "v4 texture+resources+Draw direct submission failed");
      for(unsigned i=0;i<13;++i)
        require(results[i].uid==600+cycle*20+i &&
           SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
           "v4 per record UID/HRESULT failure");
      checked(d->EndScene(),"EndScene direct");
      const auto direct=pixels(d.p,rt.p,sys.p);
      require(direct==baseline,"C61 v4 direct SetTexture full pixel mismatch");
      checkColors(direct);
      // Wrong typed texture kind must reject before any state change.
      ldb_c61::ResourceRef bad[]{refs[0],refs[1],refs[2],refs[3]};
      bad[3].kind=ldb_c51::VertexBuffer;
      executed=99;
      auto badState=receiver->submit(d.p,DeviceId,native.data(),
         static_cast<uint32_t>(native.size()),13,
         bad,4,results,16,&executed);
      require(badState==ldb_c61::Status::Unsupported && executed==0,
           "v4 wrong kind texture accepted");
      // Trailing garbage cannot be silently consumed as a valid prefix.
      auto malformed=native;
      malformed.push_back(0x5a);
      executed=99;
      auto malformedStatus=receiver->submit(d.p,DeviceId,malformed.data(),
        static_cast<uint32_t>(malformed.size()),13,
        refs,4,results,16,&executed);
      require(malformedStatus==ldb_c61::Status::Unsupported && executed==0,
              "S1 malformed suffix had partial execution");
      // Normal re-binding remains possible after every experimental batch.
      checked(d->SetStreamSource(0,nullptr,0,0),"release VB binding");
      checked(d->SetIndices(nullptr),"release IB binding");
      checked(d->SetTexture(0,nullptr),"release texture binding");
      checked(d->SetTexture(1,nullptr),"release Stage1 texture binding");
      uint64_t hash=14695981039346656037ull;
      for(uint32_t pixel:direct)hash=(hash^pixel)*1099511628211ull;
      std::printf("S1_REAL_DXVK_TEXTURE_V4_TWO_STAGE_PIXEL_PARITY_PASS "
                  "cycle=%u colored=%u hash=%016llx\n",
                  cycle,colored,static_cast<unsigned long long>(hash));
    }
    std::puts("S1_REAL_DXVK_V4_TWO_STAGE_STATEBLOCK_AND_MALFORMED_PASS");
  }
  DestroyWindow(win);
}
}
int wmain(int argc,wchar_t** argv){
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try{
    require(argc==2,"C61 probe expects exact patched DXVK DLL");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
       LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(dll!=nullptr,"load actual C61 x64 DXVK DLL");
    render(dll);
    FreeLibrary(dll);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"C61_REAL_DXVK_V4_TEXTURE_DRAW_FAIL %s win32=%lu\n",
                 e.what(),GetLastError());
    return 1;
  }
}

// SPDX-License-Identifier: MIT
// S1 M90 official DXVK261 v4 local cost: Native Texture+VB/IB+Draw v4
// versus genuine D3D9 per-command render pixels (full buffer equality).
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
#include <array>
#include "c61_bridge_receiver_contract.h"
#include "s1_v5_shader_receiver.h"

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
  const auto queryV5=reinterpret_cast<ldb_s1v5::QueryV5>(
      GetProcAddress(module,"LdbDxvkQueryShaderTextureDrawBatchV5"));
  require(queryV5!=nullptr,"M94 real DXVK v5 export missing");
  const auto v5=queryV5(ldb_s1v5::Abi,ldb_s1v5::Fingerprint);
  using M94Control=uint32_t(__cdecl*)(uint32_t,uint32_t);
  const auto control=reinterpret_cast<M94Control>(
      GetProcAddress(module,"LdbDxvkM94IdentityReuseControlV1"));
  require(control!=nullptr,"M94 isolated v5 default-off control export missing");
  require(control(0u,0u)==0u,"M94 v5 identity hoist must default OFF");
  require(control(1u,2u)==0xffffffffu && control(0u,0u)==0u,
          "M94 rejected invalid mode changed default");
  require(ldb_s1v5::compatible(v5),"M94 DXVK shader-v5 ABI mismatch");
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
    for(unsigned cycle=0;cycle<4;++cycle){
      Com<IDirect3DVertexBuffer9> vb;
      Com<IDirect3DIndexBuffer9> ib;
      Com<IDirect3DTexture9> texture;
      checked(d->CreateVertexBuffer(sizeof(Triangle),0,Fvf,
        D3DPOOL_DEFAULT,vb.out(),nullptr),"create VB");
      checked(d->CreateIndexBuffer(sizeof(Indices),0,D3DFMT_INDEX16,
        D3DPOOL_DEFAULT,ib.out(),nullptr),"create IB");
      checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
        D3DPOOL_DEFAULT,texture.out(),nullptr),"create texture");
      upload(vb.p);upload(ib.p);upload(texture.p);
      const ldb_c61::ResourceRef refs[]{
        {21,ldb_c51::VertexBuffer,static_cast<IUnknown*>(vb.p)},
        {22,ldb_c51::IndexBuffer,static_cast<IUnknown*>(ib.p)},
        {41,ldb_c61::TextureKind,static_cast<IUnknown*>(texture.p)}
      };
      uint32_t uid=600+cycle*20;
      std::vector<uint8_t> native;
      add(native,ldb_c50::RenderState,uid++,{D3DRS_ZENABLE,FALSE});
      add(native,ldb_c50::RenderState,uid++,{D3DRS_CULLMODE,D3DCULL_NONE});
      add(native,ldb_c50::RenderState,uid++,{D3DRS_LIGHTING,FALSE});
      add(native,ldb_c50::SamplerState,uid++,{0,D3DSAMP_MINFILTER,D3DTEXF_POINT});
      add(native,ldb_c61::Texture,uid++,{0,41});
      add(native,ldb_c51::StreamSource,uid++,{0,21,0,sizeof(Vertex)});
      add(native,ldb_c51::Indices,uid++,{22});
      add(native,ldb_c51::VertexShader,uid++,{0});
      add(native,ldb_c51::PixelShader,uid++,{0});
      add(native,ldb_c50::DrawIndexedPrimitive,uid++,{D3DPT_TRIANGLELIST,0,0,3,0,1});
      require(uid==610+cycle*20,"v4 command count drift");
      checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"clear normal");
      checked(d->BeginScene(),"BeginScene normal");
      checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"Z state normal");
      checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"cull normal");
      checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"lighting normal");
      checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"min normal");
      checked(d->SetTexture(0,texture.p),"normal SetTexture");
      checked(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"normal stream");
      checked(d->SetIndices(ib.p),"normal indices");
      checked(d->SetVertexShader(nullptr),"normal VS");
      checked(d->SetPixelShader(nullptr),"normal PS");
      checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),"normal Draw");
      checked(d->EndScene(),"EndScene normal");
      const auto baseline=pixels(d.p,rt.p,sys.p);
      const unsigned colored=checkColors(baseline);
      checked(d->SetStreamSource(0,nullptr,0,0),"unbind stream before v4");
      checked(d->SetIndices(nullptr),"unbind indices before v4");
      checked(d->SetTexture(0,nullptr),"unbind texture before v4");
      checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"clear direct");
      checked(d->BeginScene(),"BeginScene direct");
      ldb_c61::PerRecordResult results[16]{};
      uint32_t executed=0;
      auto status=receiver->submit(d.p,DeviceId,native.data(),
           static_cast<uint32_t>(native.size()),10,
           refs,3,results,16,&executed);
      require(status==ldb_c61::Status::Ok && executed==10,
           "v4 texture+resources+Draw direct submission failed");
      for(unsigned i=0;i<10;++i)
        require(results[i].uid==600+cycle*20+i &&
           SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
           "v4 per record UID/HRESULT failure");
      checked(d->EndScene(),"EndScene direct");
      const auto direct=pixels(d.p,rt.p,sys.p);
      require(direct==baseline,"C61 v4 direct SetTexture full pixel mismatch");
      checkColors(direct);

      if (cycle == 0) {
        // Same DXVK DLL, SWVP flag, same 10 API-equivalent commands per Draw.
        // This is strictly DXVK-local CPU submit and readback wall time.
        // No Host lookup, IPC transport, or physical presentation is measured.
        constexpr uint32_t Draws=128, Commands=10, GroupDraws=8;
        constexpr uint32_t Groups=Draws/GroupDraws;
        Com<IDirect3DTexture9> alt;
        checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
          D3DPOOL_DEFAULT,alt.out(),nullptr),"alternate texture create");
        upload(alt.p);
        // Different texture content makes the binding churn pixel-observable.
        D3DLOCKED_RECT changed{};
        checked(alt->LockRect(0,&changed,nullptr,D3DLOCK_DISCARD),
                "M94 alternate texture overwrite");
        for(unsigned row=0;row<2;++row) {
          auto* px=reinterpret_cast<uint32_t*>(
              static_cast<uint8_t*>(changed.pBits)+row*changed.Pitch);
          for(unsigned col=0;col<2;++col)
            px[col]=((row+col)&1)?0xff216de8u:0xffe85d22u;
        }
        checked(alt->UnlockRect(0),"M94 alternate texture unlock");
        ldb_c61::ResourceRef ref4[]{
          refs[0],refs[1],refs[2],
          {42,ldb_c61::TextureKind,static_cast<IUnknown*>(alt.p)}
        };
        std::vector<uint8_t> single[2];
        for(uint32_t variant=0;variant<2;++variant) {
          uint32_t id=2000+variant*Commands;
          add(single[variant],ldb_c50::RenderState,id++,{D3DRS_ZENABLE,FALSE});
          add(single[variant],ldb_c50::RenderState,id++,{D3DRS_CULLMODE,D3DCULL_NONE});
          add(single[variant],ldb_c50::RenderState,id++,{D3DRS_LIGHTING,FALSE});
          add(single[variant],ldb_c50::SamplerState,id++,{0,D3DSAMP_MINFILTER,D3DTEXF_POINT});
          add(single[variant],ldb_c61::Texture,id++,{0,variant?42u:41u});
          add(single[variant],ldb_c51::StreamSource,id++,{0,21,0,sizeof(Vertex)});
          add(single[variant],ldb_c51::Indices,id++,{22});
          add(single[variant],ldb_c51::VertexShader,id++,{0});
          add(single[variant],ldb_c51::PixelShader,id++,{0});
          add(single[variant],ldb_c50::DrawIndexedPrimitive,id++,{D3DPT_TRIANGLELIST,0,0,3,0,1});
        }
        LARGE_INTEGER fq{}; require(QueryPerformanceFrequency(&fq)!=0,
          "v4 cost QPC unavailable");
        auto ticks=[]() {LARGE_INTEGER t{};QueryPerformanceCounter(&t);return t.QuadPart;};
        auto micros=[&](LONGLONG a,LONGLONG b) {
          return double(b-a)*1.0e6/double(fq.QuadPart);
        };
        auto threadCpuTicks=[]() {
          FILETIME created{},exited{},kernel{},user{};
          require(GetThreadTimes(GetCurrentThread(),&created,&exited,&kernel,&user)!=0,
                  "v4 thread CPU time unavailable");
          ULARGE_INTEGER k{},u{};
          k.LowPart=kernel.dwLowDateTime;k.HighPart=kernel.dwHighDateTime;
          u.LowPart=user.dwLowDateTime;u.HighPart=user.dwHighDateTime;
          return k.QuadPart+u.QuadPart; // 100 ns units, not QPC wall time
        };
        const char* workloadName[2]={"static","churn"};
        const char* modeName[7]={"scalar10","v4direct10","v5direct10",
                                 "v4direct80","v5direct80",
                                 "v5reuse10","v5reuse80"};
        std::array<ldb_c61::PerRecordResult,128> batchResults{};
        std::vector<uint32_t> staticLastPixel;
        for(uint32_t workload=0;workload<2;++workload) {
          // Distinct original UIDs for all 128 Draw sequences. Precompute
          // outside the timed section, as for grouped v4 packets.
          std::array<std::vector<uint8_t>,Draws> individual{};
          for(uint32_t draw=0;draw<Draws;++draw) {
            individual[draw]=single[workload?(draw&1):0];
            size_t pos=0;
            for(uint32_t record=0;record<Commands;++record) {
              ldb_c61::Record h{};
              std::memcpy(&h,individual[draw].data()+pos,sizeof(h));
              h.uid=100000+draw*Commands+record;
              std::memcpy(individual[draw].data()+pos,&h,sizeof(h));
              pos+=sizeof(h)+h.bytes;
            }
            require(pos==individual[draw].size(),"v4 individual UID packet alignment");
          }
          std::vector<uint8_t> big[Groups];
          for(uint32_t group=0;group<Groups;++group) {
            for(uint32_t j=0;j<GroupDraws;++j) {
              const auto& packet=single[workload?((group*GroupDraws+j)&1):0];
              size_t pos=big[group].size();
              big[group].insert(big[group].end(),packet.begin(),packet.end());
              for(uint32_t k=0;k<Commands;++k) {
                ldb_c61::Record h{};
                std::memcpy(&h,big[group].data()+pos,sizeof(h));
                h.uid=100000+group*GroupDraws*Commands+j*Commands+k;
                std::memcpy(big[group].data()+pos,&h,sizeof(h));
                pos+=sizeof(h)+h.bytes;
              }
              require(pos==big[group].size(),"v4 group packet record alignment");
            }
          }
          std::vector<uint32_t> reference;
          for(int pair=-1;pair<6;++pair) {
            for(uint32_t ordinal=0;ordinal<7;++ordinal) {
              const uint32_t mode=(pair%2==0)?ordinal:6-ordinal;
              checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
                "v4 cost clear");
              auto totalStart=ticks();
              checked(d->BeginScene(),"v4 cost scene begin");
              auto submitStart=ticks();
              auto cpuStart=threadCpuTicks();
              require(control(1u,mode>=5u?1u:0u)==(mode>=5u?1u:0u),
                      "M94 could not set requested hoist mode");
              if(mode==0) {
                for(uint32_t k=0;k<Draws;++k) {
                  auto* chosen=workload&&(k&1)?alt.p:texture.p;
                  checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"scalar Z");
                  checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"scalar cull");
                  checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"scalar light");
                  checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),
                    "scalar sampler");
                  checked(d->SetTexture(0,chosen),"scalar texture");
                  checked(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"scalar VB");
                  checked(d->SetIndices(ib.p),"scalar IB");
                  checked(d->SetVertexShader(nullptr),"scalar VS");
                  checked(d->SetPixelShader(nullptr),"scalar PS");
                  checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
                    "scalar Draw");
                }
              } else if(mode==1 || mode==2 || mode==5) {
                for(uint32_t k=0;k<Draws;++k) {
                  const auto& packet=individual[k];
                  uint32_t executed=0;
                  const auto st=(mode==1?receiver->submit:v5->submit)(d.p,DeviceId,packet.data(),
                    static_cast<uint32_t>(packet.size()),Commands,
                    ref4,4,batchResults.data(),128,&executed);
                  require(st==ldb_c61::Status::Ok&&executed==Commands,
                    "v4 direct10 incomplete");
                  for(uint32_t record=0;record<executed;++record)
                    require(batchResults[record].uid==100000+k*Commands+record &&
                      SUCCEEDED(static_cast<HRESULT>(batchResults[record].hresult)),
                      "v4 direct10 result UID/HRESULT mismatch");
                }
              } else {
                for(uint32_t k=0;k<Groups;++k) {
                  uint32_t executed=0;
                  const auto st=(mode==3?receiver->submit:v5->submit)(d.p,DeviceId,big[k].data(),
                    static_cast<uint32_t>(big[k].size()),GroupDraws*Commands,
                    ref4,4,batchResults.data(),128,&executed);
                  require(st==ldb_c61::Status::Ok&&executed==GroupDraws*Commands,
                    "v4 direct80 incomplete");
                  for(uint32_t record=0;record<executed;++record)
                    require(batchResults[record].uid==100000+k*GroupDraws*Commands+record &&
                      SUCCEEDED(static_cast<HRESULT>(batchResults[record].hresult)),
                      "v4 direct80 result UID/HRESULT mismatch");
                }
              }
              auto cpuEnd=threadCpuTicks();
              auto submitEnd=ticks();
              checked(d->EndScene(),"v4 cost scene end");
              const auto pix=pixels(d.p,rt.p,sys.p);
              auto totalEnd=ticks();
              checkColors(pix);
              if(reference.empty())reference=pix;
              else require(pix==reference,"M94 v4/v5 full-frame pixel mismatch");
              if(workload && !staticLastPixel.empty())
                require(pix!=staticLastPixel,"M94 texture changed ID but not pixels");
              std::printf(
                "S1_M94_COMMON workload=%s pair=%d mode=%s draw=128 records=1280 batches=%u refs=4 thread_cpu_us=%.3f submit_us=%.3f wall_us=%.3f pixel_equal=1\n",
                workloadName[workload],pair,modeName[mode],
                mode<=2||mode==5?128u:16u,
                double(cpuEnd-cpuStart)/10.0,
                micros(submitStart,submitEnd),micros(totalStart,totalEnd));
            }
          }
          if(workload==0)staticLastPixel=reference;
          require(control(1u,0u)==0u && control(0u,0u)==0u,
                  "M94 receiver test switch failed to restore default");
        }
      }
      // Wrong typed texture kind must reject before any state change.
      ldb_c61::ResourceRef bad[]{refs[0],refs[1],refs[2]};
      bad[2].kind=ldb_c51::VertexBuffer;
      executed=99;
      auto badState=receiver->submit(d.p,DeviceId,native.data(),
         static_cast<uint32_t>(native.size()),10,
         bad,3,results,16,&executed);
      require(badState==ldb_c61::Status::Unsupported && executed==0,
           "v4 wrong kind texture accepted");
      // Normal re-binding remains possible after every experimental batch.
      checked(d->SetStreamSource(0,nullptr,0,0),"release VB binding");
      checked(d->SetIndices(nullptr),"release IB binding");
      checked(d->SetTexture(0,nullptr),"release texture binding");
      uint64_t hash=14695981039346656037ull;
      for(uint32_t pixel:direct)hash=(hash^pixel)*1099511628211ull;
      std::printf("C61_REAL_DXVK_TEXTURE_V4_DRAW_PIXEL_PARITY_PASS "
                  "cycle=%u colored=%u hash=%016llx\n",
                  cycle,colored,static_cast<unsigned long long>(hash));
    }
    std::puts("C61_REAL_DXVK_V4_SET_TEXTURE_DIRECT_FOUR_LIFECYCLES_PASS");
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

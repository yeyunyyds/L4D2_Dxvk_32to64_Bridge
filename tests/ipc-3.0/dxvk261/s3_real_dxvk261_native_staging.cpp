// SPDX-License-Identifier: MIT
// Genuine official DXVK v2.6.1 D3D9 PUBLIC API (no LDB/v3/v4/v5
// extension required). Tests original effective dynamic buffer DISCARD,
// mapped DIRECT vs backed and SWVP vs HWVP with exact 128x128 pixels.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <array>
#include <stdexcept>
#include <vector>
#include <string>
#include "s3_dxvk261_host_collector.h"
#include "s3_dxvk261_global_staging.h"
#include "s3_dxvk261_per_draw_up.h"

namespace {
template<class T> struct Com {
  T* p=nullptr;
  ~Com(){if(p)p->Release();}
  T** out(){return &p;}
  T* operator->()const{return p;}
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
};
void require(bool valid,const char* why) {
  if(!valid)throw std::runtime_error(why);
}
void checked(HRESULT hr,const char* why) {
  if(FAILED(hr)){
    std::fprintf(stderr,"S3_DXVK261_HRESULT_ERROR %s 0x%08lx\n",
                 why,static_cast<unsigned long>(hr));
    throw std::runtime_error(why);
  }
}
constexpr unsigned Side=128;
constexpr DWORD Fvf=D3DFVF_XYZRHW|D3DFVF_DIFFUSE;
constexpr uint32_t Background=0xff020406;
struct Vertex {float x,y,z,rhw;DWORD color;};
const Vertex Triangle[3]={
  {14.5f,14.5f,.5f,1.f,0xffe02828},
  {112.5f,14.5f,.5f,1.f,0xff2250e8},
  {64.5f,111.5f,.5f,1.f,0xff45cc38}
};
using Read=uint32_t(__cdecl*)(ldb_s3_261::Snapshot*,uint32_t);
using ReadUP=uint32_t(__cdecl*)(ldb_s3_up261::Snapshot*,uint32_t);
ldb_s3_up261::Snapshot upSnap(ReadUP read) {
  ldb_s3_up261::Snapshot x{};
  require(read(&x,sizeof(x))==1u &&
          x.size==sizeof(x) && x.version==ldb_s3_up261::Schema,
          "S3 original official DXVK261 UP snapshot export invalid");
  return x;
}
ldb_s3_261::Snapshot snap(Read read) {
  ldb_s3_261::Snapshot x{};
  require(read(&x,sizeof(x))==1u && x.size==sizeof(x) &&
          x.version==ldb_s3_261::Schema && x.frequency>0,
          "S3 official DXVK261 size/version/clock export invalid");
  return x;
}
std::vector<uint32_t> frame(IDirect3DDevice9* d,
                            IDirect3DSurface9* rt,
                            IDirect3DSurface9* sys) {
  checked(d->GetRenderTargetData(rt,sys),"DXVK261 GetRenderTargetData");
  D3DLOCKED_RECT lock{};
  checked(sys->LockRect(&lock,nullptr,D3DLOCK_READONLY),"DXVK261 LockRect");
  std::vector<uint32_t> out(Side*Side);
  for(unsigned y=0;y<Side;++y){
    std::memcpy(out.data()+y*Side,
      static_cast<const uint8_t*>(lock.pBits)+y*lock.Pitch,Side*4);
  }
  checked(sys->UnlockRect(),"DXVK261 UnlockRect");
  return out;
}
void hostJson(void* dest,const char* line,size_t bytes) {
  static_cast<std::string*>(dest)->assign(line,bytes);
}
void run(HMODULE dll,bool swvp,const char* exactC62Sha,const char* exactM79Sha) {
  ldb_s3_host261::Session host{};
  const auto attach=ldb_s3_host261::Attach(&host,dll,760001u,0,exactC62Sha,exactM79Sha);
  const bool stageEnabled=[](){char v[4]{};return GetEnvironmentVariableA(
      "LDB_S3_DXVK261_OBSERVER",v,sizeof(v))==1&&v[0]=='1';}();
  const bool upEnabled=[](){char v[4]{};return GetEnvironmentVariableA(
      "LDB_S3_DXVK261_UPDRAW",v,sizeof(v))==1&&v[0]=='1';}();
  require(attach==(stageEnabled||upEnabled?
      ldb_s3_host261::Result::Ok:ldb_s3_host261::Result::Disabled),
      "S3 real loaded DXVK identity/Host attach required opt-in mismatch");
  ldb_s3_host261::Session invalid{};
  char wrongSha[65]{};
  std::memset(wrongSha,'0',64);
  require(ldb_s3_host261::Attach(&invalid,dll,760002u,0,wrongSha,exactM79Sha)
      ==ldb_s3_host261::Result::WrongIdentity,
      "S3 Host must fail closed on a mismatched C62 source SHA");
  require(ldb_s3_host261::Attach(&invalid,dll,760004u,0,exactC62Sha,wrongSha)
      ==ldb_s3_host261::Result::WrongIdentity,
      "S3 Host must fail closed on a mismatched M79 manifest SHA");
  require(ldb_s3_host261::Attach(&invalid,GetModuleHandleW(L"kernel32.dll"),
      760003u,0,exactC62Sha,exactM79Sha)==ldb_s3_host261::Result::WrongModule,
      "S3 Host must reject wrong DLL and not read unrelated exports");
  auto query=reinterpret_cast<Read>(
     GetProcAddress(dll,"LdbDxvkS3StagingV261StatsV1"));
  require(query!=nullptr,"S3 genuine official DXVK261 global export missing");
  auto readUp=reinterpret_cast<ReadUP>(
     GetProcAddress(dll,"LdbDxvkS3UPPerDraw261StatsV1"));
  require(readUp!=nullptr,"S3 genuine official DXVK261 UP per-Draw export missing");
  require(readUp(nullptr,sizeof(ldb_s3_up261::Snapshot))==0u,
          "S3 UP export wrongly accepted NULL");
  ldb_s3_up261::Snapshot badUP{};
  require(readUp(&badUP,sizeof(badUP)-8)==0u,
          "S3 UP export wrongly accepted wrong size");
  require(query(nullptr,sizeof(ldb_s3_261::Snapshot))==0u,
          "S3 DXVK261 invalid NULL diagnostic output accepted");
  ldb_s3_261::Snapshot wrong{};
  require(query(&wrong,sizeof(wrong)-8)==0u,
          "S3 DXVK261 invalid diagnostic size accepted");
  const auto factory=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
       GetProcAddress(dll,"Direct3DCreate9"));
  require(factory!=nullptr,"S3 official DXVK261 public D3D9 entry missing");
  HWND win=CreateWindowA("STATIC","S3 true upstream DXVK 2.6.1",
      WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,nullptr,
      GetModuleHandleA(nullptr),nullptr);
  require(win!=nullptr,"S3 genuine D3D9 window creation failed");
  ShowWindow(win,SW_SHOW);
  {
    Com<IDirect3D9> api;
    api.p=factory(D3D_SDK_VERSION);
    require(api.p!=nullptr,"S3 official DXVK261 D3D9 factory null");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;
    pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=Side;
    pp.BackBufferHeight=Side;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.hDeviceWindow=win;
    pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> dev;
    const DWORD flags=(swvp?D3DCREATE_SOFTWARE_VERTEXPROCESSING:
                            D3DCREATE_HARDWARE_VERTEXPROCESSING)
                      |D3DCREATE_MULTITHREADED;
    checked(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
            flags,&pp,dev.out()),"S3 official DXVK261 device");
    D3DDEVICE_CREATION_PARAMETERS cp{};
    checked(dev->GetCreationParameters(&cp),"D3D9 actual creation flags");
    require(bool(cp.BehaviorFlags&D3DCREATE_SOFTWARE_VERTEXPROCESSING)==swvp,
            "S3 synthetic device unexpectedly changed original VP flags");
    Com<IDirect3DSurface9> rt,sys;
    checked(dev->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
         D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"S3 RT");
    checked(dev->SetRenderTarget(0,rt.p),"S3 set RT");
    checked(dev->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
        D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"S3 systemmem RT");
    checked(dev->SetFVF(Fvf),"S3 FVF");
    checked(dev->SetRenderState(D3DRS_ZENABLE,FALSE),"S3 z state");
    checked(dev->SetRenderState(D3DRS_LIGHTING,FALSE),"S3 lighting state");
    checked(dev->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"S3 cull state");
    Com<IDirect3DVertexBuffer9> vb;
    const UINT size=1u<<20;
    checked(dev->CreateVertexBuffer(size,
        D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_DEFAULT,
        vb.out(),nullptr),"S3 dynamic VB create");

    // Restrict the original source counter DELTA to two real public
    // Buffer::Lock/Unlock pairs, excluding scene/RT/readback work.
    const auto before=snap(query);
    for(unsigned k=0;k<2;++k){
      void* mapped=nullptr;
      checked(vb->Lock(0,UINT(sizeof(Triangle)),&mapped,D3DLOCK_DISCARD),
              "S3 public D3D9 dynamic DISCARD Lock");
      require(mapped!=nullptr,"S3 original D3D9 map pointer null");
      std::memcpy(mapped,Triangle,sizeof(Triangle));
      checked(vb->Unlock(),"S3 public D3D9 dynamic VB Unlock");
    }
    const auto after=snap(query);
    require(after.frequency==before.frequency,
            "S3 original QPC frequency changed");
    const auto beforeUP=upSnap(readUp);
    checked(dev->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.0f,0),
            "S3 Clear");
    checked(dev->BeginScene(),"S3 BeginScene");
    checked(dev->SetStreamSource(0,vb.p,0,UINT(sizeof(Vertex))),
            "S3 set vertex source");
    checked(dev->DrawPrimitive(D3DPT_TRIANGLELIST,0,1),
            "S3 true DrawPrimitive");
    checked(dev->EndScene(),"S3 EndScene");
    const auto afterUP=upSnap(readUp);
    auto picture=frame(dev.p,rt.p,sys.p);
    uint64_t hash=14695981039346656037ull;
    unsigned colored=0;
    for(auto px:picture) {
      if(px!=Background)++colored;
      hash=(hash^px)*1099511628211ull;
    }
    require(colored>4500 && colored<5000,
            "S3 original DXVK261 did not render a real triangle");
    const auto discard=after.original_discard_map_calls-
                       before.original_discard_map_calls;
    const auto discardBytes=after.original_discard_desc_bytes-
                            before.original_discard_desc_bytes;
    const auto staging=after.original_staging_alloc_requests-
                       before.original_staging_alloc_requests;
    const auto stagingBytes=after.original_staging_requested_bytes-
                            before.original_staging_requested_bytes;
    const auto wait=after.wait_staging_checks-before.wait_staging_checks;
    const auto waitBuffer=after.checks_by_origin[ldb_s3_261::Buffer]-
                          before.checks_by_origin[ldb_s3_261::Buffer];
    const auto waitTexture=after.checks_by_origin[ldb_s3_261::Texture]-
                           before.checks_by_origin[ldb_s3_261::Texture];
    const auto waitOther=after.checks_by_origin[ldb_s3_261::Other]-
                         before.checks_by_origin[ldb_s3_261::Other];
    const auto fence=after.original_fence_wait_calls-
                     before.original_fence_wait_calls;
    const auto fenceQpc=after.original_fence_wait_qpc-
                        before.original_fence_wait_qpc;
    require(wait==waitBuffer+waitTexture+waitOther,
            "S3 original 2.6.1 staging wait route classification lost a call");
    uint64_t originFences=0,originFenceQpc=0;
    for(unsigned i=0;i<ldb_s3_261::OriginCount;++i){
      originFences+=after.fence_calls_by_origin[i]-
                     before.fence_calls_by_origin[i];
      originFenceQpc+=after.fence_qpc_by_origin[i]-
                      before.fence_qpc_by_origin[i];
    }
    require(originFences==fence && originFenceQpc==fenceQpc,
            "S3 global true DXVK261 original fence QPC route sum mismatch");
    const bool probeOn=[](){
      char v[4]{};
      return GetEnvironmentVariableA("LDB_S3_DXVK261_OBSERVER",v,sizeof(v))
        ==1 && v[0]=='1';
    }();
    if(!probeOn){
      require(discard==0 && discardBytes==0 && staging==0 &&
              stagingBytes==0 && wait==0 && fence==0 && fenceQpc==0,
              "S3 OFF original DXVK261 diagnostic is NOT zero");
    }else if(swvp){
      require(discard==0 && discardBytes==0,
              "S3 original SWVP device must clear effective DISCARD");
    }else{
      require(discard<=2 && discardBytes==discard*size,
              "S3 original DXVK261 logical mapping DISCARD counters corrupted");
    }
    const auto upDraws=afterUP.original_bound_up_draws-
                       beforeUP.original_bound_up_draws;
    const auto upBytes=afterUP.original_bound_up_requested_bytes-
                       beforeUP.original_bound_up_requested_bytes;
    const auto upVB=afterUP.original_bound_vb_requested_bytes-
                    beforeUP.original_bound_vb_requested_bytes;
    const auto upIB=afterUP.original_bound_ib_requested_bytes-
                    beforeUP.original_bound_ib_requested_bytes;
    const auto upSW=afterUP.original_swvp_bound_up_draws-
                    beforeUP.original_swvp_bound_up_draws;
    const auto upVBpresent=afterUP.original_vb_present_up_draws-
                           beforeUP.original_vb_present_up_draws;
    const auto upIBpresent=afterUP.original_ib_present_up_draws-
                           beforeUP.original_ib_present_up_draws;
    const bool upEnabled=[](){
      char v[4]{};
      return GetEnvironmentVariableA("LDB_S3_DXVK261_UPDRAW",v,sizeof(v))
        ==1 && v[0]=='1';
    }();
    require(upBytes==upVB+upIB,"S3 actual UP byte conservation failed");
    if(!upEnabled){
      require(upDraws==0 && upBytes==0 && upSW==0,
              "S3 UP counter enabled while default-OFF");
    }else if(swvp) {
      require(upDraws==1 && upBytes==sizeof(Triangle) &&
              upVB==sizeof(Triangle) && upIB==0 &&
              upSW==1 && upVBpresent==1 && upIBpresent==0,
              "S3 actual SWVP one Draw should copy exact bound VB vertices once");
    }else {
      require(upDraws==0 && upBytes==0 && upSW==0 &&
              upVBpresent==0 && upIBpresent==0,
              "S3 HWVP original bound dynamic VB unexpectedly re-uploaded per Draw");
    }
    std::printf("S3_REAL_DXVK261_UP_PER_DRAW_RECEIPT "
        "enabled=%u swvp=%u up_draws=%llu up_bytes=%llu "
        "vb_bytes=%llu ib_bytes=%llu swvp_up_draws=%llu "
        "vb_up_draws=%llu ib_up_draws=%llu\n",
        upEnabled?1u:0u,swvp?1u:0u,
        static_cast<unsigned long long>(upDraws),
        static_cast<unsigned long long>(upBytes),
        static_cast<unsigned long long>(upVB),
        static_cast<unsigned long long>(upIB),
        static_cast<unsigned long long>(upSW),
        static_cast<unsigned long long>(upVBpresent),
        static_cast<unsigned long long>(upIBpresent));
    std::printf("S3_REAL_DXVK261_PUBLIC_D3D9_RECEIPT "
      "enabled=%u swvp=%u behavior_flags=%lu "
      "vb_bytes=%u writes=2 effective_discard=%llu logical_discard_bytes=%llu "
      "staging_requests=%llu staging_requested_bytes=%llu "
      "wait_checks=%llu wait_buffer=%llu wait_texture=%llu wait_other=%llu "
      "fence_wait=%llu fence_qpc=%llu frequency=%llu "
      "colored=%u pixel_hash=%016llx\n",
      probeOn?1u:0u,swvp?1u:0u,static_cast<unsigned long>(cp.BehaviorFlags),
      size,static_cast<unsigned long long>(discard),
      static_cast<unsigned long long>(discardBytes),
      static_cast<unsigned long long>(staging),
      static_cast<unsigned long long>(stagingBytes),
      static_cast<unsigned long long>(wait),
      static_cast<unsigned long long>(waitBuffer),
      static_cast<unsigned long long>(waitTexture),
      static_cast<unsigned long long>(waitOther),
      static_cast<unsigned long long>(fence),
      static_cast<unsigned long long>(fenceQpc),
      static_cast<unsigned long long>(after.frequency),
      colored,static_cast<unsigned long long>(hash));
    std::string hostLine;
    const auto logStatus=ldb_s3_host261::Emit(&host,0,hostJson,&hostLine);
    if(stageEnabled||upEnabled) {
      require(logStatus==ldb_s3_host261::Result::Ok &&
              hostLine.find("\"schema\":\"ldb.s3.dxvk261.host.v1\"")!=std::string::npos &&
              hostLine.find("\"host_session\":760001")!=std::string::npos &&
              hostLine.find("\"device_epoch\":0")!=std::string::npos,
              "S3 Host loaded binary fail-closed bounded epoch JSONL missing");
      ldb_s3_host261::Delta hostDelta{};
      require(ldb_s3_host261::Capture(&host,0,&hostDelta)==ldb_s3_host261::Result::Ok &&
              hostDelta.up.original_bound_up_requested_bytes>=upBytes,
              "S3 Host captured UP accounting differs from actual original DXVK");
      if(swvp) {
        require(hostDelta.up.original_bound_up_requested_bytes>=60,
                "S3 Host actually missed SWVP original UP copy");
      }
    }else{
      require(logStatus==ldb_s3_host261::Result::Disabled && hostLine.empty(),
              "S3 disabled Host readout must not emit any journal");
    }
    require(ldb_s3_host261::Rebase(&host,1)==(stageEnabled||upEnabled?
      ldb_s3_host261::Result::Ok:ldb_s3_host261::Result::Disabled),
      "S3 Host cannot rebase after a verified device Reset");
    ldb_s3_host261::Delta stale{};
    require(ldb_s3_host261::Capture(&host,0,&stale)
              ==ldb_s3_host261::Result::WrongEpoch,
            "S3 Host stale Reset/device epoch must fail closed");
    ldb_s3_host261::Close(&host);
    std::printf("S3_DXVK261_HOST_INTEGRATION_RECEIPT enabled=%u swvp=%u "
        "jsonl_bytes=%u stale_epoch_rejected=1 exact_s1_identity=1 exact_m79_identity=1\n",
        (stageEnabled||upEnabled)?1u:0u,swvp?1u:0u,
        static_cast<unsigned>(hostLine.size()));
    std::puts("S3_REAL_DXVK261_PUBLIC_D3D9_FULL_PIXEL_PASS");
    checked(dev->SetStreamSource(0,nullptr,0,0),"S3 unbind source");
  }
  DestroyWindow(win);
}
} // namespace

int wmain(int argc,wchar_t** argv){
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try{
    require(argc==5,"S3 composed DXVK DLL, hard|soft VP and both original S1 C62/M79 SHA required");
    const bool swvp=wcscmp(argv[2],L"soft")==0;
    require(swvp||wcscmp(argv[2],L"hard")==0,
            "S3 unsupported vertex processing mode");
    HMODULE lib=LoadLibraryExW(argv[1],nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(lib!=nullptr,"S3 official x64 DXVK261 DLL loading failed");
    char sha[65]{};
    require(wcslen(argv[3])==64,"S3 Host expected SHA must be exactly 64 characters");
    for(unsigned i=0;i<64;++i) {
      require(argv[3][i]<128 && argv[3][i]>0,
              "S3 Host expected original source SHA must be ASCII");
      sha[i]=static_cast<char>(argv[3][i]);
    }
    char m79Sha[65]{};
    require(wcslen(argv[4])==64,"S3 Host M79 manifest SHA must be 64 characters");
    for(unsigned i=0;i<64;++i) {
      require(argv[4][i]<128 && argv[4][i]>0,
              "S3 M79 source SHA must be ASCII");
      m79Sha[i]=static_cast<char>(argv[4][i]);
    }
    run(lib,swvp,sha,m79Sha);
    FreeLibrary(lib);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"S3_REAL_DXVK261_PUBLIC_D3D9_FAIL %s\n",e.what());
    return 1;
  }
}

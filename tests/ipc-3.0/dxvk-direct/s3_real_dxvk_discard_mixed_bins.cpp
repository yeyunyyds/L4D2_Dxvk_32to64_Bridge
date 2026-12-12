// SPDX-License-Identifier: MIT
// C62 original x64 DXVK real device: genuine D3D9 buffer writes versus
// versioned direct multi-update Lock->memcpy->Unlock within ONE device lock.
// No x86 IPC integration or gameplay FPS assertion.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <stdexcept>
#include <vector>
#include "c62_upload_receiver.h"
#include "s3_dxvk_discard_throttle_probe.h"
#include "s3_dxvk_discard_size_bins.h"
namespace {
template<class T>struct Com {
  T* p=nullptr;
  ~Com(){ if(p)p->Release(); }
  T** out(){return &p;}
  T* operator->()const{return p;}
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
};
void require(bool ok,const char* text){
  if(!ok)throw std::runtime_error(text);
}
void checked(HRESULT hr,const char* text){
  if(FAILED(hr)){
    std::fprintf(stderr,"S3_HRESULT_ERROR %s 0x%08lx\n",text,(unsigned long)hr);
    throw std::runtime_error(text);
  }
}
constexpr unsigned Side=128;
constexpr uint32_t Background=0xff020406u;
struct Vertex {float x,y,z,rhw;uint32_t color;};
constexpr DWORD Fvf=D3DFVF_XYZRHW|D3DFVF_DIFFUSE;
const Vertex Triangle[3]={
  {14.5f,14.5f,.5f,1.f,0xffe02828u},
  {112.5f,14.5f,.5f,1.f,0xff2250e8u},
  {64.5f,111.5f,.5f,1.f,0xff45cc38u}
};
const uint16_t Indices[3]={0,1,2};
struct Mutation {
  uint32_t kind,offset,flags;
  std::vector<uint8_t> bytes;
};
template<class T>Mutation make(uint32_t kind,uint32_t offset,uint32_t flags,T x){
  Mutation m{kind,offset,flags,{}};
  m.bytes.resize(sizeof(T));
  std::memcpy(m.bytes.data(),&x,sizeof(T));
  return m;
}
std::vector<Mutation> makeUpdates(unsigned cycle) {
  std::vector<Mutation> m;
  m.reserve(32);
  // Fresh dynamic DEFAULT buffers per cycle, full DISCARD first.
  Mutation initVB{ldb_c62::VertexBuffer,0,D3DLOCK_DISCARD,{}};
  initVB.bytes.resize(sizeof(Triangle));
  std::memcpy(initVB.bytes.data(),Triangle,sizeof(Triangle));
  m.push_back(std::move(initVB));
  Mutation initIB{ldb_c62::IndexBuffer,0,D3DLOCK_DISCARD,{}};
  initIB.bytes.resize(sizeof(Indices));
  std::memcpy(initIB.bytes.data(),Indices,sizeof(Indices));
  m.push_back(std::move(initIB));
  // Small (1-4 byte) NOOVERWRITE patches. Before the first Draw these do
  // not overlap with an in-flight GPU buffer slice; original order matters.
  for(unsigned i=0;i<3;++i) {
    const uint32_t color=Triangle[i].color;
    const uint32_t offset=uint32_t(i*sizeof(Vertex)+offsetof(Vertex,color));
    m.push_back(make(ldb_c62::VertexBuffer,offset,D3DLOCK_NOOVERWRITE,
       uint16_t(color&0xffffu)));
    m.push_back(make(ldb_c62::VertexBuffer,offset+2,D3DLOCK_NOOVERWRITE,
       uint16_t(color>>16)));
  }
  for(unsigned i=0;i<3;++i)
    m.push_back(make(ldb_c62::IndexBuffer,i*sizeof(uint16_t),
       D3DLOCK_NOOVERWRITE,Indices[i]));
  // More tiny updates to model hot small-writes, without changing pixels.
  for(unsigned i=0;i<8;++i){
    const unsigned vertex=(i+cycle)%3;
    const uint32_t col=Triangle[vertex].color;
    m.push_back(make(ldb_c62::VertexBuffer,
        uint32_t(vertex*sizeof(Vertex)+offsetof(Vertex,color)+i%4),
        D3DLOCK_NOOVERWRITE,
        static_cast<uint8_t>((col>>(8*(i%4)))&0xff)));
  }
  return m;
}
std::vector<uint32_t> pixels(IDirect3DDevice9* d,
  IDirect3DSurface9* rt,IDirect3DSurface9* sys){
  checked(d->GetRenderTargetData(rt,sys),"GetRenderTargetData");
  D3DLOCKED_RECT r{};
  checked(sys->LockRect(&r,nullptr,D3DLOCK_READONLY),"readback LockRect");
  std::vector<uint32_t> out(Side*Side);
  for(unsigned y=0;y<Side;++y)
    std::memcpy(out.data()+y*Side,
      static_cast<const uint8_t*>(r.pBits)+y*r.Pitch,Side*4);
  checked(sys->UnlockRect(),"readback UnlockRect");
  return out;
}
void ordinaryUpload(IDirect3DVertexBuffer9* vb,IDirect3DIndexBuffer9* ib,
                    const std::vector<Mutation>& updates){
  for(const auto& u:updates) {
    void* p=nullptr;
    if(u.kind==ldb_c62::VertexBuffer){
      checked(vb->Lock(u.offset,UINT(u.bytes.size()),&p,u.flags),"baseline VB Lock");
      std::memcpy(p,u.bytes.data(),u.bytes.size());
      checked(vb->Unlock(),"baseline VB Unlock");
    }else{
      checked(ib->Lock(u.offset,UINT(u.bytes.size()),&p,u.flags),"baseline IB Lock");
      std::memcpy(p,u.bytes.data(),u.bytes.size());
      checked(ib->Unlock(),"baseline IB Unlock");
    }
  }
}
void draw(IDirect3DDevice9* d,IDirect3DVertexBuffer9* vb,
  IDirect3DIndexBuffer9* ib){
  checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"clear");
  checked(d->BeginScene(),"BeginScene");
  checked(d->SetStreamSource(0,vb,0,sizeof(Vertex)),"SetStreamSource");
  checked(d->SetIndices(ib),"SetIndices");
  checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),"DrawIndexed");
  checked(d->EndScene(),"EndScene");
}
void run(HMODULE dll,UINT bufferMiB){
  auto query=reinterpret_cast<ldb_c62::Query>(
      GetProcAddress(dll,"LdbDxvkQueryBufferUploadsV5"));
  require(query!=nullptr,"C62 real patched DXVK v5 export missing");
  auto receiver=query(ldb_c62::Abi,ldb_c62::Fingerprint);
  require(ldb_c62::compatible(receiver),"C62 actual v5 DXVK ABI mismatch");
  using ReadThrottle=uint32_t(__cdecl*)(ldb_s3_throttle::Snapshot*,uint32_t);
  auto readThrottle=reinterpret_cast<ReadThrottle>(
      GetProcAddress(dll,"LdbDxvkS3ThrottleStatsV1"));
  require(readThrottle!=nullptr,"S3 real DXVK DISCARD throttle export missing");
  using ReadBins=uint32_t(__cdecl*)(ldb_s3_bins::Snapshot*,uint32_t);
  auto readBins=reinterpret_cast<ReadBins>(
      GetProcAddress(dll,"LdbDxvkS3DiscardSizeHistogramV1"));
  require(readBins!=nullptr,"S3 additive true DXVK size histogram export missing");
  const bool observed=[] {
    char v[4]{};
    return GetEnvironmentVariableA("LDB_S3_DXVK_DISCARD_THROTTLE",v,
                                   sizeof(v))==1 && v[0]=='1';
  }();
  auto create=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
      GetProcAddress(dll,"Direct3DCreate9"));
  require(create!=nullptr,"C62 Direct3DCreate9 missing");
  HWND win=CreateWindowA("STATIC","C62 VB/IB upload",
    WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,nullptr,
    GetModuleHandleA(nullptr),nullptr);
  require(win!=nullptr,"C62 CreateWindow");
  ShowWindow(win,SW_SHOW);
  {
    Com<IDirect3D9> api;
    api.p=create(D3D_SDK_VERSION);
    require(api.p!=nullptr,"C62 factory");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.hDeviceWindow=win;
    pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> d,foreign;
    checked(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
       D3DCREATE_HARDWARE_VERTEXPROCESSING|D3DCREATE_MULTITHREADED,&pp,d.out()),"device");
    checked(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
       D3DCREATE_HARDWARE_VERTEXPROCESSING|D3DCREATE_MULTITHREADED,&pp,foreign.out()),"foreign device");
    Com<IDirect3DSurface9> rt,sys;
    checked(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
       D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"render target");
    checked(d->SetRenderTarget(0,rt.p),"SetRenderTarget");
    checked(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
       D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"sysmem surface");
    checked(d->SetFVF(Fvf),"FVF");
    checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"Z");
    checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"lighting");
    checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"cull");
    std::vector<uint32_t> lastReference;
    for(unsigned cycle=0;cycle<4;++cycle){
      Com<IDirect3DVertexBuffer9> bVB,dVB;
      Com<IDirect3DIndexBuffer9> bIB,dIB;
      checked(d->CreateVertexBuffer(sizeof(Triangle),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
          Fvf,D3DPOOL_DEFAULT,bVB.out(),nullptr),"baseline VB create");
      checked(d->CreateIndexBuffer(sizeof(Indices),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
          D3DFMT_INDEX16,D3DPOOL_DEFAULT,bIB.out(),nullptr),"baseline IB create");
      checked(d->CreateVertexBuffer(sizeof(Triangle),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
          Fvf,D3DPOOL_DEFAULT,dVB.out(),nullptr),"direct VB create");
      checked(d->CreateIndexBuffer(sizeof(Indices),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
          D3DFMT_INDEX16,D3DPOOL_DEFAULT,dIB.out(),nullptr),"direct IB create");
      auto changes=makeUpdates(cycle);
      ordinaryUpload(bVB.p,bIB.p,changes);
      draw(d.p,bVB.p,bIB.p);
      auto baseline=pixels(d.p,rt.p,sys.p);
      std::vector<ldb_c62::Update> descriptors;
      descriptors.reserve(changes.size());
      for(const auto& m:changes)
        descriptors.push_back({m.kind==ldb_c62::VertexBuffer?21u:22u,
          m.kind,m.offset,uint32_t(m.bytes.size()),m.flags,
          m.kind==ldb_c62::VertexBuffer?
            static_cast<IUnknown*>(dVB.p):static_cast<IUnknown*>(dIB.p),
          m.bytes.data()});
      std::array<ldb_c62::Result,ldb_c62::MaxUpdates> results{};
      uint32_t executed=99;
      auto status=receiver->submit(d.p,300,
         descriptors.data(),uint32_t(descriptors.size()),
         results.data(),uint32_t(results.size()),&executed);
      require(status==ldb_c62::Status::Ok &&
              executed==descriptors.size(),
              "C62 actual DXVK single-lock multi VB/IB update batch");
      for(unsigned i=0;i<executed;++i)
        require(results[i].id==descriptors[i].id &&
          SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
          "C62 per-update result mismatch");
      draw(d.p,dVB.p,dIB.p);
      auto direct=pixels(d.p,rt.p,sys.p);
      require(direct==baseline,"C62 full 128x128 VB/IB update pixels differ");
      lastReference=direct;
      unsigned colored=0;
      uint64_t hash=14695981039346656037ull;
      for(uint32_t p:direct){if(p!=Background)++colored;
        hash=(hash^p)*1099511628211ull;}
      require(colored>4500&&colored<5000,
              "C62 no real triangle after dynamic VB/IB uploads");
      // Completely reject wrong-type, foreign-device and out-of-bounds
      // batches before modifying even the first update.
      auto invalid=descriptors;
      invalid.back().offset=UINT32_MAX;
      executed=77;
      require(receiver->submit(d.p,300,invalid.data(),
        uint32_t(invalid.size()),results.data(),uint32_t(results.size()),
        &executed)==ldb_c62::Status::Unsupported && executed==0,
        "C62 should reject out-of-bounds preflight before any write");
      invalid=descriptors;
      invalid[0].kind=ldb_c62::IndexBuffer;
      executed=77;
      require(receiver->submit(d.p,300,invalid.data(),
        uint32_t(invalid.size()),results.data(),uint32_t(results.size()),
        &executed)==ldb_c62::Status::Unsupported && executed==0,
        "C62 wrong typed VB as IB accepted");
      executed=77;
      require(receiver->submit(foreign.p,300,descriptors.data(),
        uint32_t(descriptors.size()),results.data(),
        uint32_t(results.size()),&executed)==ldb_c62::Status::Unsupported &&
        executed==0,"C62 foreign-device resource accepted");
      checked(d->SetStreamSource(0,nullptr,0,0),"unbind VB");
      checked(d->SetIndices(nullptr),"unbind IB");
      std::printf("S3_REAL_DXVK_DYNAMIC_VB_IB_SINGLE_LOCK_PIXEL_PARITY_PASS "
        "cycle=%u updates=%u colored=%u hash=%016llx\n",cycle,
        static_cast<unsigned>(changes.size()),colored,
        static_cast<unsigned long long>(hash));
    }
    // S3 positive control deliberately uses HWVP-capable D3D9 devices.\n    // In pinned public DXVK CanOnlySWVP() reinterprets DISCARD as\n    // NOOVERWRITE, which would make this allocation throttle gate invalid.\n    // This is NOT a game configuration change.\n    // S3 positive control: the ORIGINAL DXVK LockBuffer DISCARD path
    // accounts entire 48 MiB resource on every write, though v5 bytes
    // consumed are just 4 x sizeof(Triangle). Fixed work and unchanged ABI.
    ldb_s3_bins::Snapshot binBefore{};
    require(readBins(&binBefore,sizeof(binBefore))==1 && binBefore.version==1,
            "S3 additive histogram export before version mismatch");
    ldb_s3_throttle::Snapshot before{};
    require(readThrottle(&before,sizeof(before))==1 && before.version==1,
            "S3 throttle reader version mismatch before positive control");
    const UINT LargeVB=bufferMiB*1024u*1024u;
    Com<IDirect3DVertexBuffer9> bigVB;
    Com<IDirect3DIndexBuffer9> bigIB;
    checked(d->CreateVertexBuffer(LargeVB,
        D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_DEFAULT,
        bigVB.out(),nullptr),"big dynamic VB");
    checked(d->CreateIndexBuffer(sizeof(Indices),
        D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,
        D3DPOOL_DEFAULT,bigIB.out(),nullptr),"big tiny IB");
    void* bigIndexData=nullptr;
    checked(bigIB->Lock(0,sizeof(Indices),&bigIndexData,D3DLOCK_DISCARD),
            "big indexed triangle IB map");
    std::memcpy(bigIndexData,Indices,sizeof(Indices));
    checked(bigIB->Unlock(),"big tiny IB unmap");
    std::array<ldb_c62::Update,4> discards{};
    for(auto& u:discards)
      u={323u,ldb_c62::VertexBuffer,0,uint32_t(sizeof(Triangle)),
         D3DLOCK_DISCARD,static_cast<IUnknown*>(bigVB.p),
         reinterpret_cast<const uint8_t*>(Triangle)};
    std::array<ldb_c62::Result,ldb_c62::MaxUpdates> hugeResults{};
    uint32_t hugeExecuted=999;
    LARGE_INTEGER tickBegin{},tickEnd{},tickFreq{};
    QueryPerformanceFrequency(&tickFreq);
    QueryPerformanceCounter(&tickBegin);
    const auto hugeStatus=receiver->submit(d.p,300,
        discards.data(),uint32_t(discards.size()),
        hugeResults.data(),uint32_t(hugeResults.size()),&hugeExecuted);
    QueryPerformanceCounter(&tickEnd);
    require(hugeStatus==ldb_c62::Status::Ok && hugeExecuted==4,
            "S3 large DISCARD v5 receiver did not complete exactly once");
    for(unsigned i=0;i<hugeExecuted;++i)
      require(hugeResults[i].id==323u &&
              SUCCEEDED(static_cast<HRESULT>(hugeResults[i].hresult)),
              "S3 large DISCARD wrong per-update HRESULT/UID");
    draw(d.p,bigVB.p,bigIB.p);
    const auto hugePixels=pixels(d.p,rt.p,sys.p);
    require(hugePixels==lastReference && hugePixels.size()==Side*Side,
            "S3 huge dynamic DISCARD changed true 128x128 D3D9 pixels");
    ldb_s3_bins::Snapshot binAfter{};
    require(readBins(&binAfter,sizeof(binAfter))==1 && binAfter.version==1,
            "S3 additive histogram export after version mismatch");
    ldb_s3_throttle::Snapshot after{};
    require(readThrottle(&after,sizeof(after))==1 && after.version==1,
            "S3 throttle reader version mismatch after positive control");
    const auto discardsAdded=after.discard_calls-before.discard_calls;
    const auto bytesAdded=after.discard_buffer_bytes-before.discard_buffer_bytes;
    const auto throttleAdded=after.throttle_calls-before.throttle_calls;
    const auto softAdded=after.soft_flush_requests-before.soft_flush_requests;
    const auto forcedAdded=after.hard_execute_flush_calls-before.hard_execute_flush_calls;
    const auto fenceAdded=after.fence_wait_calls-before.fence_wait_calls;
    std::printf("S3_REAL_DXVK_DISC_THROTTLE_RECEIPT enabled=%u sweep_mib=%u "
      "v5_before=%llu v5_after=%llu discard_calls=%llu "
      "discard_buffer_bytes=%llu throttle_calls=%llu soft_flush=%llu "
      "hard_flush=%llu fence_wait=%llu peak_alloc=%llu "
      "forced_flush_qpc=%llu fence_wait_qpc=%llu "
      "caller_qpc=%llu frequency=%llu\n",
      observed?1u:0u,bufferMiB,
      static_cast<unsigned long long>(before.v5_ingress),
      static_cast<unsigned long long>(after.v5_ingress),
      static_cast<unsigned long long>(discardsAdded),
      static_cast<unsigned long long>(bytesAdded),
      static_cast<unsigned long long>(throttleAdded),
      static_cast<unsigned long long>(softAdded),
      static_cast<unsigned long long>(forcedAdded),
      static_cast<unsigned long long>(fenceAdded),
      static_cast<unsigned long long>(after.peak_allocated_including_discard_bytes),
      static_cast<unsigned long long>(after.hard_execute_flush_qpc-before.hard_execute_flush_qpc),
      static_cast<unsigned long long>(after.fence_wait_qpc-before.fence_wait_qpc),
      static_cast<unsigned long long>(tickEnd.QuadPart-tickBegin.QuadPart),
      static_cast<unsigned long long>(tickFreq.QuadPart));
    if(observed) {
      require(after.v5_ingress==before.v5_ingress+1 &&
              discardsAdded==4 && bytesAdded==4ull*LargeVB &&
              throttleAdded==4 &&
              softAdded+forcedAdded<=throttleAdded &&
              fenceAdded<=throttleAdded &&
              after.peak_allocated_including_discard_bytes>=4ull*LargeVB,
              "S3 sweep: whole-resource DISCARD accounting wrong");
      if(bufferMiB==48u)
        require(fenceAdded>=1 && softAdded+forcedAdded>=1 &&
                after.peak_allocated_including_discard_bytes>90ull*1024ull*1024ull,
                "S3 48MiB confirmed positive control unexpectedly missing");
    } else {
      require(after.v5_ingress==0 && after.discard_calls==0 &&
              after.discard_buffer_bytes==0 && after.throttle_calls==0 &&
              after.soft_flush_requests==0 &&
              after.hard_execute_flush_calls==0 && after.fence_wait_calls==0,
              "S3 disabled throttle observer unexpectedly changed counters");
    }
    const auto k=ldb_s3_bins::bucket(LargeVB);
    for(unsigned i=0;i<8;++i) {
      const auto calls=binAfter.discard_calls[i]-binBefore.discard_calls[i];
      const auto bytes=binAfter.discard_resource_bytes[i]-binBefore.discard_resource_bytes[i];
      const auto waits=binAfter.attributed_fence_wait_calls[i]-
                       binBefore.attributed_fence_wait_calls[i];
      const auto qpc=binAfter.attributed_fence_wait_qpc[i]-
                     binBefore.attributed_fence_wait_qpc[i];
      if(observed && i==k) {
        require(calls==4 && bytes==4ull*LargeVB && waits==fenceAdded &&
                qpc==after.fence_wait_qpc-before.fence_wait_qpc,
                "S3 real DXVK size bin does not match original measured GPU wait");
      }else {
        require(calls==0 && bytes==0 && waits==0 && qpc==0,
                "S3 other bin / disabled receiver leaked real GPU wait attribution");
      }
    }
    const auto binCalls=binAfter.discard_calls[k]-binBefore.discard_calls[k];
    const auto binBytes=binAfter.discard_resource_bytes[k]-
                        binBefore.discard_resource_bytes[k];
    const auto binFences=binAfter.attributed_fence_wait_calls[k]-
                         binBefore.attributed_fence_wait_calls[k];
    const auto binFenceQpc=binAfter.attributed_fence_wait_qpc[k]-
                           binBefore.attributed_fence_wait_qpc[k];
    require(!observed || binAfter.max_discard_resource_size_bytes>=LargeVB,
            "S3 original 48MiB map size high-water lost");
    std::printf("S3_REAL_DXVK_SIZE_BUCKET_RECEIPT enabled=%u size_mib=%u "
        "bucket=%u count=%llu bytes=%llu fence_calls=%llu "
        "fence_qpc=%llu max_bytes=%llu\n",
        observed?1u:0u,bufferMiB,k,
        static_cast<unsigned long long>(binCalls),
        static_cast<unsigned long long>(binBytes),
        static_cast<unsigned long long>(binFences),
        static_cast<unsigned long long>(binFenceQpc),
        static_cast<unsigned long long>(binAfter.max_discard_resource_size_bytes));
    // M78 downsteam regression missing from earlier V6: multiple distinct
    // dynamic resource SIZE BUCKETS in ONE valid v5 receiver call. Existing
    // V6 batched four writes only against one VB size.
    ldb_s3_bins::Snapshot mixedStart{};
    ldb_s3_throttle::Snapshot mixedThrottleStart{};
    require(readBins(&mixedStart,sizeof(mixedStart))==1 &&
            readThrottle(&mixedThrottleStart,sizeof(mixedThrottleStart))==1,
            "S3 genuine mixed submit original counter baseline missing");
    Com<IDirect3DVertexBuffer9> vb8,vb24;
    checked(d->CreateVertexBuffer(8u*1024u*1024u,
        D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_DEFAULT,
        vb8.out(),nullptr),"S3 create 8MiB mixed VB");
    checked(d->CreateVertexBuffer(24u*1024u*1024u,
        D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_DEFAULT,
        vb24.out(),nullptr),"S3 create 24MiB mixed VB");
    const std::array<ldb_c62::Update,6> mixed{{
      {808u,ldb_c62::VertexBuffer,0,uint32_t(sizeof(Triangle)),
        D3DLOCK_DISCARD,static_cast<IUnknown*>(vb8.p),
        reinterpret_cast<const uint8_t*>(Triangle)},
      {824u,ldb_c62::VertexBuffer,0,uint32_t(sizeof(Triangle)),
        D3DLOCK_DISCARD,static_cast<IUnknown*>(vb24.p),
        reinterpret_cast<const uint8_t*>(Triangle)},
      {848u,ldb_c62::VertexBuffer,0,uint32_t(sizeof(Triangle)),
        D3DLOCK_DISCARD,static_cast<IUnknown*>(bigVB.p),
        reinterpret_cast<const uint8_t*>(Triangle)},
      {808u,ldb_c62::VertexBuffer,0,uint32_t(sizeof(Triangle)),
        D3DLOCK_DISCARD,static_cast<IUnknown*>(vb8.p),
        reinterpret_cast<const uint8_t*>(Triangle)},
      {824u,ldb_c62::VertexBuffer,0,uint32_t(sizeof(Triangle)),
        D3DLOCK_DISCARD,static_cast<IUnknown*>(vb24.p),
        reinterpret_cast<const uint8_t*>(Triangle)},
      {848u,ldb_c62::VertexBuffer,0,uint32_t(sizeof(Triangle)),
        D3DLOCK_DISCARD,static_cast<IUnknown*>(bigVB.p),
        reinterpret_cast<const uint8_t*>(Triangle)}
    }};
    // An unsupported trailing operation must reject the WHOLE batch
    // without executing any of its valid first five DISCARDs.
    auto bad=mixed;
    bad.back().offset=UINT32_MAX;
    std::array<ldb_c62::Result,ldb_c62::MaxUpdates> mixedResults{};
    uint32_t mixedExecuted=999;
    require(receiver->submit(d.p,300,bad.data(),uint32_t(bad.size()),
            mixedResults.data(),uint32_t(mixedResults.size()),
            &mixedExecuted)==ldb_c62::Status::Unsupported && mixedExecuted==0,
            "S3 malformed trailing mixed-size DISCARD should reject all");
    ldb_s3_bins::Snapshot afterBad{};
    require(readBins(&afterBad,sizeof(afterBad))==1,
            "S3 mixed invalid no-write bin readout unavailable");
    for(unsigned i=0;i<8;++i) {
      require(afterBad.discard_calls[i]==mixedStart.discard_calls[i] &&
              afterBad.discard_resource_bytes[i]==mixedStart.discard_resource_bytes[i] &&
              afterBad.attributed_fence_wait_calls[i]==mixedStart.attributed_fence_wait_calls[i] &&
              afterBad.attributed_fence_wait_qpc[i]==mixedStart.attributed_fence_wait_qpc[i],
              "S3 mixed-size malformed batch changed actual DXVK bin counters");
    }
    mixedExecuted=999;
    const auto mixedStatus=receiver->submit(
       d.p,300,mixed.data(),uint32_t(mixed.size()),
       mixedResults.data(),uint32_t(mixedResults.size()),&mixedExecuted);
    require(mixedStatus==ldb_c62::Status::Ok &&
            mixedExecuted==mixed.size(),
            "S3 mixed-size v5 six ordered DISCARDs did not execute exactly once");
    for(unsigned i=0;i<mixedExecuted;++i)
      require(mixedResults[i].id==mixed[i].id &&
              SUCCEEDED(static_cast<HRESULT>(mixedResults[i].hresult)),
              "S3 mixed-size original source UID/HRESULT parity failed");
    for(IDirect3DVertexBuffer9* vb:{vb8.p,vb24.p,bigVB.p}){
      draw(d.p,vb,bigIB.p);
      require(pixels(d.p,rt.p,sys.p)==lastReference,
              "S3 mixed-size real D3D9 triangle full pixels changed");
    }
    ldb_s3_bins::Snapshot mixedEnd{};
    ldb_s3_throttle::Snapshot mixedThrottleEnd{};
    require(readBins(&mixedEnd,sizeof(mixedEnd))==1 &&
            readThrottle(&mixedThrottleEnd,sizeof(mixedThrottleEnd))==1,
            "S3 genuine mixed-size original fence end counters unavailable");
    const uint64_t mixedOriginalFences=
        mixedThrottleEnd.fence_wait_calls-mixedThrottleStart.fence_wait_calls;
    const uint64_t mixedOriginalQpc=
        mixedThrottleEnd.fence_wait_qpc-mixedThrottleStart.fence_wait_qpc;
    uint64_t attributedFences=0,attributedQpc=0;
    constexpr uint64_t MiB=1024ull*1024ull;
    const uint64_t expectedBytes[8]={0,0,0,0,16*MiB,0,48*MiB,96*MiB};
    const uint64_t expectedCalls[8]={0,0,0,0,2,0,2,2};
    for(unsigned i=0;i<8;++i) {
      const uint64_t calls=mixedEnd.discard_calls[i]-mixedStart.discard_calls[i];
      const uint64_t bytes=mixedEnd.discard_resource_bytes[i]-
                           mixedStart.discard_resource_bytes[i];
      const uint64_t waits=mixedEnd.attributed_fence_wait_calls[i]-
                           mixedStart.attributed_fence_wait_calls[i];
      const uint64_t qpc=mixedEnd.attributed_fence_wait_qpc[i]-
                         mixedStart.attributed_fence_wait_qpc[i];
      if(observed) {
        require(calls==expectedCalls[i] && bytes==expectedBytes[i],
                "S3 mixed-size actual original resource histogram mixed bins");
      } else {
        require(calls==0 && bytes==0 && waits==0 && qpc==0,
                "S3 mixed-size default-OFF bin counters not zero");
      }
      require(waits<=mixedOriginalFences,
              "S3 mixed-size original fence calls over-attributed");
      attributedFences+=waits;attributedQpc+=qpc;
    }
    if(observed) {
      require(mixedThrottleEnd.discard_calls-mixedThrottleStart.discard_calls==6 &&
              mixedThrottleEnd.discard_buffer_bytes-
                mixedThrottleStart.discard_buffer_bytes==160ull*MiB &&
              attributedFences==mixedOriginalFences &&
              attributedQpc==mixedOriginalQpc,
              "S3 mixed-size original-DXVK fence wait conservation failed");
    } else {
      require(mixedThrottleEnd.discard_calls==0 &&
              mixedThrottleEnd.fence_wait_calls==0 &&
              attributedFences==0 && attributedQpc==0,
              "S3 mixed-size probe default-OFF must not count");
    }
    const auto bc4=mixedEnd.attributed_fence_wait_calls[4]-
                   mixedStart.attributed_fence_wait_calls[4];
    const auto bc6=mixedEnd.attributed_fence_wait_calls[6]-
                   mixedStart.attributed_fence_wait_calls[6];
    const auto bc7=mixedEnd.attributed_fence_wait_calls[7]-
                   mixedStart.attributed_fence_wait_calls[7];
    std::printf("S3_REAL_DXVK_MIXED_BIN_RECEIPT enabled=%u writes=%u "
        "bin4_calls=%u bin6_calls=%u bin7_calls=%u "
        "bin4_bytes=%llu bin6_bytes=%llu bin7_bytes=%llu "
        "bin4_fence=%llu bin6_fence=%llu bin7_fence=%llu "
        "original_fence=%llu attributed_fence=%llu "
        "original_qpc=%llu attributed_qpc=%llu\n",
        observed?1u:0u,static_cast<unsigned>(mixed.size()),
        unsigned(mixedEnd.discard_calls[4]-mixedStart.discard_calls[4]),
        unsigned(mixedEnd.discard_calls[6]-mixedStart.discard_calls[6]),
        unsigned(mixedEnd.discard_calls[7]-mixedStart.discard_calls[7]),
        static_cast<unsigned long long>(
            mixedEnd.discard_resource_bytes[4]-mixedStart.discard_resource_bytes[4]),
        static_cast<unsigned long long>(
            mixedEnd.discard_resource_bytes[6]-mixedStart.discard_resource_bytes[6]),
        static_cast<unsigned long long>(
            mixedEnd.discard_resource_bytes[7]-mixedStart.discard_resource_bytes[7]),
        static_cast<unsigned long long>(bc4),
        static_cast<unsigned long long>(bc6),
        static_cast<unsigned long long>(bc7),
        static_cast<unsigned long long>(mixedOriginalFences),
        static_cast<unsigned long long>(attributedFences),
        static_cast<unsigned long long>(mixedOriginalQpc),
        static_cast<unsigned long long>(attributedQpc));
    std::puts("S3_REAL_DXVK_INTERLEAVED_SIZE_MULTI_OBJECT_V5_FULL_PIXEL_PASS");
    std::puts("S3_REAL_DXVK_BIN_HISTOGRAM_PIXEL_AND_FENCE_ATTRIBUTION_PASS");
    std::puts("S3_REAL_DXVK_DISCARD_SIZE_SWEEP_PIXEL_AND_COUNTERS_PASS");
    std::puts("S3_REAL_DXVK_MULTITHREADED_SINGLE_LOCK_BUFFER_UPLOAD_PASS");
    std::puts("S3_REAL_DXVK_BUFFER_UPLOAD_BATCH_FOUR_LIFECYCLES_PASS");
  }
  DestroyWindow(win);
}
}
int wmain(int argc,wchar_t** argv){
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try{
    require(argc==3,"S3 sweep requires customized DXVK DLL and buffer capacity MiB");
    const int mib=_wtoi(argv[2]);
    require(mib==1||mib==4||mib==8||mib==16||mib==24||mib==32||mib==48,
            "S3 sweep only permits pinned 1,4,8,16,24,32,48 MiB sizes");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
       LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(dll!=nullptr,"C62 custom DXVK LoadLibrary failed");
    run(dll,static_cast<UINT>(mib));
    FreeLibrary(dll);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"S3_REAL_DXVK_BUFFER_BATCH_FAIL %s win32=%lu\n",
                 e.what(),GetLastError());
    return 1;
  }
}

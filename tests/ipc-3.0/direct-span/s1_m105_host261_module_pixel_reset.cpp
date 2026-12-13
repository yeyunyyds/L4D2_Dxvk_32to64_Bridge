// SPDX-License-Identifier: MIT
// Real independent official-DXVK261 Vulkan raster test of original M100 304B.
// Tests observable VB/IB/nonnull UV texture, VS/PS floats, Draw, full pixels,
// typed S3 x64 pin adapter, entire tail bad and stale resource fail-closed.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <initguid.h>
#include <d3d9.h>
#include <d3dcompiler.h>
#include <array>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include <fstream>
#include <stdexcept>
#include <vector>
#include "m103_dxvk_receiver.h"
#include "m105_dxvk_uid_v2.h"
#include "m105_host_dxvk_v2_adapter.h"
#include "m105_m102_registry_adapter.h"
#include "m105_win32_shared_state.h"
#include "m102_registry.h"
#include "m102_verified_device.h"
#include "m102_d3d9_attestation.h"
#include "m102_m105_verified_adapter.h"
#include "m105_host_original_queue_dxvk_dispatch.h"
#include "m105_original_s3_device_binding.h"
#include "m105_p0_present_surface_probe.h"
#include <cwchar>
namespace {
void require(bool v,const char* msg){if(!v)throw std::runtime_error(msg);}
void checked(HRESULT h,const char* msg){if(FAILED(h))throw std::runtime_error(msg);}
template<class T> struct Com {
  T* p=nullptr;T** out(){return &p;}T* operator->()const{return p;}
  ~Com(){if(p)p->Release();}
  Com(const Com&)=delete;Com&operator=(const Com&)=delete;Com()=default;
};
struct Vertex {float pos[4];float color[4];};
constexpr uint32_t Side=128;
constexpr D3DCOLOR Background=0xff020406;
constexpr Vertex Vertices[]={
  {{-.85f,-.85f,.5f,1.f},{.9f,.8f,.8f,1.f}},
  {{-.10f, .85f,.5f,1.f},{.8f,1.f,.8f,1.f}},
  {{ .85f,-.85f,.5f,1.f},{.8f,.8f,1.f,1.f}}
};
constexpr uint16_t Indices[]={0,1,2};
constexpr char VS[]=
  "struct In{float4 p:POSITION0;float4 c:COLOR0;};"
  "struct Out{float4 p:POSITION0;float4 c:COLOR0;float2 uv:TEXCOORD0;};"
  "float4 v:register(c3);"
  "Out main(In i){Out o;o.p=i.p+float4(v.xy*.02,0,0);"
  "o.c=i.c;o.uv=float2((i.p.x+1)*.5,(1-i.p.y)*.5);return o;}";
constexpr char PS[]=
  "sampler2D tx:register(s0);float4 tint:register(c5);"
  "float4 main(float4 c:COLOR0,float2 uv:TEXCOORD0):COLOR0"
  "{return tex2D(tx,uv)*c*tint;}";
using Compiler=decltype(&D3DCompile);
std::vector<uint8_t> readGolden(const wchar_t* path){
  FILE* f=nullptr;require(_wfopen_s(&f,path,L"rb")==0 && f,"open original 304B golden");
  std::vector<uint8_t> out;
  uint8_t buffer[512]{};
  size_t n=std::fread(buffer,1,sizeof(buffer),f);
  std::fclose(f);
  out.assign(buffer,buffer+n);
  require(out.size()==304,"M100 exact golden length drift");
  return out;
}
void upload(IDirect3DVertexBuffer9* vb){
  void* raw=nullptr;checked(vb->Lock(0,0,&raw,0),"vb Lock");
  std::memcpy(raw,Vertices,sizeof(Vertices));checked(vb->Unlock(),"vb Unlock");
}
void upload(IDirect3DIndexBuffer9* ib){
  void* raw=nullptr;checked(ib->Lock(0,0,&raw,0),"ib Lock");
  std::memcpy(raw,Indices,sizeof(Indices));checked(ib->Unlock(),"ib Unlock");
}
void upload(IDirect3DTexture9* tex,bool other){
  D3DLOCKED_RECT locked{};
  checked(tex->LockRect(0,&locked,nullptr,D3DLOCK_DISCARD),"tex LockRect");
  for(int y=0;y<2;++y){
    auto* pixels=reinterpret_cast<uint32_t*>(
          static_cast<uint8_t*>(locked.pBits)+locked.Pitch*y);
    for(int x=0;x<2;++x)
      pixels[x]=other?(((x+y)&1)?0xff17d05au:0xffd02b70u):
                      (((x+y)&1)?0xff3270ddu:0xffdd4832u);
  }
  checked(tex->UnlockRect(0),"tex UnlockRect");
}
std::vector<uint32_t> pixels(IDirect3DDevice9* dev,IDirect3DSurface9* rt,
                              IDirect3DSurface9* memory){
  checked(dev->GetRenderTargetData(rt,memory),"GetRenderTargetData");
  D3DLOCKED_RECT row{};checked(memory->LockRect(&row,nullptr,D3DLOCK_READONLY),
                              "RT Lock");
  std::vector<uint32_t> pix(Side*Side);
  for(unsigned y=0;y<Side;++y)
    std::memcpy(pix.data()+y*Side,
       static_cast<const uint8_t*>(row.pBits)+row.Pitch*y,Side*4);
  checked(memory->UnlockRect(),"RT Unlock");
  return pix;
}
void compile(Compiler fn,const char* source,const char* shader,
             Com<ID3DBlob>& output){
  Com<ID3DBlob> err;
  HRESULT hr=fn(source,std::strlen(source),"m103-public-test",
      nullptr,nullptr,"main",shader,D3DCOMPILE_OPTIMIZATION_LEVEL3,
      0,output.out(),err.out());
  if(FAILED(hr)&&err.p)
    std::fprintf(stderr,"M103_HLSL_ERROR %.*s\n",
       static_cast<int>(err->GetBufferSize()),
       static_cast<const char*>(err->GetBufferPointer()));
  checked(hr,"M103 real HLSL");
}
// The original S3 M102 *compiled* registry is used, not the S1 fake map.
// The x64 native COM objects are held until the synchronous DXVK receiver
// relinquishes its Pins; GPU refs remain owned by DXVK D3D9 itself.
void s3AddRef(void* p) noexcept { static_cast<IUnknown*>(p)->AddRef(); }
void s3Release(void* p) noexcept { static_cast<IUnknown*>(p)->Release(); }
struct Registered {
  ldb_m100::ResourceToken token;
  IUnknown* object;
};
struct RegistryState {
  std::array<Registered,3> entries{};
  ldb_m102::Registry table{2,ldb_m102::Refs{s3AddRef,s3Release}};
  std::array<ldb_m102::Pin,ldb_m100::MaxRecords> activePins{};
  std::array<IUnknown*,ldb_m100::MaxRecords> returned{};
  uint32_t resolves=0,releases=0,rejects=0,issued=0;
  uint32_t checkedUids=0,rejectedUids=0;
  bool ab=false;
  uint64_t abSeq=0;
  uint32_t abUid=0;
};
bool __cdecl resolve(void* context,const ldb_m100::ResourceToken* token,
                     IDirect3DDevice9*,IUnknown** out) {
  auto& s=*static_cast<RegistryState*>(context);
  if(!out || !token)return false;
  *out=nullptr;
  if(s.issued>=s.activePins.size())return false;
  const uint32_t at=s.issued++;
  if(s.table.acquire(*token,s.activePins[at])!=ldb_m102::Status::Ok) {
    ++s.rejects;return false;
  }
  auto* resource=static_cast<IUnknown*>(s.activePins[at].get());
  if(!resource){s.activePins[at].release();++s.rejects;return false;}
  resource->AddRef();s.returned[at]=resource;
  *out=resource;++s.resolves;return true;
}
void __cdecl release(void* context,IUnknown* ref) {
  auto& s=*static_cast<RegistryState*>(context);
  require(ref!=nullptr,"M105 M102 release null");
  for(uint32_t i=0;i<s.issued;++i) {
    if(s.returned[i]!=ref)continue;
    s.returned[i]=nullptr;
    s.activePins[i].release();
    ref->Release();
    ++s.releases;
    return;
  }
  require(false,"M105 M102 unmatched native COM release");
}
bool __cdecl originalUidAuthority(void* context,uint64_t ordinal,uint32_t uid) {
  auto& state=*static_cast<RegistryState*>(context);
  ++state.checkedUids;
  const bool ok=state.ab ?
        (ordinal>=state.abSeq && ordinal<state.abSeq+6 &&
         uid==state.abUid+uint32_t(ordinal-state.abSeq)) :
        (ordinal>=1000 && ordinal<1006 &&
         uid==500u+uint32_t(ordinal-1000));
  if(!ok)++state.rejectedUids;
  return ok;
}
bool originalHostUid(void* ctx,const ldb_m105::DeviceKey& device,
                     uint64_t ordinal,uint32_t uid) {
  auto& st=*static_cast<RegistryState*>(ctx);
  return device.sessionNonce==0xa1a2a3a4a5a6a7a8ULL &&
    device.streamId==1 &&
    (device.deviceEpoch==2||(st.ab&&device.deviceEpoch==3)) &&
    device.hostDeviceId==0xaabbccddULL &&
    originalUidAuthority(ctx,ordinal,uid);
}
struct OriginalAck {
  uint32_t notifications=0;
  ldb_m100::Delivery last=ldb_m100::Delivery::StaleLease;
};
void notifyOriginal(void* ctx,const ldb_m105::OriginalPscsGrant&,
                    ldb_m100::Delivery result) {
  auto* ack=static_cast<OriginalAck*>(ctx);
  ++ack->notifications;ack->last=result;
}
void run(HMODULE module,const wchar_t* expectedModulePath,std::vector<uint8_t> packet) {
  // This is the ORIGINAL Host checked-S3 module/device identity gate from M.
  // A working QueryV2 export in another DLL is not a valid Host binding.
  wchar_t installed[MAX_PATH]{},requested[MAX_PATH]{};
  const DWORD installedLen=GetModuleFileNameW(module,installed,MAX_PATH);
  const DWORD expectedLen=GetFullPathNameW(expectedModulePath,MAX_PATH,
                                         requested,nullptr);
  require(installedLen>0&&installedLen<MAX_PATH&&expectedLen>0&&
          expectedLen<MAX_PATH&&_wcsicmp(installed,requested)==0,
          "S1 Host DXVK261 loaded DLL path does not match chosen actual DLL");
  auto ownerOf=[](FARPROC proc) {
    HMODULE actual=nullptr;
    require(proc && GetModuleHandleExW(
       GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
       GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
       reinterpret_cast<LPCWSTR>(proc),&actual)!=FALSE && actual,
       "S1 Win64 export address not backed by loaded module");
    return actual;
  };
  const HMODULE foreign=GetModuleHandleW(L"kernel32.dll");
  require(foreign && foreign!=module,
          "S1 wrong foreign module negative control unavailable");
  using namespace ldb_m100;
  auto* query=reinterpret_cast<ldb_m105uid::QueryV2>(
     GetProcAddress(module,"LdbDxvkM105QueryDirectSpanReceiverV2"));
  require(query!=nullptr,"M105 real DXVK x64 UID-protected export absent");
  require(ownerOf(reinterpret_cast<FARPROC>(query))==module,
          "M105 Public V2 function was forwarded from another DLL");
  const auto* recv=query(ldb_m105uid::NativeAbi,ldb_m105uid::Fingerprint);
  require(ldb_m105uid::compatible(recv),"M105 UID receiver v2 ABI drift");
  require(query(1,ldb_m105uid::Fingerprint)==nullptr,
          "M105 private V1 fallback must never satisfy UID proof");
  require(query(ldb_m105uid::NativeAbi,0)==nullptr,"M105 wrong source accepted");
  auto* factory=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
     GetProcAddress(module,"Direct3DCreate9"));
  require(factory!=nullptr,"DXVK factory absent");
  require(ownerOf(reinterpret_cast<FARPROC>(factory))==module,
          "S1 DXVK factory export is not owned by the exact UID-V2 DLL");
  HMODULE d3dCompiler=LoadLibraryW(L"d3dcompiler_47.dll");
  require(d3dCompiler!=nullptr,"d3dcompiler_47.dll absent");
  Compiler compiler=reinterpret_cast<Compiler>(
     GetProcAddress(d3dCompiler,"D3DCompile"));
  require(compiler!=nullptr,"D3DCompile absent");
  HWND window=CreateWindowW(L"STATIC",L"M103 official DXVK direct span",
     WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,nullptr,
     GetModuleHandleW(nullptr),nullptr);
  require(window!=nullptr,"fixture window");
  ShowWindow(window,SW_SHOW);
  {
    Com<ID3DBlob> vcode,pcode;
    compile(compiler,VS,"vs_3_0",vcode);
    compile(compiler,PS,"ps_3_0",pcode);
    Com<IDirect3D9> api;
    api.p=factory(D3D_SDK_VERSION);require(api.p!=nullptr,"actual DXVK D3D9");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.hDeviceWindow=window;pp.BackBufferWidth=Side;
    pp.BackBufferHeight=Side;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> d;
    checked(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,window,
      D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,d.out()),"real DXVK CreateDevice");
    require(ldb_m105_s3::actualDxvkModuleOwnsHostDevice(d.p,module),
            "M105 S3 production canonical Host device vtable not from chosen DXVK");
    require(!ldb_m105_s3::actualDxvkModuleOwnsHostDevice(d.p,foreign),
            "S1 wrong DLL passed original Host COM module provenance negative");
    const IDirect3DDevice9* const exactHostIdentity=d.p;
    std::puts("S1_M105_HOST261_ACTUAL_MODULE_OWNERSHIP_PASS "
              "export_query=1 export_factory=1 canonical_device=1 "
              "wrong_module_refused=1 selected_dll_path=1");
    Com<IDirect3DSurface9> rt,readback;
    checked(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
      D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"RT create");
    checked(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
      D3DPOOL_SYSTEMMEM,readback.out(),nullptr),"readback create");
    checked(d->SetRenderTarget(0,rt.p),"bind RT");
    const D3DVERTEXELEMENT9 elements[]{
      {0,0,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_POSITION,0},
      {0,16,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_COLOR,0},
      D3DDECL_END()
    };
    Com<IDirect3DVertexDeclaration9> decl;
    checked(d->CreateVertexDeclaration(elements,decl.out()),"create decl");
    checked(d->SetVertexDeclaration(decl.p),"bind decl");
    Com<IDirect3DVertexBuffer9> vb;
    Com<IDirect3DIndexBuffer9> ib;
    Com<IDirect3DTexture9> tx,alternate;
    Com<IDirect3DVertexShader9> vs;
    Com<IDirect3DPixelShader9> ps;
    checked(d->CreateVertexBuffer(sizeof(Vertices),0,0,D3DPOOL_DEFAULT,
       vb.out(),nullptr),"VB create");
    checked(d->CreateIndexBuffer(sizeof(Indices),0,D3DFMT_INDEX16,
       D3DPOOL_DEFAULT,ib.out(),nullptr),"IB create");
    checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
       D3DPOOL_DEFAULT,tx.out(),nullptr),"texture create");
    checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
       D3DPOOL_DEFAULT,alternate.out(),nullptr),"alt texture create");
    checked(d->CreateVertexShader(reinterpret_cast<const DWORD*>(
       vcode->GetBufferPointer()),vs.out()),"VS create");
    checked(d->CreatePixelShader(reinterpret_cast<const DWORD*>(
       pcode->GetBufferPointer()),ps.out()),"PS create");
    upload(vb.p);upload(ib.p);upload(tx.p,false);upload(alternate.p,true);
    RegistryState state{};
    state.entries={{Registered{{7,3,2,uint16_t(Kind::VertexBuffer),0},vb.p},
                    Registered{{8,2,2,uint16_t(Kind::IndexBuffer),0},ib.p},
                    Registered{{9,5,2,uint16_t(Kind::Texture2D),0},tx.p}}};
    for(const auto& entry:state.entries)
      require(state.table.registerExact(entry.token,entry.object)==ldb_m102::Status::Ok,
              "M105 original S3 registry must accept actual native DXVK COM object");
    ldb_m105uid::RegistryV2 registry{};
    registry.resources=ldb_s1m103::Registry{
         sizeof(ldb_s1m103::Registry),0,&state,&resolve,&release};
    registry.orderedUidContext=&state;
    registry.verifyOriginalUid=&originalUidAuthority;
    BlockHeader expected{};std::memcpy(&expected,packet.data(),sizeof(expected));
    std::array<ldb_s1m103::RecordResult,64> results{};
    const float a[4]{1.f,2.f,3.f,4.f};
    const float b[4]{.5f,.25f,0.f,1.f};
    const float wrong[4]{0.f,0.f,0.f,1.f};
    checked(d->SetVertexShader(vs.p),"bind preexisting VS");
    checked(d->SetPixelShader(ps.p),"bind preexisting PS");
    checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"sampler min");
    checked(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),"sampler mag");
    checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"no cull");
    checked(d->SetRenderState(D3DRS_LIGHTING,FALSE),"lighting off");
    checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"depth off");
    checked(d->SetTexture(0,tx.p),"baseline tex");
    checked(d->SetStreamSource(0,vb.p,0,32),"baseline vb");
    checked(d->SetIndices(ib.p),"baseline ib");
    checked(d->SetVertexShaderConstantF(3,a,1),"baseline VS float");
    checked(d->SetPixelShaderConstantF(5,b,1),"baseline PS float");
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "baseline clear");
    checked(d->BeginScene(),"baseline begin");
    checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "baseline draw");
    checked(d->EndScene(),"baseline end");
    const auto original=pixels(d.p,rt.p,readback.p);
    uint32_t colored=0;
    for(uint32_t px:original)if(px!=Background)++colored;
    require(colored>500,"M103 baseline no real textured triangle");
    checked(d->SetVertexShaderConstantF(3,wrong,1),"reset VS state wrong");
    checked(d->SetPixelShaderConstantF(5,wrong,1),"reset PS state wrong");
    checked(d->SetTexture(0,nullptr),"unbind texture");
    checked(d->SetStreamSource(0,nullptr,0,0),"unbind VB");
    checked(d->SetIndices(nullptr),"unbind IB");
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "M103 clear");
    checked(d->BeginScene(),"M103 begin");
    uint32_t executed=0;
    auto status=recv->submit(d.p,packet.data(),uint32_t(packet.size()),
       &expected,4096,7,&registry,results.data(),64,&executed);
    require(status==Delivery::Accepted&&executed==6,"M103 real native apply");
    for(uint32_t i=0;i<6;++i)
      require(results[i].uid==500+i &&
           SUCCEEDED(HRESULT(results[i].hresult)),"M103 UID/HRESULT original parity");
    checked(d->EndScene(),"M103 end");
    const auto direct=pixels(d.p,rt.p,readback.p);
    if(direct!=original) {
      // This check runs BEFORE any checked S3 adapter is initialized.
      // A failed full-frame baseline is neither evidence of a S3 deadlock
      // nor a valid reason to loosen the pixel equality acceptance gate.
      uint32_t changes=0,expectedNonBg=0,actualNonBg=0;
      size_t first=original.size();
      for(size_t i=0;i<original.size();++i) {
        if(original[i]!=Background)++expectedNonBg;
        if(direct[i]!=Background)++actualNonBg;
        if(original[i]!=direct[i]) {
          ++changes;if(first==original.size())first=i;
        }
      }
      const uint32_t firstBaseline=first<original.size()?original[first]:0u;
      const uint32_t firstDirect=first<direct.size()?direct[first]:0u;
      float checkedVs[4]{},checkedPs[4]{};
      checked(d->GetVertexShaderConstantF(3,checkedVs,1),
              "S1 pre-S3 failure read VS constant");
      checked(d->GetPixelShaderConstantF(5,checkedPs,1),
              "S1 pre-S3 failure read PS constant");
      std::fprintf(stderr,
        "S1_M105_PUBLIC_V2_PRE_S3_RASTER_DIFF "
        "pixels=%u changed=%u first_pixel=%u expected_argb=%08x actual_argb=%08x "
        "baseline_non_bg=%u public_non_bg=%u "
        "vs_float_match=%d ps_float_match=%d "
        "m100_uid_accepted=1 executed=6 native_s3_checked_uninitialized=1\n",
        Side*Side,changes,unsigned(first),firstBaseline,firstDirect,
        expectedNonBg,actualNonBg,
        std::memcmp(checkedVs,a,sizeof(a))==0,
        std::memcmp(checkedPs,b,sizeof(b))==0);
    }
    require(direct==original,
       "M103 direct output vs ordinary full pixel mismatch (PRE-S3; see S1_M105_PUBLIC_V2_PRE_S3_RASTER_DIFF)");
    float vsRead[4]{},psRead[4]{};
    checked(d->GetVertexShaderConstantF(3,vsRead,1),"read applied VS float");
    checked(d->GetPixelShaderConstantF(5,psRead,1),"read applied PS float");
    require(std::memcmp(vsRead,a,sizeof(a))==0 &&
            std::memcmp(psRead,b,sizeof(b))==0,
            "M103 shader floating constants state mismatch");
    require(state.resolves==3&&state.releases==3,"M103 COM pin ref leak");
    // M105 actual Host block-level consumer -> S3 real persistent registry
    // -> one official261 DXVK v2 submit -> full pixel parity. Original PSCS
    // allocator/ordered queue remains fixture-supplied, not a game hook.
    const ldb_m105::DeviceKey realKey{
      expected.sessionNonce,expected.streamId,expected.deviceEpoch,
      0xaabbccddULL};
    ldb_m105::HostDxvkV2 host;
    require(host.bind(realKey,d.p,module),
            "M105 Host must bind the actual matching DXVK v2 export");
    ldb_m105::M102DeviceBinding binding{};
    binding.identity=realKey;binding.original=&state.table;
    binding.uidContext=&state;binding.originalUid=&originalHostUid;
    auto resourceApi=ldb_m105::m102ResourceApi(&binding);
    auto receiver=host.originalReceiver(resourceApi);
    std::vector<uint8_t> shared(4096,0);
    std::memcpy(shared.data(),packet.data(),packet.size());
    ldb_m100::SlotDescriptor slot{};
    slot.state=uint32_t(ldb_m100::SlotState::Published);
    slot.leaseGeneration=23;slot.offset=0;slot.capacityBytes=4096;
    slot.committedBytes=uint32_t(packet.size());
    slot.ownerBlockSequence=expected.blockSequence;
    ldb_m105::OriginalPscsGrant grant{};
    grant.device=realKey;grant.slotIndex=11;grant.leaseGeneration=23;
    grant.offset=0;grant.capacity=4096;grant.leaseId=expected.leaseId;
    grant.blockSequence=expected.blockSequence;
    grant.firstSequence=expected.firstSequence;
    grant.recordCount=expected.recordCount;
    grant.committedBytes=uint32_t(packet.size());
    ldb_m105::OriginalQueueHead q{};
    q.device=realKey;q.nextSequence=expected.firstSequence;
    q.nextBlockSequence=expected.blockSequence;
    q.isHeadOfOrderedQueue=true;q.previousControlCompleted=false;
    ldb_m105::Negotiated negotiated{};
    negotiated.wireAbi=ldb_m100::Abi;
    negotiated.clientCaps=negotiated.hostCaps=negotiated.receiverCaps=7;
    negotiated.sourceFingerprint=ldb_m105::CanonicalM100V1Fingerprint;
    negotiated.clientReady=negotiated.hostReady=negotiated.receiverReady=true;
    OriginalAck ack{};
    ldb_m105::OriginalCompletion completion{&ack,&notifyOriginal};
    auto deliver=[&] {
      return ldb_m105::deliverHead(
        shared.data(),shared.size(),slot,grant,q,negotiated,
        ldb_m105::CanonicalM100V1Fingerprint,receiver,completion,
        ldb_m105::Win32SharedSlotOps::acquire,
        ldb_m105::Win32SharedSlotOps::cas);
    };
    require(deliver()==Delivery::StaleLease && ack.notifications==0 &&
            slot.state==uint32_t(ldb_m100::SlotState::Published),
            "M105 original reply barrier bypassed");
    q.previousControlCompleted=true;
    checked(d->SetVertexShaderConstantF(3,wrong,1),"Host prestate wrong VS");
    checked(d->SetPixelShaderConstantF(5,wrong,1),"Host prestate wrong PS");
    checked(d->SetTexture(0,nullptr),"Host prestate unbind texture");
    checked(d->SetStreamSource(0,nullptr,0,0),"Host prestate unbind VB");
    checked(d->SetIndices(nullptr),"Host prestate unbind IB");
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"Host clear");
    checked(d->BeginScene(),"M105 real Host begin");
    const auto hostStatus=deliver();
    checked(d->EndScene(),"M105 real Host end");
    require(hostStatus==Delivery::Accepted && ack.notifications==1 &&
            ack.last==Delivery::Accepted &&
            slot.state==uint32_t(ldb_m100::SlotState::Completed) &&
            host.deliveredBlocks==1 && host.decodedRecords==6 &&
            host.lastExecuted==6,"M105 actual Host S3 DXVK v2 delivery");
    const auto hostPixels=pixels(d.p,rt.p,readback.p);
    require(hostPixels==original,
            "M105 true Host->S3->official261 DXVK complete pixel mismatch");
    const auto afterHostPins=state.table.counters();
    require(afterHostPins.outstandingPins==0 &&
            afterHostPins.pins>=3 &&
            afterHostPins.releases==afterHostPins.pins,
            "M105 Host x64 native S3 COM reference imbalance");
    require(deliver()==Delivery::StaleLease &&
            ack.notifications==1 && host.deliveredBlocks==1,
            "M105 duplicated original lease must never redraw/ack");
    std::puts("M105_HOST_LEASE_REAL_S3_DXVK261_UID_V2_FULL_PIXELS_PASS "
              "records=6 host_body_scans=0 host_snapshot=0 host_scalar_replay=0 "
              "consume=1 ack=1 duplicated=0");

    // P0 frozen-image 2/2: old Draw -> exactly ONE fresh original UID-V2
    // typed Draw -> repeatedly old Draw, all on the SAME Device9 + implicit
    // swapchain. Full backbuffer pixels MUST advance and each Present return.
    // This is native Vulkan/D3D9 backend continuity, NOT proof the game HWND
    // compositor displayed the image or that the game Client/Host progresses.
    {
      Com<IDirect3DSurface9> backBuffer;
      Com<IDirect3DSwapChain9> swapchain;
      checked(d->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,backBuffer.out()),
              "P0 same D3D9 device implicit swapchain backbuffer");
      checked(d->GetSwapChain(0,swapchain.out()),
              "P0 original D3D9 implicit swapchain");
      // Real same-device offscreen render target was used by the earlier
      // valid Public V2 static draw. A native Present can return S_OK
      // without ever showing THAT offscreen surface unless it is copied
      // to the chain; detect this important distinction without readback.
      const auto offscreen=ldb_m105_p0_surface::inspect(
           d.p,swapchain.p,window,d.p);
      require(offscreen.deviceSupplied&&offscreen.chainResolved&&
              offscreen.chainBelongsToDevice&&
              offscreen.authenticatedSessionDeviceSupplied&&
              offscreen.presentBelongsToAuthenticatedSession&&
              offscreen.presentParametersRead&&
              offscreen.creationParametersRead&&offscreen.backbufferRead&&
              offscreen.renderTargetRead&&offscreen.backbufferValidDimensions&&
              offscreen.renderTargetValidDimensions&&
              !offscreen.rtIsPresentBackbuffer&&
              offscreen.presentWindowAlive&&
              offscreen.presentWindowOwnProcess&&
              offscreen.presentWindowHasClientArea&&
              offscreen.presentWindowHasMonitor,
              "P0 real DXVK offscreen V2 RT vs implicit Presenter mismatch not detected");
      checked(d->SetRenderTarget(0,backBuffer.p),
              "P0 render real implicit swapchain instead of offscreen fixture RT");
      const auto onscreen=ldb_m105_p0_surface::inspect(
           d.p,swapchain.p,window,d.p);
      // A global Host M105 session can exist while a DIFFERENT D3D9 device
      // presents. Do not label that foreign Present as game-session progress.
      // The non-session D3D9 factory object is only compared as a pointer;
      // the expected pointer is NEVER dereferenced by inspect().
      const auto wrongSession=ldb_m105_p0_surface::inspect(
           d.p,swapchain.p,window,reinterpret_cast<IDirect3DDevice9*>(api.p));
      const auto sessionUnknown=ldb_m105_p0_surface::inspect(
           d.p,swapchain.p,window,nullptr);
      require(onscreen.chainBelongsToDevice&&
              onscreen.authenticatedSessionDeviceSupplied&&
              onscreen.presentBelongsToAuthenticatedSession&&
              wrongSession.authenticatedSessionDeviceSupplied&&
              !wrongSession.presentBelongsToAuthenticatedSession&&
              !sessionUnknown.authenticatedSessionDeviceSupplied&&
              !sessionUnknown.presentBelongsToAuthenticatedSession&&
              onscreen.rtIsPresentBackbuffer&&
              onscreen.surfaceDimensionsEqual&&
              onscreen.presentWindowAlive&&
              onscreen.presentWindowHasClientArea&&
              onscreen.backbufferWidth==Side&&
              onscreen.backbufferHeight==Side&&
              onscreen.explicitDestWindowOverride,
              "P0 same Device9 direct native presenter/window/backbuffer attestation failed");
      std::printf(
        "S1_M105_P0_PRESENT_TARGET_IDENTITY_PASS "
        "same_d3d9_device=1 swap_chain=1 "
        "authenticated_session_device=1 wrong_session_refused=1 "
        "unknown_session_not_inferred=1 "
        "offscreen_rt_detected=1 restored_implicit_backbuffer=1 "
        "live_dest_hwnd=1 client_area_nonzero=1 "
        "backbuffer_width=%u backbuffer_height=%u "
        "no_extra_present=1 no_gpu_readback=1 "
        "displayed_pixels_proven=0 game_process=0\n",
        onscreen.backbufferWidth,onscreen.backbufferHeight);
      const D3DVIEWPORT9 fullViewport{0,0,Side,Side,0.f,1.f};
      checked(d->SetViewport(&fullViewport),"P0 full swapchain viewport");
      checked(d->SetVertexDeclaration(decl.p),"P0 bind native declaration");
      checked(d->SetVertexShader(vs.p),"P0 bind real VS");
      checked(d->SetPixelShader(ps.p),"P0 bind real PS");
      checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),
              "P0 sampler MIN point");
      checked(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),
              "P0 sampler MAG point");
      checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"P0 cull off");
      checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"P0 Z off");
      checked(d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE),"P0 alpha off");
      // Never reuse an earlier accepted original UID, ordinal, lease, or
      // block sequence. The same old source callback checks a NEW six-UID
      // contiguous range; packet body is signed by the unchanged M100 FNV.
      auto singleV2=packet;
      auto singleHeader=expected;
      singleHeader.firstSequence=9000000ULL;
      singleHeader.blockSequence=expected.blockSequence+900000ULL;
      singleHeader.leaseId=expected.leaseId+900000ULL;
      const uint32_t freshUid=900000u;
      size_t recordOffset=sizeof(BlockHeader);
      for(uint32_t r=0;r<6;++r) {
        RecordHeader record{};
        std::memcpy(&record,singleV2.data()+recordOffset,sizeof(record));
        record.uid=freshUid+r;
        std::memcpy(singleV2.data()+recordOffset,&record,sizeof(record));
        recordOffset+=sizeof(record)+record.payloadBytes;
      }
      require(recordOffset==singleV2.size() &&
              singleV2.size()==304,
              "P0 single fresh typed Draw must keep original M100 wire shape");
      singleHeader.fnv1aPayload=fnv1a(
          singleV2.data()+sizeof(BlockHeader),
          uint32_t(singleV2.size()-sizeof(BlockHeader)));
      std::memcpy(singleV2.data(),&singleHeader,sizeof(singleHeader));
      std::array<std::vector<uint32_t>,2> nativeReference{};
      std::vector<uint32_t> previousFrame;
      uint64_t completedPresents=0,completedOldAfterV2=0;
      for(unsigned frame=0;frame<9;++frame) {
        // Existing fixture has no game message loop. Dispatch Win32 window
        // messages so the native swapchain is not artificially starved.
        MSG message{};
        while(PeekMessageW(&message,window,0,0,PM_REMOVE)){
          TranslateMessage(&message);DispatchMessageW(&message);
        }
        if(frame==3||frame==8) {
          const auto sampled=ldb_m105_p0_surface::inspect(
              d.p,swapchain.p,window,d.p);
          require(sampled.chainBelongsToDevice&&
                  sampled.presentBelongsToAuthenticatedSession&&
                  sampled.rtIsPresentBackbuffer&&
                  sampled.presentWindowAlive&&
                  sampled.presentWindowHasClientArea,
                  "P0 original V2/legacy changed real implicit Present RT or HWND identity");
        }
        const bool typed=frame==2;
        // Up to the first typed block keep the ordinary fully rebound
        // control. After it, deliberately DO NOT re-bind shader/declaration
        // or original VB/IB/float constants: production legacy Draw can reuse
        // the last V2 native D3D9 bindings. Frame 3 sends ZERO setters.
        const bool alternateTexture=frame<3?((frame&1u)!=0):
                                    (frame>=4 && (frame&1u)==0);
        if(frame<=2) {
          checked(d->SetVertexShader(vs.p),"P0 setup frame VS");
          checked(d->SetPixelShader(ps.p),"P0 setup frame PS");
          checked(d->SetVertexDeclaration(decl.p),
                  "P0 setup frame declaration");
        }
        checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
                "P0 clear implicit backbuffer");
        if(typed) {
          checked(d->SetVertexShaderConstantF(3,wrong,1),
                  "P0 poison pre V2 VS");
          checked(d->SetPixelShaderConstantF(5,wrong,1),
                  "P0 poison pre V2 PS");
          checked(d->SetStreamSource(0,nullptr,0,0),
                  "P0 unbind VB before one V2");
          checked(d->SetIndices(nullptr),"P0 unbind IB before one V2");
          checked(d->SetTexture(0,nullptr),"P0 unbind texture before one V2");
        }else if(frame<2) {
          checked(d->SetVertexShaderConstantF(3,a,1),"P0 native VS float");
          checked(d->SetPixelShaderConstantF(5,b,1),"P0 native PS float");
          checked(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),
                  "P0 legacy stream");
          checked(d->SetIndices(ib.p),"P0 legacy index");
          checked(d->SetTexture(0,alternateTexture?alternate.p:tx.p),
                  "P0 legacy texture");
        }else if(frame>=4) {
          // One Texture Set is the *only* state mutation in these post-V2
          // native frames: VB/IB/VS/PS/constant state must survive V2.
          checked(d->SetTexture(0,alternateTexture?alternate.p:tx.p),
                  "P0 post V2 legacy single texture setter");
        } // frame 3: NO Set* call whatsoever; first Draw after V2.
        checked(d->BeginScene(),"P0 real swapchain BeginScene");
        if(typed) {
          state.ab=true;state.abSeq=singleHeader.firstSequence;
          state.abUid=freshUid;
          const auto delivery=ldb_m105::HostDxvkV2::consume(
              &host,realKey,singleV2.data(),uint32_t(singleV2.size()),
              singleHeader,resourceApi);
          state.ab=false;
          require(delivery==Delivery::Accepted && host.lastExecuted==6,
                  "P0 single new original UID-V2 block failed during swapchain");
        }else{
          checked(d->DrawIndexedPrimitive(
              D3DPT_TRIANGLELIST,0,0,3,0,1),
              "P0 actual legacy Draw failed after original V2");
          if(frame>2)++completedOldAfterV2;
        }
        checked(d->EndScene(),"P0 real swapchain EndScene");
        const auto current=pixels(d.p,backBuffer.p,readback.p);
        uint32_t coloredPixels=0,difference=0;
        for(size_t i=0;i<current.size();++i){
          if(current[i]!=Background)++coloredPixels;
          if(!previousFrame.empty()&&current[i]!=previousFrame[i])
             ++difference;
        }
        require(coloredPixels>500,
                "P0 real swapchain frame rendered without colored geometry");
        if(frame<2)
          nativeReference[alternateTexture?1:0]=current;
        else require(current==nativeReference[alternateTexture?1:0],
                "P0 single V2 changed subsequent legacy real backbuffer pixels");
        if(frame==3)
          require(difference==0,
                  "P0 immediate zero-setter legacy Draw differed after V2");
        else if(frame>0)
          require(difference>500,
                  "P0 implicit swapchain unexpected unchanged texture frames");
        const uint32_t hash=fnv1a(
            reinterpret_cast<const uint8_t*>(current.data()),
            uint32_t(current.size()*sizeof(uint32_t)));
        LARGE_INTEGER begin{},end{},frequency{};
        require(QueryPerformanceFrequency(&frequency)&&frequency.QuadPart>0,
                "P0 native Present QPC unavailable");
        QueryPerformanceCounter(&begin);
        const HRESULT presentResult=(frame&1u)?
            swapchain->Present(nullptr,nullptr,nullptr,nullptr,0):
            d->Present(nullptr,nullptr,nullptr,nullptr);
        QueryPerformanceCounter(&end);
        require(presentResult==D3D_OK,
                "P0 real DXVK261 implicit swapchain Present did not return D3D_OK");
        ++completedPresents;
        std::printf(
           "S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN "
           "frame=%u route=%s bind_policy=%s v2_blocks=%u completed_presents=%llu "
           "backbuffer_fnv=%08x changed_pixels=%u colored=%u "
           "present_hr=%08lx present_qpc_us=%.3f "
           "displayed_pixels_proven=0 game_process=0\n",
           frame,typed?"single_v2":"legacy",
           typed?"v2_setup":frame<2?"full_legacy":frame==3?"no_setter":"texture_only",
           typed?1u:0u,static_cast<unsigned long long>(completedPresents),
           hash,difference,coloredPixels,
           static_cast<unsigned long>(presentResult),
           double(end.QuadPart-begin.QuadPart)*1.e6/
              double(frequency.QuadPart));
        previousFrame=current;
      }
      require(completedPresents==9&&completedOldAfterV2==6&&
              state.table.counters().outstandingPins==0,
              "P0 native old->single V2->six old frames or COM Pin drain failed");
      std::puts("S1_M105_P0_NATIVE_V2_TO_LEGACY_NO_REBIND_PASS "
                "frames=9 pre_legacy=2 unique_v2=1 post_legacy=6 "
                "first_legacy_zero_setters=1 later_legacy_texture_only=5 "
                "same_d3d9_device=1 device_present_return=1 "
                "swapchain_present_return=1 observed_unchanged_frame3=1 "
                "observed_alternating_after4=1 "
                "displayed_pixels_proven=0 game_process=0");
      checked(d->SetRenderTarget(0,rt.p),
              "P0 restore original offscreen render target");
      checked(d->SetViewport(&fullViewport),"P0 restore fixture viewport");
    }

    // New S3 opt-in verified ResourceApi: QI/GetDevice/canonical IUnknown
    // check happens ONCE at Host resource registration, not per Draw.
    const auto checkedIdentity=ldb_m102::fromM105(realKey);
    ldb_m102::VerifiedDeviceRegistry attested(
        checkedIdentity,ldb_m102::Refs{s3AddRef,s3Release});
    ldb_m102::D3D9StaticIdentityContext attestation{checkedIdentity,d.p};
    ldb_m102::M105VerifiedBinding verifiedBinding{};
    verifiedBinding.identity=realKey;
    verifiedBinding.verified=&attested;
    verifiedBinding.staticVerifier=&ldb_m102::verifyD3D9StaticIdentity;
    verifiedBinding.staticContext=&attestation;
    verifiedBinding.originalUid=&originalHostUid;
    verifiedBinding.uidContext=&state;
    auto verifiedApi=ldb_m102::m105VerifiedResourceApi(&verifiedBinding);
    for(const auto& entry:state.entries)
      require(verifiedApi.onRegister(verifiedApi.context,realKey,
                                   entry.token,entry.object),
              "M105 S3 genuine COM register attestation rejected");
    const auto proof=attested.counters();
    require(proof.registrationChecks==3 && proof.registrationFailures==0,
            "M105 S3 real COM registration count must be three");
    // Two independent negative identity proofs: wrong Host device, and a
    // real VB object lying about its exact kind. Neither enters the registry.
    auto foreignKey=realKey;foreignKey.hostDeviceId+=1;
    require(!verifiedApi.onRegister(verifiedApi.context,foreignKey,
                                  state.entries[0].token,state.entries[0].object),
            "M105 S3 wrong actual Host device accepted");
    auto badKind=state.entries[0].token;
    badKind.slot=17;badKind.kind=uint16_t(Kind::Texture2D);
    require(!verifiedApi.onRegister(verifiedApi.context,realKey,badKind,
                                   state.entries[0].object),
            "M105 S3 actual VB incorrectly attested as real Texture2D");
    ldb_m105::HostDxvkV2 verifiedHost{};
    require(verifiedHost.bind(realKey,d.p,module),
            "M105 S3 checked Host could not bind genuine DXVK UID-V2 export");
    auto verifiedReceiver=verifiedHost.originalReceiver(verifiedApi);
    ldb_m100::SlotDescriptor verifiedSlot{};
    verifiedSlot.state=uint32_t(ldb_m100::SlotState::Published);
    verifiedSlot.leaseGeneration=24;verifiedSlot.offset=0;
    verifiedSlot.capacityBytes=4096;
    verifiedSlot.committedBytes=uint32_t(packet.size());
    verifiedSlot.ownerBlockSequence=expected.blockSequence;
    auto verifiedGrant=grant;verifiedGrant.slotIndex=12;
    verifiedGrant.leaseGeneration=24;
    OriginalAck verifiedAck{};
    ldb_m105::OriginalCompletion verifiedCompletion{
        &verifiedAck,&notifyOriginal};
    auto verifiedDeliver=[&](const ldb_m105::Receiver& r,
                             ldb_m100::SlotDescriptor& slot,
                             const ldb_m105::OriginalPscsGrant& g,
                             OriginalAck& ack) {
      return ldb_m105::deliverHead(
         shared.data(),shared.size(),slot,g,q,negotiated,
         ldb_m105::CanonicalM100V1Fingerprint,r,
         ldb_m105::OriginalCompletion{&ack,&notifyOriginal},
         ldb_m105::Win32SharedSlotOps::acquire,
         ldb_m105::Win32SharedSlotOps::cas);
    };
    checked(d->SetVertexShaderConstantF(3,wrong,1),
            "M105 S3 checked wrong VS state");
    checked(d->SetPixelShaderConstantF(5,wrong,1),
            "M105 S3 checked wrong PS state");
    checked(d->SetTexture(0,nullptr),"M105 checked unbind real Texture");
    checked(d->SetStreamSource(0,nullptr,0,0),"M105 checked unbind real VB");
    checked(d->SetIndices(nullptr),"M105 checked unbind real IB");
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "M105 checked clear");
    checked(d->BeginScene(),"M105 S3 checked BeginScene");
    const auto verifiedStatus=verifiedDeliver(
          verifiedReceiver,verifiedSlot,verifiedGrant,verifiedAck);
    checked(d->EndScene(),"M105 S3 checked EndScene");
    require(verifiedStatus==Delivery::Accepted &&
            verifiedAck.notifications==1 &&
            verifiedAck.last==Delivery::Accepted &&
            verifiedSlot.state==uint32_t(SlotState::Completed) &&
            verifiedHost.deliveredBlocks==1 &&
            verifiedHost.decodedRecords==6 &&
            verifiedHost.lastExecuted==6 &&
            verifiedBinding.quiescent(),
            "M105 S3 checked adapter original Host UID-V2 delivery/Pin");
    require(pixels(d.p,rt.p,readback.p)==original,
            "M105 S3 checked adapter actual DXVK261 whole pixel mismatch");
    const auto afterVerified=attested.registryCounters();
    require(afterVerified.pins==afterVerified.releases &&
            afterVerified.pins>=3 && afterVerified.outstandingPins==0,
            "M105 S3 checked real D3D9 COM references leaked");
    require(attested.counters().registrationChecks==4,
            "M105 S3 verified adapter repeated registration QI on Draw");
    require(verifiedDeliver(verifiedReceiver,verifiedSlot,
                            verifiedGrant,verifiedAck)==Delivery::StaleLease &&
            verifiedAck.notifications==1,
            "M105 S3 verified real Host duplicated original FIFO lease");
    // In the NEXT standalone lease, re-signed forged UID must be rejected
    // BEFORE any new S3 Pin or any public DXVK D3D9 Set/Draw.
    auto forgedVerified=packet;
    const uint32_t forgedOriginalUid=499;
    std::memcpy(forgedVerified.data()+sizeof(BlockHeader)+4,
                &forgedOriginalUid,4);
    const uint32_t signedForgery=fnv1a(forgedVerified.data()+80,224);
    std::memcpy(forgedVerified.data()+72,&signedForgery,4);
    std::memcpy(shared.data(),forgedVerified.data(),forgedVerified.size());
    ldb_m100::SlotDescriptor badVerifiedSlot{};
    badVerifiedSlot.state=uint32_t(SlotState::Published);
    badVerifiedSlot.leaseGeneration=25;badVerifiedSlot.offset=0;
    badVerifiedSlot.capacityBytes=4096;
    badVerifiedSlot.committedBytes=uint32_t(packet.size());
    badVerifiedSlot.ownerBlockSequence=expected.blockSequence;
    auto badVerifiedGrant=grant;
    badVerifiedGrant.slotIndex=13;badVerifiedGrant.leaseGeneration=25;
    OriginalAck forgedAck{};
    const auto preForgePins=attested.registryCounters().pins;
    const auto forgeryStatus=verifiedDeliver(verifiedReceiver,badVerifiedSlot,
                                            badVerifiedGrant,forgedAck);
    require(forgeryStatus==Delivery::PreflightRejectedNoEffects &&
            forgedAck.notifications==1 &&
            badVerifiedSlot.state==uint32_t(SlotState::Poisoned) &&
            attested.registryCounters().pins==preForgePins &&
            verifiedBinding.quiescent(),
            "M105 verified S3 checked route forged UID touched real resources");
    std::memcpy(shared.data(),packet.data(),packet.size());
    // Same original-UploadPool lease shape used by ACTUAL old Native+C53
    // x86 -> x64 process CI. This raster fixture supplies the prefix, not
    // a live game queue; Host only parses 64B + UID receipt, DXVK decodes.
    constexpr uint32_t OriginalPrefix=sizeof(
       ldb_m105_provenance::Envelope)+6u*4u;
    static_assert(OriginalPrefix==88,"original PSCS receipt size drift");
    std::vector<uint8_t> originalPool(OriginalPrefix+4096,0);
    std::array<uint32_t,6> originalUidEvidence{{500,501,502,503,504,505}};
    ldb_m105_provenance::Envelope origin{};
    origin.uidCount=6;
    origin.sessionNonce=expected.sessionNonce;
    origin.streamId=expected.streamId;
    origin.deviceEpoch=expected.deviceEpoch;
    origin.leaseId=expected.leaseId;
    origin.blockSequence=expected.blockSequence;
    origin.firstSequence=expected.firstSequence;
    origin.blockBytes=uint32_t(packet.size());
    require(ldb_m105_provenance::writePrefix(
              originalPool.data(),uint32_t(originalPool.size()),
              origin,originalUidEvidence.data()),
            "M105 real original receipt did not fit Pool grant");
    std::memcpy(originalPool.data()+OriginalPrefix,
                packet.data(),packet.size());
    ldb_m105_provenance::Borrowed originalLoan{};
    require(ldb_m105_provenance::borrow(
              originalPool.data(),OriginalPrefix+uint32_t(packet.size()),
              uint32_t(originalPool.size()),expected.sessionNonce,
              expected.streamId,expected.deviceEpoch,expected.leaseId,
              expected.blockSequence,originalLoan),
            "M105 original UploadPool physical loan not verified");
    checked(d->SetVertexShaderConstantF(3,wrong,1),
            "M105 original pool wrong VS");
    checked(d->SetPixelShaderConstantF(5,wrong,1),
            "M105 original pool wrong PS");
    checked(d->SetTexture(0,nullptr),"M105 original pool wrong texture");
    checked(d->SetStreamSource(0,nullptr,0,0),"M105 original pool wrong VB");
    checked(d->SetIndices(nullptr),"M105 original pool wrong IB");
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "M105 original pool clear");
    checked(d->BeginScene(),"M105 original physical loan BeginScene");
    const auto loanStatus=ldb_m105::submitOriginalBorrowedToRealDxvkV2(
          verifiedHost,realKey,originalLoan,verifiedApi,negotiated);
    checked(d->EndScene(),"M105 original physical loan EndScene");
    require(loanStatus==Delivery::Accepted &&
            verifiedHost.deliveredBlocks==2 &&
            verifiedHost.decodedRecords==12 &&
            verifiedBinding.quiescent(),
            "M105 original receipt->checked S3->actual DXVK V2 dispatch");
    require(pixels(d.p,rt.p,readback.p)==original,
            "M105 original receipt checked official261 whole pixel mismatch");
    // Forged original UID receipt must fail before a COM Pin, even with
    // otherwise identical checksum-valid M100 record bytes.
    const uint32_t falseOriginalUid=499u;
    std::memcpy(originalPool.data()+sizeof(origin),&falseOriginalUid,4);
    ldb_m105_provenance::Borrowed badOriginalLoan{};
    require(ldb_m105_provenance::borrow(
              originalPool.data(),OriginalPrefix+uint32_t(packet.size()),
              uint32_t(originalPool.size()),expected.sessionNonce,
              expected.streamId,expected.deviceEpoch,expected.leaseId,
              expected.blockSequence,badOriginalLoan),
            "M105 valid body bad UID original loan must structurally borrow");
    const auto originalLoanPins=attested.registryCounters().pins;
    const auto badReceiptResult=ldb_m105::submitOriginalBorrowedToRealDxvkV2(
           verifiedHost,realKey,badOriginalLoan,verifiedApi,negotiated);
    require(badReceiptResult==Delivery::PreflightRejectedNoEffects &&
            attested.registryCounters().pins==originalLoanPins &&
            verifiedBinding.quiescent(),
            "M105 original forged source UID touched S3/actual GPU");
    const auto wrongNegotiated=ldb_m105::Negotiated{};
    const auto wrongNegotiation=ldb_m105::submitOriginalBorrowedToRealDxvkV2(
           verifiedHost,realKey,originalLoan,verifiedApi,wrongNegotiated);
    require(wrongNegotiation==Delivery::PreflightRejectedNoEffects &&
            attested.registryCounters().pins==originalLoanPins,
            "M105 source capability mismatch must never enter DXVK");
    require(attested.counters().registrationChecks==4,
            "M105 original receipt path must not repeat GetDevice/QI");
    std::puts("M105_REAL_ORIGINAL_UPLOADPOOL_UID_CHECKED_S3_DXVK261_"
              "PIXELS_PASS original_lease=1 actual_pixel_match=1 "
              "physical_uid_receipt=1 no_host_opcode_scan=1 "
              "forged_source_uid_zero_pin=1");
    std::printf("M105_REAL_VERIFIED_S3_DXVK261_UID_V2_FULL_PIXELS_PASS "
       "colored=%u attestation=3 pin_balanced=1 uid_forgery_no_effect=1 "
       "host_opcode_body_scans=0\n",colored);

    // S1 new central dispatch: public M105 UID-V2 unchanged, S3 registry
    // is the ONLY independent variable on the exact same DXVK261 device.
    const ResourceToken alternateToken{19,1,2,uint16_t(Kind::Texture2D),0};
    const ResourceToken originalTexToken{20,1,2,uint16_t(Kind::Texture2D),0};
    for(const auto token:{alternateToken,originalTexToken}) {
      auto* native=token.slot==19?alternate.p:tx.p;
      require(resourceApi.onRegister(resourceApi.context,realKey,token,native) &&
              verifiedApi.onRegister(verifiedApi.context,realKey,token,native),
              "S1 identical actual texture registration to both S3 routes failed");
    }
    const auto registrations=attested.counters().registrationChecks;
    require(registrations==6,
            "S1 original 3 + wrong kind 1 + two real textures static QI count drift");
    LARGE_INTEGER freq{};
    require(QueryPerformanceFrequency(&freq) && freq.QuadPart>0,
            "S1 M102 pair QPC invalid");
    auto clock=[](){LARGE_INTEGER t{};QueryPerformanceCounter(&t);return t.QuadPart;};
    constexpr uint32_t N=128;
    for(unsigned churn=0;churn<2;++churn) {
      for(int pair=-1;pair<6;++pair) {
        struct Batch{std::array<uint8_t,304> bytes{};BlockHeader header{};uint32_t uid=0;};
        std::array<Batch,N> blocks{};
        for(uint32_t draw=0;draw<N;++draw) {
          auto& batch=blocks[draw];
          require(packet.size()==304,"S1 canonical M100 source 304B required");
          std::memcpy(batch.bytes.data(),packet.data(),304);
          batch.header=expected;
          const uint32_t serial=(churn*7u+uint32_t(pair+1))*N+draw;
          batch.header.firstSequence=1000ULL+uint64_t(serial)*6ULL;
          batch.header.blockSequence=expected.blockSequence+4000ULL+serial;
          batch.header.leaseId=expected.leaseId+4000ULL+serial;
          batch.uid=3000u+serial*6u;
          size_t offset=80;
          for(uint32_t i=0;i<6;++i){
            RecordHeader rec{};
            std::memcpy(&rec,batch.bytes.data()+offset,sizeof(rec));
            rec.uid=batch.uid+i;
            std::memcpy(batch.bytes.data()+offset,&rec,sizeof(rec));
            if(i==2 && churn) {
              const auto tok=(draw&1)?alternateToken:originalTexToken;
              std::memcpy(batch.bytes.data()+offset+sizeof(rec),
                          &tok,sizeof(tok));
            }
            offset+=sizeof(rec)+rec.payloadBytes;
          }
          require(offset==304,"S1 original M100 record layout changed");
          batch.header.fnv1aPayload=fnv1a(batch.bytes.data()+80,224);
          std::memcpy(batch.bytes.data(),&batch.header,sizeof(batch.header));
        }
        std::vector<uint32_t> expectedRaster;
        for(uint32_t order=0;order<2;++order) {
          const uint32_t variant=pair%2==0?order:1-order;
          auto& target=variant?verifiedHost:host;
          const auto& api=variant?verifiedApi:resourceApi;
          checked(d->SetVertexShader(vs.p),"S1 public V2 VS");
          checked(d->SetPixelShader(ps.p),"S1 public V2 PS");
          checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),
                  "S1 public V2 sampler point min");
          checked(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),
                  "S1 public V2 sampler point mag");
          checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
                  "S1 public V2 RT clear");
          checked(d->BeginScene(),"S1 public V2 BeginScene");
          const auto start=clock();
          for(const auto& batch:blocks) {
            state.ab=true;state.abSeq=batch.header.firstSequence;
            state.abUid=batch.uid;
            const auto status=ldb_m105::HostDxvkV2::consume(
                &target,realKey,batch.bytes.data(),uint32_t(batch.bytes.size()),
                batch.header,api);
            require(status==Delivery::Accepted&&target.lastExecuted==6,
                    "S1 same public V2 different S3 resource adapter refused");
          }
          const auto finish=clock();
          state.ab=false;
          checked(d->EndScene(),"S1 public V2 EndScene");
          auto result=pixels(d.p,rt.p,readback.p);
          require(result!=std::vector<uint32_t>(Side*Side,Background),
                  "S1 S3 real texture output was blank");
          if(expectedRaster.empty())expectedRaster=std::move(result);
          else require(result==expectedRaster,
                  "S1 different S3 adapters changed full actual DXVK pixels");
          const auto oldPins=state.table.counters();
          const auto checkedPins=attested.registryCounters();
          require(oldPins.outstandingPins==0&&oldPins.pins==oldPins.releases&&
                  checkedPins.outstandingPins==0&&checkedPins.pins==checkedPins.releases&&
                  verifiedBinding.quiescent()&&
                  attested.counters().registrationChecks==registrations,
                  "S1 S3 Pin unbalanced or repeated static COM verification during Draw");
          if(pair>=0)std::printf(
            "S1_M103_S3_V2_AB workload=%s pair=%d route=%s draws=128 "
            "records=768 submit_qpc_us=%.3f full_pixel_equal=1 "
            "uid_v2=1 pin_balanced=1 static_recheck=0\n",
            churn?"texture_churn":"stable",pair,
            variant?"verified":"original",
            double(finish-start)*1.e6/double(freq.QuadPart));
        }
      }
    }
    state.ab=false;
    for(const auto token:{alternateToken,originalTexToken})
      require(verifiedApi.onRetire(verifiedApi.context,realKey,token) &&
              resourceApi.onRetire(resourceApi.context,realKey,token),
              "S1 identical actual texture retirement failed on old vs checked S3");
    std::printf("S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS "
         "static_registration_checks=%llu original_pins=%llu checked_pins=%llu "
         "actual_dxvk261=1 internal_path=0\n",
         static_cast<unsigned long long>(registrations),
         static_cast<unsigned long long>(state.table.counters().pins),
         static_cast<unsigned long long>(attested.registryCounters().pins));


    // M current native original Host teardown proof; use the REAL
    // OriginalD3D9S3Device on the SAME official DXVK261 Device9 and real
    // COM VB/IB/Texture, with independent inactive witness. Original game
    // CreateDevice authorization is M-owned and NOT asserted here.
    {
      ldb_m105_control::OriginalOrderedWitness unarmedWitness{};
      ldb_m105_s3::OriginalD3D9S3Device originalOwner(realKey,d.p);
      require(originalOwner.isFor(realKey,d.p) &&
              originalOwner.bindOriginalWitness(&unarmedWitness,realKey,d.p),
              "S1 actual DXVK Host S3 original owner identity binding refused");
      const auto ownerApi=originalOwner.actualVerifiedApi();
      const ResourceToken hostVB{31,11,2,uint16_t(Kind::VertexBuffer),0};
      const ResourceToken hostIB{32,13,2,uint16_t(Kind::IndexBuffer),0};
      const ResourceToken hostTex{33,17,2,uint16_t(Kind::Texture2D),0};
      require(ownerApi.onRegister &&
              ownerApi.onRegister(ownerApi.context,realKey,hostVB,vb.p) &&
              ownerApi.onRegister(ownerApi.context,realKey,hostIB,ib.p) &&
              ownerApi.onRegister(ownerApi.context,realKey,hostTex,tx.p),
              "S1 latest S3 actual original owner native COM registration failed");
      // All owner slots still live, no active Pin. This was the S3 RED.
      require(!originalOwner.proveOldEpochDrained(3) &&
              originalOwner.registry().registryCounters().liveSlots==3,
              "S1 original Host owner prematurely accepted live unretired COM slots");
      ldb_m105::PinnedResource stillBorrowed{};
      require(ownerApi.resolveAndPin(ownerApi.context,realKey,hostVB,
                                     &stillBorrowed) &&
              stillBorrowed.hostLocalObject==vb.p &&
              stillBorrowed.referenceCookie!=0,
              "S1 true original Host owner VB Pin failed");
      require(ownerApi.onRetire(ownerApi.context,realKey,hostVB) &&
              ownerApi.onRetire(ownerApi.context,realKey,hostIB) &&
              ownerApi.onRetire(ownerApi.context,realKey,hostTex),
              "S1 true original Host owner COM retire failed");
      const auto retiredWithPin=originalOwner.registry().registryCounters();
      require(retiredWithPin.liveSlots==0 &&
              retiredWithPin.outstandingPins==1 &&
              !originalOwner.proveOldEpochDrained(3),
              "S1 original Host owner allowed final Reset before COM Pin drain");
      ownerApi.releasePin(ownerApi.context,realKey,&stillBorrowed);
      require(!stillBorrowed.hostLocalObject &&
              !stillBorrowed.referenceCookie &&
              originalOwner.proveOldEpochDrained(3) &&
              originalOwner.quiescent() &&
              !originalOwner.proveOldEpochDrained(4),
              "S1 latest strict S3 Host owner drain/double-detach proof invalid");
      const auto counts=originalOwner.registry().registryCounters();
      require(counts.liveSlots==0 && counts.outstandingPins==0 &&
              counts.pins==counts.releases,
              "S1 real D3D9 Host strict S3 owner final COM ref/Pin leak");
      std::puts("S1_M105_HOST261_STRICT_OWNER_LIVE_SLOT_RETIRED_PIN_DRAIN_PASS "
                "real_dxvk_d3d9_com=1 vb_ib_texture=3 "
                "live_slot_refusal=1 retired_pin_refusal=1 "
                "no_double_detach=1 same_module=1 no_game_arm=1");
    }

    // A malformed final Draw still has a valid FNV checksum. No prior
    // bindings or constants may change (preflight must reject whole span).
    auto badTail=packet;
    badTail[300]=0;
    const uint32_t tailHash=fnv1a(badTail.data()+80,224);
    std::memcpy(badTail.data()+72,&tailHash,4);
    checked(d->SetVertexShaderConstantF(3,wrong,1),"tail wrong prestate");
    checked(d->SetTexture(0,nullptr),"tail prestate no texture");
    uint32_t beforePins=state.resolves;
    executed=99;
    status=recv->submit(d.p,badTail.data(),uint32_t(badTail.size()),
      &expected,4096,7,&registry,results.data(),64,&executed);
    require(status==Delivery::PreflightRejectedNoEffects&&executed==0&&
            state.resolves==beforePins,"M103 invalid tail had side effects");
    Com<IDirect3DBaseTexture9> bound;
    checked(d->GetTexture(0,bound.out()),"query texture after bad tail");
    require(bound.p==nullptr,"M103 invalid final Draw mutated texture");
    checked(d->GetVertexShaderConstantF(3,vsRead,1),"tail VS state");
    require(std::memcmp(vsRead,wrong,sizeof(wrong))==0,
            "M103 invalid tail changed constants");
    // Forged UID is monotone (499<501) and is FNV re-signed.
    // Only original PSCS ordered UID authority can distinguish it.
    auto badUid=packet;
    const uint32_t forgedUid=499;
    std::memcpy(badUid.data()+sizeof(BlockHeader)+4,&forgedUid,4);
    const uint32_t forgedHash=fnv1a(badUid.data()+80,224);
    std::memcpy(badUid.data()+72,&forgedHash,4);
    beforePins=state.resolves;
    const uint32_t priorRejectedUid=state.rejectedUids;
    executed=99;
    status=recv->submit(d.p,badUid.data(),uint32_t(badUid.size()),
      &expected,4096,7,&registry,results.data(),64,&executed);
    require(status==Delivery::PreflightRejectedNoEffects&&executed==0&&
      state.resolves==beforePins&&state.rejectedUids==priorRejectedUid+1,
      "M105 monotone but forged original UID must fail before COM Pin");
    checked(d->GetTexture(0,bound.out()),"M105 forged UID texture state");
    require(bound.p==nullptr,"M105 forged original UID mutated texture");
    checked(d->GetVertexShaderConstantF(3,vsRead,1),"M105 forged UID VS state");
    require(std::memcmp(vsRead,wrong,sizeof(wrong))==0,
            "M105 forged original UID changed constant");
    auto* keptAuthority=registry.verifyOriginalUid;
    registry.verifyOriginalUid=nullptr;
    beforePins=state.resolves;
    executed=99;
    status=recv->submit(d.p,packet.data(),uint32_t(packet.size()),
      &expected,4096,7,&registry,results.data(),64,&executed);
    require(status==Delivery::PreflightRejectedNoEffects&&executed==0&&
      state.resolves==beforePins,
      "M105 missing original UID authority must not fall back to v1");
    registry.verifyOriginalUid=keptAuthority;
    // Valid structure, but S3 rejects stale generation: no state effects.
    auto stale=packet;
    const uint32_t gen=99;
    // BindTexture token generation: 80 + (16+28) + (16+16) + 16 + 4.
    constexpr size_t TokenGeneration=80+44+32+16+4;
    std::memcpy(stale.data()+TokenGeneration,&gen,4);
    const uint32_t hash=fnv1a(stale.data()+80,224);
    std::memcpy(stale.data()+72,&hash,4);
    beforePins=state.resolves;
    executed=99;
    status=recv->submit(d.p,stale.data(),uint32_t(stale.size()),
      &expected,4096,7,&registry,results.data(),64,&executed);
    require(status==Delivery::PreflightRejectedNoEffects&&executed==0&&
      state.resolves==beforePins+2&&state.releases==state.resolves,
      "M103 stale third handle did not fail closed or pin rollback");
    checked(d->GetTexture(0,bound.out()),"query texture after stale handle");
    require(bound.p==nullptr,"M103 stale token modified texture");
    std::printf("M105_REAL_X86_M101_M102_M103_DXVK261_UID_V2_PIXELS_PASS colored=%u "
       "records=6 pins=%u releases=%u stale_rejects=%u\n",colored,
       state.resolves,state.releases,state.rejects);
    // Two independent negative paths traverse this old original-UID
    // callback: the checked S3 Host forged UID and the original V2
    // public-baseline forged UID. The physical UploadPool receipt's own
    // negative is independently checked above, without using this counter.
    require(state.checkedUids>=13 && state.rejectedUids==2,
      "M105 both original UID callback forgery negatives not exercised");

    // S1 3.0.1 verified-S3 AND original M102 on exact same real DXVK
    // D3D9 device. Both carry a genuinely live Pin through Reset refusal.
    const auto nextKey=[&] {
      auto k=realKey;k.deviceEpoch=3;return k;
    }();
    const auto nextIdentity=ldb_m102::fromM105(nextKey);
    ldb_m102::Pin inFlightOld,inFlightChecked;
    require(state.table.acquire(state.entries[0].token,inFlightOld)==
            ldb_m102::Status::Ok &&
            attested.acquire(checkedIdentity,state.entries[0].token,
                            inFlightChecked)==ldb_m102::Status::Ok,
            "S1 verified S3 cannot hold true original VB Pins before Reset");
    require(state.table.reset(3)==ldb_m102::Status::Busy &&
            attested.reset(checkedIdentity,nextIdentity)==ldb_m102::Status::Busy,
            "S1 either old or checked S3 reset with live Pin erroneously accepted");
    require(inFlightOld.get()==vb.p&&inFlightChecked.get()==vb.p,
            "S1 checked original COM old VB Pin lost across refused reset");
    inFlightOld.release();inFlightChecked.release();
    require(verifiedBinding.quiescent() &&
            state.table.reset(3)==ldb_m102::Status::Ok &&
            attested.reset(checkedIdentity,nextIdentity)==ldb_m102::Status::Ok &&
            state.table.epoch()==3,
            "S1 both S3 adapters failed to advance epoch after Pin drain");
    checked(d->SetStreamSource(0,nullptr,0,0),"S1 same device pre-Reset unbind VB");
    checked(d->SetIndices(nullptr),"S1 same device pre-Reset unbind IB");
    checked(d->SetTexture(0,nullptr),"S1 same device pre-Reset unbind Texture");
    checked(d->SetVertexShader(nullptr),"S1 same device pre-Reset unbind VS");
    checked(d->SetPixelShader(nullptr),"S1 same device pre-Reset unbind PS");
    checked(d->SetVertexDeclaration(nullptr),"S1 same device pre-Reset unbind decl");
    Com<IDirect3DSurface9> implicit;
    checked(d->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,implicit.out()),
            "S1 genuine same-device backbuffer");
    checked(d->SetRenderTarget(0,implicit.p),"S1 restore implicit RT");
    auto release=[](auto& x){if(x.p){x.p->Release();x.p=nullptr;}};
    release(implicit);release(rt);release(readback);
    release(vb);release(ib);release(tx);release(alternate);
    release(vs);release(ps);release(decl);
    checked(d->Reset(&pp),"S1 actual SAME D3D9 Device Reset checked+old");
    require(exactHostIdentity==d.p &&
            ldb_m105_s3::actualDxvkModuleOwnsHostDevice(d.p,module) &&
            !ldb_m105_s3::actualDxvkModuleOwnsHostDevice(d.p,foreign),
            "M105 original Host D3D9 identity changed/detached after SAME device Reset");
    // Resource objects MUST be regenerated after the real Reset, not reused.
    checked(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
        D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"S1 post Reset RT");
    checked(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
        D3DPOOL_SYSTEMMEM,readback.out(),nullptr),"S1 post Reset readback");
    checked(d->SetRenderTarget(0,rt.p),"S1 post Reset bind RT");
    checked(d->CreateVertexDeclaration(elements,decl.out()),
            "S1 post Reset declaration");
    checked(d->SetVertexDeclaration(decl.p),"S1 post Reset bind declaration");
    checked(d->CreateVertexBuffer(sizeof(Vertices),0,0,D3DPOOL_DEFAULT,
            vb.out(),nullptr),"S1 post Reset real VB");
    checked(d->CreateIndexBuffer(sizeof(Indices),0,D3DFMT_INDEX16,
            D3DPOOL_DEFAULT,ib.out(),nullptr),"S1 post Reset real IB");
    checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
            D3DPOOL_DEFAULT,tx.out(),nullptr),"S1 post Reset real Texture");
    checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
            D3DPOOL_DEFAULT,alternate.out(),nullptr),"S1 post Reset second Texture");
    checked(d->CreateVertexShader(reinterpret_cast<const DWORD*>(
           vcode->GetBufferPointer()),vs.out()),"S1 post Reset real VS");
    checked(d->CreatePixelShader(reinterpret_cast<const DWORD*>(
           pcode->GetBufferPointer()),ps.out()),"S1 post Reset real PS");
    upload(vb.p);upload(ib.p);upload(tx.p,false);upload(alternate.p,true);
    binding.identity=nextKey;
    verifiedBinding.identity=nextKey;
    attestation.key=nextIdentity;
    const ResourceToken newVB{7,4,3,uint16_t(Kind::VertexBuffer),0};
    const ResourceToken newIB{8,3,3,uint16_t(Kind::IndexBuffer),0};
    const ResourceToken newTx{9,6,3,uint16_t(Kind::Texture2D),0};
    for(uint32_t i=0;i<3;++i) {
      const ResourceToken t=i==0?newVB:i==1?newIB:newTx;
      void* object=i==0?static_cast<void*>(vb.p):
             i==1?static_cast<void*>(ib.p):static_cast<void*>(tx.p);
      require(resourceApi.onRegister(resourceApi.context,nextKey,t,object)&&
              verifiedApi.onRegister(verifiedApi.context,nextKey,t,object),
              "S1 public V2 checked/old real post Reset COM registration failed");
    }
    require(host.bind(nextKey,d.p,module)&&
            verifiedHost.bind(nextKey,d.p,module),
            "S1 post Reset actual same device official DXVK261 V2 rebind failed");
    std::array<uint8_t,304> fresh{};
    std::memcpy(fresh.data(),packet.data(),304);
    BlockHeader resetHeader=expected;
    resetHeader.deviceEpoch=3;
    resetHeader.firstSequence=91000;
    resetHeader.blockSequence+=90000;
    resetHeader.leaseId+=90000;
    const ResourceToken updated[]{newVB,newIB,newTx};
    const size_t tokenOffsets[]{80+16,80+44+16,80+44+32+16};
    for(uint32_t i=0;i<3;++i)
      std::memcpy(fresh.data()+tokenOffsets[i],&updated[i],sizeof(ResourceToken));
    uint32_t offset=80;
    for(uint32_t i=0;i<6;++i) {
      RecordHeader h{};std::memcpy(&h,fresh.data()+offset,sizeof(h));
      h.uid=61000+i;std::memcpy(fresh.data()+offset,&h,sizeof(h));
      offset+=sizeof(h)+h.payloadBytes;
    }
    require(offset==304,"S1 real reset M100 final 304B packet layout drift");
    resetHeader.fnv1aPayload=fnv1a(fresh.data()+80,224);
    std::memcpy(fresh.data(),&resetHeader,sizeof(resetHeader));
    state.ab=true;state.abSeq=resetHeader.firstSequence;state.abUid=61000;
    checked(d->SetVertexShader(vs.p),"S1 postReset true VS");
    checked(d->SetPixelShader(ps.p),"S1 postReset true PS");
    checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"S1 postReset min");
    checked(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),"S1 postReset mag");
    checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"S1 postReset cull none");
    checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),"S1 postReset depth off");
    checked(d->SetStreamSource(0,vb.p,0,32),"S1 postReset ordinary VB");
    checked(d->SetIndices(ib.p),"S1 postReset ordinary IB");
    checked(d->SetTexture(0,tx.p),"S1 postReset ordinary Texture");
    checked(d->SetVertexShaderConstantF(3,a,1),"S1 postReset ordinary VS float");
    checked(d->SetPixelShaderConstantF(5,b,1),"S1 postReset ordinary PS float");
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 postReset ordinary Clear");
    checked(d->BeginScene(),"S1 postReset ordinary begin");
    checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "S1 postReset ordinary Draw");
    checked(d->EndScene(),"S1 postReset ordinary end");
    const auto afterResetBaseline=pixels(d.p,rt.p,readback.p);
    require(afterResetBaseline==original,
            "S1 same device Reset changed independent original pixel baseline");
    auto realV2Submit=[&](bool checkedRoute) {
      checked(d->SetTexture(0,nullptr),"S1 postReset V2 null Texture");
      checked(d->SetStreamSource(0,nullptr,0,0),"S1 postReset V2 null VB");
      checked(d->SetIndices(nullptr),"S1 postReset V2 null IB");
      checked(d->SetVertexShaderConstantF(3,wrong,1),"S1 postReset V2 wrong VS");
      checked(d->SetPixelShaderConstantF(5,wrong,1),"S1 postReset V2 wrong PS");
      checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
              "S1 postReset V2 Clear");
      checked(d->BeginScene(),"S1 postReset V2 begin");
      auto& receiver=checkedRoute?verifiedHost:host;
      const auto& api=checkedRoute?verifiedApi:resourceApi;
      const auto status=ldb_m105::HostDxvkV2::consume(
          &receiver,nextKey,fresh.data(),uint32_t(fresh.size()),
          resetHeader,api);
      checked(d->EndScene(),"S1 postReset V2 end");
      require(status==Delivery::Accepted&&receiver.lastExecuted==6,
              "S1 postReset source-authenticated old-vs-verified V2 rejected");
      require(pixels(d.p,rt.p,readback.p)==afterResetBaseline,
              "S1 postReset public V2 checked-vs-old true full pixels differed");
      float readVS[4]{},readPS[4]{};
      checked(d->GetVertexShaderConstantF(3,readVS,1),"S1 postReset VS read");
      checked(d->GetPixelShaderConstantF(5,readPS,1),"S1 postReset PS read");
      require(std::memcmp(readVS,a,sizeof(a))==0&&
              std::memcmp(readPS,b,sizeof(b))==0,
              "S1 postReset public V2 checked/old shader float mismatch");
      const auto oldC=state.table.counters();
      const auto newC=attested.registryCounters();
      require(oldC.pins==oldC.releases&&newC.pins==newC.releases&&
              !oldC.outstandingPins&&!newC.outstandingPins&&
              verifiedBinding.quiescent(),
              "S1 postReset original/checked S3 scoped Pins leak");
    };
    // Stale original epoch cannot pass envelope and must never consume a Pin.
    const auto priorOldPins=state.table.counters().pins;
    const auto priorVerifiedPins=attested.registryCounters().pins;
    require(ldb_m105::HostDxvkV2::consume(&verifiedHost,nextKey,
              packet.data(),uint32_t(packet.size()),
              resetHeader,verifiedApi)==Delivery::PreflightRejectedNoEffects &&
            state.table.counters().pins==priorOldPins &&
            attested.registryCounters().pins==priorVerifiedPins,
            "S1 old epoch postReset forged authentic source mutated resources");
    realV2Submit(false);realV2Submit(true);
    // Replace slot 7 while an in-flight old object remains pinned. New
    // generation must invalidate old token BEFORE any public V2 device state.
    ldb_m102::Pin previousOld,previousChecked;
    require(state.table.acquire(newVB,previousOld)==ldb_m102::Status::Ok &&
            attested.acquire(nextIdentity,newVB,previousChecked)==ldb_m102::Status::Ok &&
            previousOld.get()==vb.p&&previousChecked.get()==vb.p,
            "S1 postReset old resource strong Pin acquisition failed");
    Com<IDirect3DVertexBuffer9> nextVB;
    checked(d->CreateVertexBuffer(sizeof(Vertices),0,0,D3DPOOL_DEFAULT,
            nextVB.out(),nullptr),"S1 postReset replacement VB");
    upload(nextVB.p);
    const ResourceToken newestVB{7,5,3,uint16_t(Kind::VertexBuffer),0};
    require(resourceApi.onRegister(resourceApi.context,nextKey,newestVB,nextVB.p)&&
            verifiedApi.onRegister(verifiedApi.context,nextKey,newestVB,nextVB.p) &&
            previousOld.get()==vb.p && previousChecked.get()==vb.p,
            "S1 S3 checked/original generation replacement corrupted old pin");
    previousOld.release();previousChecked.release();
    const auto beforeChecked=attested.registryCounters().pins;
    const auto staleResult=ldb_m105::HostDxvkV2::consume(
        &verifiedHost,nextKey,fresh.data(),uint32_t(fresh.size()),
        resetHeader,verifiedApi);
    require(staleResult==Delivery::PreflightRejectedNoEffects &&
            attested.registryCounters().pins==beforeChecked &&
            verifiedBinding.quiescent(),
            "S1 checked postReset stale VB generation touched DXVK");
    std::memcpy(fresh.data()+tokenOffsets[0],&newestVB,sizeof(newestVB));
    resetHeader.fnv1aPayload=fnv1a(fresh.data()+80,224);
    std::memcpy(fresh.data(),&resetHeader,sizeof(resetHeader));
    realV2Submit(false);realV2Submit(true);
    state.ab=false;
    const auto oldFinal=state.table.counters();
    const auto newFinal=attested.registryCounters();
    require(oldFinal.outstandingPins==0&&newFinal.outstandingPins==0&&
            oldFinal.pins==oldFinal.releases&&newFinal.pins==newFinal.releases&&
            oldFinal.resetBusy>=1&&newFinal.resetBusy>=1,
            "S1 actual same-device checked vs original S3 reset pin counts differ");
    std::printf("S1_M105_HOST261_ORIGINAL_S3_RACE_SOURCE_FULL_PIXEL_RESET_PASS "
      "same_module=1 public_uid_v2=1 vtable_owner=1 "
      "original_and_checked=1 true_d3d9_reset=1 epoch=3 generation=5 "
      "fullframe_equal=1 float_constants_equal=1 stale_no_effect=1\n");
    std::printf("S1_M103_S3_PUBLIC_V2_SAME_DEVICE_RESET_REPLACE_PASS "
      "epoch=3 vb_generation=5 real_pixels=1 original_pins=%llu "
      "verified_pins=%llu verified_registration_checks=%llu "
      "busy_reset_refusal=1 old_epoch_no_pin=1 stale_generation_no_state=1\n",
      static_cast<unsigned long long>(oldFinal.pins),
      static_cast<unsigned long long>(newFinal.pins),
      static_cast<unsigned long long>(attested.counters().registrationChecks));

    // Ensure no live fixture default-pool resources remain bound on teardown.
    checked(d->SetStreamSource(0,nullptr,0,0),"clear stream");
    checked(d->SetIndices(nullptr),"clear indices");
    checked(d->SetVertexShader(nullptr),"clear VS");
    checked(d->SetPixelShader(nullptr),"clear PS");
    checked(d->SetTexture(0,nullptr),"clear texture");
    vcode.p->Release();vcode.p=nullptr;
    pcode.p->Release();pcode.p=nullptr;
  }
  DestroyWindow(window);
  FreeLibrary(d3dCompiler);
}
}
int wmain(int argc,wchar_t**argv){
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try{
    require(argc==3,"usage: m103_fixture <actual-custom-d3d9.dll> <M100-304B-golden>");
    HMODULE module=LoadLibraryExW(argv[1],nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(module!=nullptr,"load actual M103 DXVK DLL");
    run(module,argv[1],readGolden(argv[2]));
    FreeLibrary(module);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M105_M102_M103_REAL_DXVK_FAIL %s win32=%lu\n",
                 e.what(),GetLastError());return 1;
  }
}

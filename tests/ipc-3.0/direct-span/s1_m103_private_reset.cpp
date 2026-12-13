// SPDX-License-Identifier: MIT
// Real independent official-DXVK261 Vulkan raster test of original M100 304B.
// Tests observable VB/IB/nonnull UV texture, VS/PS floats, Draw, full pixels,
// typed S3 x64 pin adapter, entire tail bad and stale resource fail-closed.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <d3dcompiler.h>
#include <array>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <fstream>
#include <stdexcept>
#include <vector>
#include "m103_dxvk_receiver.h"
#include "m105_dxvk_uid_v2.h"
#include "m105_host_dxvk_v2_adapter.h"
#include "m105_m102_registry_adapter.h"
#include "m105_win32_shared_state.h"
#include "m102_registry.h"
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
  const bool ok=ordinal>=1000 && ordinal<1006 &&
                uid==500u+uint32_t(ordinal-1000);
  if(!ok)++state.rejectedUids;
  return ok;
}
bool originalHostUid(void* ctx,const ldb_m105::DeviceKey& device,
                     uint64_t ordinal,uint32_t uid) {
  return device.sessionNonce==0xa1a2a3a4a5a6a7a8ULL &&
    device.streamId==1 && device.deviceEpoch==2 &&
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
void run(HMODULE module,std::vector<uint8_t> packet,bool privateMode) {
  using namespace ldb_m100;
  auto* query=reinterpret_cast<ldb_m105uid::QueryV2>(
     GetProcAddress(module,"LdbDxvkM105QueryDirectSpanReceiverV2"));
  require(query!=nullptr,"M105 real DXVK x64 UID-protected export absent");
  const auto* recv=query(ldb_m105uid::NativeAbi,ldb_m105uid::Fingerprint);
  require(ldb_m105uid::compatible(recv),"M105 UID receiver v2 ABI drift");
  require(query(1,ldb_m105uid::Fingerprint)==nullptr,
          "M105 private V1 fallback must never satisfy UID proof");
  require(query(ldb_m105uid::NativeAbi,0)==nullptr,"M105 wrong source accepted");
  auto* factory=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
     GetProcAddress(module,"Direct3DCreate9"));
  require(factory!=nullptr,"DXVK factory absent");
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
    require(direct==original,"M103 direct output vs ordinary full pixel mismatch");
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
    require(state.checkedUids>=13 && state.rejectedUids==1,
      "M105 original UID probe was not fully exercised");

    // This path intentionally uses the same actual DXVK D3D9 device. The old
    // S3 table cannot be reset while a scoped resource Pin is outstanding.
    ldb_m102::Pin deliberatePin;
    require(state.table.acquire(state.entries[0].token,deliberatePin)==
            ldb_m102::Status::Ok,"M103 real S3 pre-Reset VB Pin failed");
    require(state.table.reset(3)==ldb_m102::Status::Busy,
            "M103 S3 Reset accepted while live GPU-independent CPU Pin held");
    deliberatePin.release();
    const auto oldCounters=state.table.counters();
    require(oldCounters.outstandingPins==0 &&
            oldCounters.pins==oldCounters.releases,
            "M103 actual registry did not fully release receiver Pins");
    require(state.table.reset(3)==ldb_m102::Status::Ok,
            "M103 S3 epoch bump after Pin drain failed");
    require(state.table.epoch()==3,
            "M103 S3 epoch did not advance after real registry Reset");
    state.issued=0;
    state.returned.fill(nullptr);
    // S3 epoch reset happens before the native D3D9 Reset; all old default
    // resources are unbound and released before the original device reset.
    checked(d->SetStreamSource(0,nullptr,0,0),
            "M103 Reset release old VB binding");
    checked(d->SetIndices(nullptr),"M103 Reset release old IB binding");
    checked(d->SetTexture(0,nullptr),"M103 Reset release old texture binding");
    checked(d->SetVertexShader(nullptr),"M103 Reset release old VS");
    checked(d->SetPixelShader(nullptr),"M103 Reset release old PS");
    checked(d->SetVertexDeclaration(nullptr),"M103 Reset release old decl");
    Com<IDirect3DSurface9> implicitBackbuffer;
    checked(d->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,
            implicitBackbuffer.out()),"M103 actual same-device backbuffer");
    checked(d->SetRenderTarget(0,implicitBackbuffer.p),
            "M103 restore implicit DXVK D3D9 backbuffer");
    const auto drop=[](auto& object) {
      if(object.p) {object.p->Release();object.p=nullptr;}
    };
    drop(implicitBackbuffer);
    drop(rt);
    drop(readback);
    drop(vb);drop(ib);drop(tx);drop(alternate);
    drop(vs);drop(ps);drop(decl);
    checked(d->Reset(&pp),"M103 GENUINE SAME DEVICE D3D9 Reset");
    // No new device/Direct3DCreate9: the same D3D9 device must re-render
    // via the original strict UID-v2 receiver with NEW epoch+generations.
    checked(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
        D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),
        "M103 post-Reset real RT");
    checked(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
        D3DPOOL_SYSTEMMEM,readback.out(),nullptr),
        "M103 post-Reset readback");
    checked(d->SetRenderTarget(0,rt.p),"M103 post-Reset bind RT");
    checked(d->CreateVertexDeclaration(elements,decl.out()),
            "M103 post-Reset vertex declaration");
    checked(d->SetVertexDeclaration(decl.p),"M103 post-Reset bind declaration");
    checked(d->CreateVertexBuffer(sizeof(Vertices),0,0,D3DPOOL_DEFAULT,
        vb.out(),nullptr),"M103 post-Reset new VB");
    checked(d->CreateIndexBuffer(sizeof(Indices),0,D3DFMT_INDEX16,
        D3DPOOL_DEFAULT,ib.out(),nullptr),"M103 post-Reset new IB");
    checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
        D3DPOOL_DEFAULT,tx.out(),nullptr),"M103 post-Reset new Texture");
    checked(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
        D3DPOOL_DEFAULT,alternate.out(),nullptr),"M103 post-Reset alt Texture");
    checked(d->CreateVertexShader(reinterpret_cast<const DWORD*>(
        vcode->GetBufferPointer()),vs.out()),"M103 post-Reset VS");
    checked(d->CreatePixelShader(reinterpret_cast<const DWORD*>(
        pcode->GetBufferPointer()),ps.out()),"M103 post-Reset PS");
    upload(vb.p);upload(ib.p);upload(tx.p,false);upload(alternate.p,true);
    const ResourceToken newVB{7,4,3,uint16_t(Kind::VertexBuffer),0};
    const ResourceToken newIB{8,3,3,uint16_t(Kind::IndexBuffer),0};
    const ResourceToken newTx{9,6,3,uint16_t(Kind::Texture2D),0};
    require(state.table.registerExact(newVB,vb.p)==ldb_m102::Status::Ok,
            "M103 post-Reset VB registration");
    require(state.table.registerExact(newIB,ib.p)==ldb_m102::Status::Ok,
            "M103 post-Reset IB registration");
    require(state.table.registerExact(newTx,tx.p)==ldb_m102::Status::Ok,
            "M103 post-Reset Texture registration");
    state.issued=0;state.returned.fill(nullptr);
    std::vector<uint8_t> renewed=packet;
    BlockHeader latest=expected;
    latest.deviceEpoch=3;
    latest.blockSequence+=100;
    latest.leaseId+=100;
    const size_t tokenOffsets[]{80+16,80+44+16,80+44+32+16};
    const ResourceToken freshTokens[]{newVB,newIB,newTx};
    for(size_t i=0;i<3;++i)
      std::memcpy(renewed.data()+tokenOffsets[i],
                  &freshTokens[i],sizeof(ResourceToken));
    latest.fnv1aPayload=fnv1a(renewed.data()+80,224);
    std::memcpy(renewed.data(),&latest,sizeof(latest));
    // Old epoch is intrinsically invalid on both the M100 structural
    // preflight and the S3 real registry, without any mutation.
    uint32_t rejected=777;
    const uint32_t oldResolves=state.resolves;
    status=recv->submit(d.p,packet.data(),uint32_t(packet.size()),
        &latest,4096,7,&registry,results.data(),64,&rejected);
    require(status==Delivery::PreflightRejectedNoEffects && rejected==0 &&
            state.resolves==oldResolves,
            "M103 accepted original stale device epoch after Reset");
    checked(d->SetVertexShader(vs.p),"M103 Reset real VS bind");
    checked(d->SetPixelShader(ps.p),"M103 Reset real PS bind");
    checked(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),
            "M103 Reset min point");
    checked(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),
            "M103 Reset mag point");
    checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),
            "M103 Reset cull none");
    checked(d->SetRenderState(D3DRS_ZENABLE,FALSE),
            "M103 Reset depth disabled");
    checked(d->SetStreamSource(0,vb.p,0,32),"M103 reset ordinary VB");
    checked(d->SetIndices(ib.p),"M103 reset ordinary IB");
    checked(d->SetTexture(0,tx.p),"M103 reset ordinary texture");
    checked(d->SetVertexShaderConstantF(3,a,1),"M103 reset ordinary VS floats");
    checked(d->SetPixelShaderConstantF(5,b,1),"M103 reset ordinary PS floats");
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "M103 ordinary renewed clear");
    checked(d->BeginScene(),"M103 ordinary renewed begin");
    checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "M103 ordinary renewed draw");
    checked(d->EndScene(),"M103 ordinary renewed end");
    const auto resetBaseline=pixels(d.p,rt.p,readback.p);
    require(resetBaseline==original,
            "M103 same-device Reset baseline changed actual image unexpectedly");
    auto renewedDraw=[&](const std::vector<uint8_t>& bytes,
                         const BlockHeader& verified) {
      checked(d->SetVertexShaderConstantF(3,wrong,1),"M103 renewed unset VS");
      checked(d->SetPixelShaderConstantF(5,wrong,1),"M103 renewed unset PS");
      checked(d->SetTexture(0,nullptr),"M103 renewed unset texture");
      checked(d->SetStreamSource(0,nullptr,0,0),"M103 renewed unset VB");
      checked(d->SetIndices(nullptr),"M103 renewed unset IB");
      checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
              "M103 renewed clear");
      checked(d->BeginScene(),"M103 renewed begin");
      state.issued=0;state.returned.fill(nullptr);
      const auto pinsBefore=state.resolves;
      uint32_t applied=0;
      const auto st=recv->submit(d.p,bytes.data(),uint32_t(bytes.size()),
          &verified,4096,7,&registry,results.data(),64,&applied);
      checked(d->EndScene(),"M103 renewed end");
      require(st==Delivery::Accepted&&applied==6 &&
              state.resolves==pinsBefore+3&&state.resolves==state.releases,
              "M103 renewed six records not applied / S3 pins leaked");
      for(uint32_t i=0;i<6;++i)
        require(results[i].uid==500+i &&
           SUCCEEDED(HRESULT(results[i].hresult)),
           "M103 renewed UID / HRESULT mismatch");
      const auto img=pixels(d.p,rt.p,readback.p);
      require(img==resetBaseline,"M103 real post-Reset private pixel divergence");
      checked(d->GetVertexShaderConstantF(3,vsRead,1),
              "M103 post-Reset VS readback");
      checked(d->GetPixelShaderConstantF(5,psRead,1),
              "M103 post-Reset PS readback");
      require(std::memcmp(vsRead,a,sizeof(a))==0 &&
              std::memcmp(psRead,b,sizeof(b))==0,
              "M103 post-Reset VS/PS float state divergence");
    };
    renewedDraw(renewed,latest);
    // A real S3 pin taken before replacement must retain the OLD COM object.
    ldb_m102::Pin pinnedOldVB;
    require(state.table.acquire(newVB,pinnedOldVB)==ldb_m102::Status::Ok &&
            pinnedOldVB.get()==vb.p,
            "M103 S3 scoped old VB pin failed before generation swap");
    Com<IDirect3DVertexBuffer9> replacementVB;
    checked(d->CreateVertexBuffer(sizeof(Vertices),0,0,D3DPOOL_DEFAULT,
            replacementVB.out(),nullptr),"M103 replacement VB create");
    upload(replacementVB.p);
    const ResourceToken newestVB{7,5,3,uint16_t(Kind::VertexBuffer),0};
    require(state.table.registerExact(newestVB,replacementVB.p)==
            ldb_m102::Status::Ok &&
            pinnedOldVB.get()==vb.p,
            "M103 generation replacement broke in-flight pinned COM object");
    pinnedOldVB.release();
    const auto beforeStale=state.resolves;
    rejected=777;
    status=recv->submit(d.p,renewed.data(),uint32_t(renewed.size()),
        &latest,4096,7,&registry,results.data(),64,&rejected);
    require(status==Delivery::PreflightRejectedNoEffects && rejected==0 &&
            state.resolves==beforeStale && state.resolves==state.releases,
            "M103 accepted stale VB generation or mutated COM pins");
    // Use the same device, same real pixels but new VB generation, no alias
    // to the retired S3 object. No need for a duplicated Host replay.
    std::memcpy(renewed.data()+tokenOffsets[0],&newestVB,sizeof(newestVB));
    latest.fnv1aPayload=fnv1a(renewed.data()+80,224);
    std::memcpy(renewed.data(),&latest,sizeof(latest));
    renewedDraw(renewed,latest);
    const auto resetCounts=state.table.counters();
    require(resetCounts.outstandingPins==0 &&
           resetCounts.pins==resetCounts.releases &&
           resetCounts.resetBusy>=1&&resetCounts.replacements>=1,
           "M103 genuine Reset/replacement S3 pin contract regression");
    std::printf("S1_M103_REAL_SAME_DEVICE_RESET_REPLACE_UID_V2_PIXELS_PASS "
        "mode=%s epoch=3 new_vb_generation=5 pins=%llu releases=%llu "
        "reset_refused_live_pin=1 texture_nonnull=1 vs_ps_float=1\\n",
        privateMode?"private":"public",
        static_cast<unsigned long long>(resetCounts.pins),
        static_cast<unsigned long long>(resetCounts.releases));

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
    require(argc==3 || (argc==4 && std::wcscmp(argv[3],L"--private")==0),
       "usage: m103 fixture <actual-d3d9.dll> <304B-original> [--private]");
    HMODULE module=LoadLibraryExW(argv[1],nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(module!=nullptr,"load actual M103 DXVK DLL");
    using Control=uint32_t(__cdecl*)(uint32_t,uint32_t);
    auto mode=reinterpret_cast<Control>(GetProcAddress(
       module,"LdbDxvkM103PrivateExecutorControlV1"));
    require(mode!=nullptr,"M103 private executor control absent");
    require(mode(0,0)==0,"M103 private mode must default OFF");
    require(mode(1,2)==0xffffffffu && mode(0,0)==0,
      "M103 invalid private mode changed state");
    const bool usePrivate=argc==4;
    require(mode(1,usePrivate?1u:0u)==(usePrivate?1u:0u),
            "M103 explicit switch set failed");
    run(module,readGolden(argv[2]),argc==4);
    require(mode(0,0)==(usePrivate?1u:0u),"M103 switch drift during tested batch");
    require(mode(1,0)==0 && mode(0,0)==0,"M103 cannot restore original public fallback");
    std::printf("S1_M103_%s_REAL_UID_V2_S3_PIXELS_RESET_NEGATIVES_PASS\n",
                usePrivate?"PRIVATE_INTERNAL":"PUBLIC_BASELINE");
    FreeLibrary(module);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M105_M102_M103_REAL_DXVK_FAIL %s win32=%lu\n",
                 e.what(),GetLastError());return 1;
  }
}

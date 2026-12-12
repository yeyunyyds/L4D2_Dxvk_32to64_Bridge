// SPDX-License-Identifier: MIT
// S1 2.0 research-only real x64 DXVK: textured programmable VS/PS + float4
// shader constants + typed VB/IB/texture all inside ONE v5 native Draw batch.
// Independent D3D9 reference pixels; no production Host/Client modifications.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <array>
#include <d3d9.h>
#include <d3dcompiler.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <stdexcept>
#include <vector>
#include "s1_v5_shader_receiver.h"

namespace {
template<typename T> struct Com {
  T* p=nullptr;
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
  ~Com(){if(p)p->Release();}
  T** out(){return &p;}
  T* operator->()const{return p;}
};
void require(bool x,const char* why) {if(!x)throw std::runtime_error(why);}
void check(HRESULT hr,const char* why) {
  if(FAILED(hr)){
    std::fprintf(stderr,"S1_V5_COM_ERROR %s hr=%08lx\n",
       why,static_cast<unsigned long>(hr));
    throw std::runtime_error(why);
  }
}
struct Vertex {float pos[4],color[4],uv[2];};
const Vertex Triangle[]{
  {{-.80f,-.80f,.5f,1.f},{.9f,.8f,.5f,1.f},{0.f,1.f}},
  {{ 0.f, .80f,.5f,1.f},{.5f,.7f,1.f,1.f},{.5f,0.f}},
  {{ .80f,-.80f,.5f,1.f},{1.f,.5f,.8f,1.f},{1.f,1.f}}
};
const uint16_t IndexData[]{0,1,2};
constexpr UINT Side=128;
constexpr uint32_t Obj=109;
constexpr D3DCOLOR Background=0xff020406u;
constexpr uint32_t NativeCount=14;
const char* VertexSource=R"(
  struct Input { float4 position:POSITION0;float4 color:COLOR0;float2 uv:TEXCOORD0;};
  struct Output { float4 position:POSITION0;float4 color:COLOR0;float2 uv:TEXCOORD0;};
  float4 offset:register(c5);
  Output main(Input i) {
    Output o;
    o.position=i.position+offset;
    o.color=i.color; o.uv=i.uv;
    return o;
  }
)";
const char* PixelSource=R"(
  sampler2D imageSampler:register(s0);
  float4 tint:register(c2);
  float4 main(float4 color:COLOR0,float2 uv:TEXCOORD0):COLOR0 {
    return tex2D(imageSampler,uv)*color*tint;
  }
)";
using Compiler=decltype(&D3DCompile);
void compile(Compiler compiler,const char* src,const char* profile,
             Com<ID3DBlob>& code) {
  Com<ID3DBlob> errors;
  HRESULT hr=compiler(src,std::strlen(src),"s1-v5-textured-programmable",
        nullptr,nullptr,"main",profile,
        D3DCOMPILE_OPTIMIZATION_LEVEL3,0,code.out(),errors.out());
  if(FAILED(hr) && errors.p)
    std::fprintf(stderr,"S1_V5_HLSL_ERROR %.*s\n",
        static_cast<int>(errors->GetBufferSize()),
        static_cast<const char*>(errors->GetBufferPointer()));
  check(hr,"S1 actual HLSL compile");
}
void upload(IDirect3DVertexBuffer9* vb) {
  void* data=nullptr;check(vb->Lock(0,0,&data,0),"S1 VB lock");
  std::memcpy(data,Triangle,sizeof(Triangle));check(vb->Unlock(),"S1 VB unlock");
}
void upload(IDirect3DIndexBuffer9* ib) {
  void* data=nullptr;check(ib->Lock(0,0,&data,0),"S1 IB lock");
  std::memcpy(data,IndexData,sizeof(IndexData));check(ib->Unlock(),"S1 IB unlock");
}
void upload(IDirect3DTexture9* texture) {
  D3DLOCKED_RECT locked{};
  check(texture->LockRect(0,&locked,nullptr,D3DLOCK_DISCARD),
        "S1 texture lock");
  for(int y=0;y<2;++y) {
    auto* row=reinterpret_cast<uint32_t*>(
      static_cast<uint8_t*>(locked.pBits)+locked.Pitch*y);
    for(int x=0;x<2;++x)
      row[x]=((x+y)&1)?0xff286ee8u:0xffe04028u;
  }
  check(texture->UnlockRect(0),"S1 texture unlock");
}
std::vector<uint32_t> pixels(IDirect3DDevice9* device,
                             IDirect3DSurface9* rt,
                             IDirect3DSurface9* sys) {
  check(device->GetRenderTargetData(rt,sys),"S1 RT readback");
  D3DLOCKED_RECT locked{};
  check(sys->LockRect(&locked,nullptr,D3DLOCK_READONLY),"S1 sysmem lock");
  std::vector<uint32_t> out(Side*Side);
  for(unsigned y=0;y<Side;++y)
    std::memcpy(out.data()+y*Side,
      static_cast<const uint8_t*>(locked.pBits)+locked.Pitch*y,Side*4);
  check(sys->UnlockRect(),"S1 sysmem unlock");
  return out;
}
void push(std::vector<uint8_t>& out,uint16_t opcode,uint32_t& uid,
          std::initializer_list<uint32_t> words) {
  require(words.size()==ldb_c61::words(opcode),"S1 v5 native word length");
  const ldb_s1v5::Record header{opcode,ldb_c45::NativeLane,uid++,Obj,
           static_cast<uint32_t>(words.size()*4)};
  const size_t before=out.size();
  out.resize(before+sizeof(header)+words.size()*4);
  std::memcpy(out.data()+before,&header,sizeof(header));
  std::memcpy(out.data()+before+sizeof(header),words.begin(),words.size()*4);
}
void pushFloat(std::vector<uint8_t>& out,uint16_t opcode,uint32_t& uid,
               uint32_t registerIndex,const float values[4]) {
  require(ldb_s1v5::isConst(opcode),"S1 v5 float opcode");
  const ldb_s1v5::Record header{opcode,ldb_c45::NativeLane,uid++,Obj,24};
  const uint32_t prefix[]{registerIndex,1};
  const size_t before=out.size();
  out.resize(before+sizeof(header)+24);
  std::memcpy(out.data()+before,&header,sizeof(header));
  std::memcpy(out.data()+before+sizeof(header),prefix,8);
  std::memcpy(out.data()+before+sizeof(header)+8,values,16);
}
template<typename Mutate> bool changeRecord(std::vector<uint8_t>& bytes,Mutate mutate) {
  size_t pos=0;
  bool changed=false;
  while(pos<bytes.size()) {
    require(bytes.size()-pos>=sizeof(ldb_s1v5::Record),
            "S1 truncated test packet");
    ldb_s1v5::Record header{};
    std::memcpy(&header,bytes.data()+pos,sizeof(header));
    require(header.bytes<=bytes.size()-pos-sizeof(header),
            "S1 bad test packet length");
    if(mutate(header,bytes.data()+pos+sizeof(header)))changed=true;
    pos+=sizeof(header)+header.bytes;
  }
  return changed;
}
void run(HMODULE module,bool costMode,bool churnMode,bool multithreaded) {
  const auto query=reinterpret_cast<ldb_s1v5::QueryV5>(
      GetProcAddress(module,"LdbDxvkQueryShaderTextureDrawBatchV5"));
  require(query!=nullptr,"S1 real DXVK v5 export missing");
  const auto receiver=query(ldb_s1v5::Abi,ldb_s1v5::Fingerprint);
  require(ldb_s1v5::compatible(receiver),"S1 real DXVK v5 ABI mismatch");
  const auto create=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
      GetProcAddress(module,"Direct3DCreate9"));
  require(create!=nullptr,"S1 modified DXVK D3D9 factory missing");
  HMODULE compilerDll=LoadLibraryW(L"d3dcompiler_47.dll");
  require(compilerDll!=nullptr,"S1 Windows D3DCompiler missing");
  const auto compiler=reinterpret_cast<Compiler>(
      GetProcAddress(compilerDll,"D3DCompile"));
  require(compiler!=nullptr,"S1 real HLSL compiler missing");
  Com<ID3DBlob> vsCode,psCode;
  compile(compiler,VertexSource,"vs_3_0",vsCode);
  compile(compiler,PixelSource,"ps_3_0",psCode);
  HWND win=CreateWindowA("STATIC","S1 DXVK v5 texture+shader combination",
      WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,nullptr,
      GetModuleHandleA(nullptr),nullptr);
  require(win!=nullptr,"S1 window creation failed");
  ShowWindow(win,SW_SHOW);
  {
    Com<IDirect3D9> api;
    api.p=create(D3D_SDK_VERSION);
    require(api.p!=nullptr,"S1 D3D9 create failed");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;
    pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.hDeviceWindow=win;
    pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> d;
    check(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
          (D3DCREATE_SOFTWARE_VERTEXPROCESSING | (multithreaded ? D3DCREATE_MULTITHREADED : 0u)),&pp,d.out()),
          "S1 real DXVK device CreateDevice");
    Com<IDirect3DSurface9> rt,sys;
    check(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
          D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),
          "S1 independent render target");
    check(d->SetRenderTarget(0,rt.p),"S1 bind RT");
    check(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
          D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"S1 sysmem readback");
    const D3DVERTEXELEMENT9 elements[]{
      {0,0,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_POSITION,0},
      {0,16,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_COLOR,0},
      {0,32,D3DDECLTYPE_FLOAT2,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_TEXCOORD,0},
      D3DDECL_END()
    };
    Com<IDirect3DVertexDeclaration9> declaration;
    check(d->CreateVertexDeclaration(elements,declaration.out()),
          "S1 vertex declaration with real UVs");
    check(d->SetVertexDeclaration(declaration.p),"S1 bind vertex decl");
    for(unsigned cycle=0;cycle<4;++cycle) {
      Com<IDirect3DVertexBuffer9> vb;
      Com<IDirect3DIndexBuffer9> ib;
      Com<IDirect3DTexture9> texture;
      Com<IDirect3DVertexShader9> vs;
      Com<IDirect3DPixelShader9> ps;
      check(d->CreateVertexBuffer(sizeof(Triangle),0,0,
          D3DPOOL_DEFAULT,vb.out(),nullptr),"S1 new VB");
      check(d->CreateIndexBuffer(sizeof(IndexData),0,D3DFMT_INDEX16,
          D3DPOOL_DEFAULT,ib.out(),nullptr),"S1 new IB");
      check(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
          D3DPOOL_DEFAULT,texture.out(),nullptr),"S1 new texture");
      upload(vb.p);upload(ib.p);upload(texture.p);
      check(d->CreateVertexShader(
         reinterpret_cast<const DWORD*>(vsCode->GetBufferPointer()),
         vs.out()),"S1 nonnull VS");
      check(d->CreatePixelShader(
         reinterpret_cast<const DWORD*>(psCode->GetBufferPointer()),
         ps.out()),"S1 nonnull textured PS");
      const ldb_s1v5::ResourceRef refs[]{
        {21,ldb_s1v5::VertexBuffer,static_cast<IUnknown*>(vb.p)},
        {22,ldb_s1v5::IndexBuffer,static_cast<IUnknown*>(ib.p)},
        {31,ldb_s1v5::VertexProgram,static_cast<IUnknown*>(vs.p)},
        {32,ldb_s1v5::PixelProgram,static_cast<IUnknown*>(ps.p)},
        {41,ldb_s1v5::TextureKind,static_cast<IUnknown*>(texture.p)}
      };
      const float shift[4]{.05f,0.f,0.f,0.f};
      const float tint[4]{1.f,.7f,.6f,1.f};
      uint32_t uid=1000+cycle*32;
      std::vector<uint8_t> native;
      push(native,ldb_c50::RenderState,uid,{D3DRS_ZENABLE,FALSE});
      push(native,ldb_c50::RenderState,uid,{D3DRS_CULLMODE,D3DCULL_NONE});
      push(native,ldb_c50::RenderState,uid,{D3DRS_LIGHTING,FALSE});
      push(native,ldb_c50::SamplerState,uid,{0,D3DSAMP_MINFILTER,D3DTEXF_POINT});
      push(native,ldb_c50::SamplerState,uid,{0,D3DSAMP_MAGFILTER,D3DTEXF_POINT});
      push(native,ldb_s1v5::Texture,uid,{0,0}); // legal null in native run
      push(native,ldb_s1v5::Texture,uid,{0,41}); // genuine nonnull typed texture
      push(native,ldb_s1v5::StreamSource,uid,{0,21,0,sizeof(Vertex)});
      push(native,ldb_s1v5::Indices,uid,{22});
      push(native,ldb_s1v5::VertexShader,uid,{31});
      push(native,ldb_s1v5::PixelShader,uid,{32});
      pushFloat(native,ldb_s1v5::VertexConstF,uid,5,shift);
      pushFloat(native,ldb_s1v5::PixelConstF,uid,2,tint);
      push(native,ldb_c50::DrawIndexedPrimitive,uid,
           {D3DPT_TRIANGLELIST,0,0,3,0,1});
      require(uid==1000+cycle*32+NativeCount,"S1 combo record count drift");
      check(d->SetRenderState(D3DRS_ZENABLE,FALSE),"S1 reference Z state");
      check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"S1 reference CULL");
      check(d->SetRenderState(D3DRS_LIGHTING,FALSE),"S1 reference LIGHT");
      check(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),
            "S1 reference point min");
      check(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),
            "S1 reference point mag");
      check(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"S1 reference VB");
      check(d->SetIndices(ib.p),"S1 reference IB");
      check(d->SetVertexShader(vs.p),"S1 reference VS");
      check(d->SetPixelShader(ps.p),"S1 reference PS");
      check(d->SetTexture(0,texture.p),"S1 reference real texture");
      check(d->SetVertexShaderConstantF(5,shift,1),"S1 reference VS c5");
      check(d->SetPixelShaderConstantF(2,tint,1),"S1 reference PS c2");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 combo baseline clear");
      check(d->BeginScene(),"S1 combo baseline begin");
      check(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "S1 combo baseline draw");
      check(d->EndScene(),"S1 combo baseline end");
      const auto baseline=pixels(d.p,rt.p,sys.p);
      const float wrongShift[4]{.5f,0.f,0.f,0.f};
      const float wrongTint[4]{0.f,0.f,0.f,1.f};
      check(d->SetVertexShaderConstantF(5,wrongShift,1),"S1 pre-native wrong VS");
      check(d->SetPixelShaderConstantF(2,wrongTint,1),"S1 pre-native wrong PS");
      check(d->SetTexture(0,nullptr),"S1 pre-native unbind texture");
      check(d->SetVertexShader(nullptr),"S1 pre-native unbind VS");
      check(d->SetPixelShader(nullptr),"S1 pre-native unbind PS");
      check(d->SetStreamSource(0,nullptr,0,0),"S1 pre-native unbind VB");
      check(d->SetIndices(nullptr),"S1 pre-native unbind IB");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 combo direct clear");
      check(d->BeginScene(),"S1 combo direct begin");
      ldb_s1v5::PerRecordResult results[16]{};
      uint32_t executed=0;
      auto status=receiver->submit(d.p,Obj,native.data(),
          static_cast<uint32_t>(native.size()),NativeCount,refs,5,
          results,16,&executed);
      require(status==ldb_s1v5::Status::Ok && executed==NativeCount,
              "S1 combo typed x64 direct Draw failed");
      for(unsigned i=0;i<NativeCount;++i)
        require(results[i].uid==1000+cycle*32+i &&
          SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
          "S1 v5 combo UID/HRESULT order mismatch");
      check(d->EndScene(),"S1 combo direct end");
      const auto direct=pixels(d.p,rt.p,sys.p);
      require(direct==baseline,"S1 textured VS/PS native full-pixel parity");
      auto nullTexture=native;
      const bool deletedTexture=changeRecord(nullTexture,
         [](const ldb_s1v5::Record& h,uint8_t* data) {
           if(h.opcode!=ldb_s1v5::Texture)return false;
           uint32_t stage=0,id=0;
           std::memcpy(&stage,data,4);std::memcpy(&id,data+4,4);
           if(stage!=0 || id!=41)return false;
           id=0;std::memcpy(data+4,&id,4);
           return true;
         });
      require(deletedTexture,"S1 real texture binder not present");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 combo texture-negative clear");
      check(d->BeginScene(),"S1 combo texture-negative begin");
      executed=0;
      status=receiver->submit(d.p,Obj,nullTexture.data(),
           static_cast<uint32_t>(nullTexture.size()),NativeCount,
           refs,5,results,16,&executed);
      require(status==ldb_s1v5::Status::Ok && executed==NativeCount,
              "S1 texture null native negative failed to execute");
      check(d->EndScene(),"S1 combo texture-negative end");
      require(pixels(d.p,rt.p,sys.p)!=baseline,
              "S1 removing native texture did not change shader pixels");
      auto wrongConstants=native;
      const bool changedPS=changeRecord(wrongConstants,
         [](const ldb_s1v5::Record& h,uint8_t* data) {
           if(h.opcode!=ldb_s1v5::PixelConstF)return false;
           const float black[4]{0.f,0.f,0.f,1.f};
           std::memcpy(data+8,black,16);
           return true;
         });
      require(changedPS,"S1 native PS constant absent");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 combo PS-negative clear");
      check(d->BeginScene(),"S1 combo PS-negative begin");
      executed=0;
      status=receiver->submit(d.p,Obj,wrongConstants.data(),
          static_cast<uint32_t>(wrongConstants.size()),NativeCount,
          refs,5,results,16,&executed);
      require(status==ldb_s1v5::Status::Ok && executed==NativeCount,
              "S1 wrong native PS constant Draw failed");
      check(d->EndScene(),"S1 combo PS-negative end");
      require(pixels(d.p,rt.p,sys.p)!=baseline,
              "S1 wrong native PS c2 did not affect textured pixels");
      ldb_s1v5::ResourceRef wrongKind[5]{refs[0],refs[1],refs[2],refs[3],refs[4]};
      wrongKind[4].kind=ldb_s1v5::PixelProgram;
      uint32_t rejected=123;
      const auto bad=receiver->submit(d.p,Obj,native.data(),
          static_cast<uint32_t>(native.size()),NativeCount,
          wrongKind,5,results,16,&rejected);
      require(bad==ldb_s1v5::Status::Unsupported && rejected==0,
              "S1 wrong-kind texture did not fail complete preflight");
      if(costMode && cycle==0) {
        // Isolated Host-local execution cost only. This is not PSCS Client
        // transmission, real game FPS, native x86 DXVK or presented frames.
        // Compare EXACTLY 14 commands per Draw and identical shader/texture
        // inputs. Grouped v5 uses 8*14=112 records, below the 128 hard cap.
        constexpr uint32_t DrawCount=128;
        // Alternate real same-device texture and VS/PS float values on
        // every second Draw. No skipping original 14 command record slots.
        const float alternateShift[4]{-.14f,0.f,0.f,0.f};
        const float alternateTint[4]{.45f,1.f,.85f,1.f};
        Com<IDirect3DTexture9> alternateTexture;
        if(churnMode) {
          check(d->CreateTexture(2,2,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
                D3DPOOL_DEFAULT,alternateTexture.out(),nullptr),
                "S1 churn independent typed texture create");
          D3DLOCKED_RECT region{};
          check(alternateTexture->LockRect(0,&region,nullptr,D3DLOCK_DISCARD),
                "S1 churn texture lock");
          for(unsigned y=0;y<2;++y) {
            auto* row=reinterpret_cast<uint32_t*>(
              static_cast<uint8_t*>(region.pBits)+region.Pitch*y);
            for(unsigned x=0;x<2;++x)
              row[x]=((x+y)&1)?0xff258f51u:0xffaa63d6u;
          }
          check(alternateTexture->UnlockRect(0),"S1 churn texture unlock");
        }
        std::array<ldb_s1v5::ResourceRef,6> costRefs{refs[0],refs[1],
          refs[2],refs[3],refs[4],
          {42,ldb_s1v5::TextureKind,
           static_cast<IUnknown*>(alternateTexture.p)}};
        const uint32_t costRefCount=churnMode?6:5;
        std::array<std::vector<uint8_t>,2> costSingles{native,native};
        if(churnMode) {
          unsigned textureChanged=0,vsChanged=0,psChanged=0;
          const bool modified=changeRecord(costSingles[1],
            [&](const ldb_s1v5::Record& h,uint8_t* bytes) {
              if(h.opcode==ldb_s1v5::Texture) {
                uint32_t stage=0,id=0;
                std::memcpy(&stage,bytes,4);
                std::memcpy(&id,bytes+4,4);
                if(stage==0 && id==41) {
                  const uint32_t alternateId=42;
                  std::memcpy(bytes+4,&alternateId,4);
                  ++textureChanged;
                  return true;
                }
              }
              if(h.opcode==ldb_s1v5::VertexConstF) {
                std::memcpy(bytes+8,alternateShift,16);
                ++vsChanged;
                return true;
              }
              if(h.opcode==ldb_s1v5::PixelConstF) {
                std::memcpy(bytes+8,alternateTint,16);
                ++psChanged;
                return true;
              }
              return false;
            });
          require(modified && textureChanged==1 &&
                  vsChanged==1 && psChanged==1,
                  "S1 churn did not build three changed native commands");
        }
        constexpr uint32_t GroupSize=8;
        constexpr uint32_t GroupRecords=GroupSize*NativeCount;
        std::vector<std::vector<uint8_t>> grouped;
        grouped.reserve(DrawCount/GroupSize);
        for(uint32_t group=0;group<DrawCount/GroupSize;++group) {
          std::vector<uint8_t> packet;
          for(uint32_t local=0;local<GroupSize;++local) {
            const size_t begin=packet.size();
            const auto& localPacket=costSingles[(group*GroupSize+local)%2];
            packet.insert(packet.end(),localPacket.begin(),localPacket.end());
            size_t pos=begin;
            uint32_t record=0;
            while(pos<packet.size()) {
              ldb_s1v5::Record h{};
              std::memcpy(&h,packet.data()+pos,sizeof(h));
              h.uid=40000+group*GroupRecords+local*NativeCount+record++;
              std::memcpy(packet.data()+pos,&h,sizeof(h));
              pos+=sizeof(h)+h.bytes;
            }
            require(record==NativeCount,"S1 grouped packet record drift");
          }
          grouped.emplace_back(std::move(packet));
        }
        LARGE_INTEGER freq{};
        require(QueryPerformanceFrequency(&freq)!=0 && freq.QuadPart>0,
                "S1 QPC frequency unavailable");
        const auto tick=[]() {
          LARGE_INTEGER t{};
          QueryPerformanceCounter(&t);
          return t.QuadPart;
        };
        auto elapsed=[&](LONGLONG start,LONGLONG finish) {
          return 1.0e6*static_cast<double>(finish-start)/
            static_cast<double>(freq.QuadPart);
        };
        const char* labels[]{"scalar14","native14","native112"};
        std::array<std::vector<double>,3> submissionSamples;
        std::array<std::vector<double>,3> completeSamples;
        std::array<ldb_s1v5::PerRecordResult,128> batchResults{};
        std::array<std::vector<uint32_t>,3> warmupPixels;
        auto ordinary=[&](uint32_t drawIndex) {
          const bool alternate=churnMode && (drawIndex%2);
          const float* drawShift=alternate?alternateShift:shift;
          const float* drawTint=alternate?alternateTint:tint;
          IDirect3DBaseTexture9* drawTexture=alternate?
             static_cast<IDirect3DBaseTexture9*>(alternateTexture.p):
             static_cast<IDirect3DBaseTexture9*>(texture.p);
          check(d->SetRenderState(D3DRS_ZENABLE,FALSE),"S1 cost Z");
          check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"S1 cost cull");
          check(d->SetRenderState(D3DRS_LIGHTING,FALSE),"S1 cost light");
          check(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),
                "S1 cost min");
          check(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT),
                "S1 cost mag");
          check(d->SetTexture(0,nullptr),"S1 cost texture null");
          check(d->SetTexture(0,drawTexture),"S1 cost texture nonnull");
          check(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"S1 cost stream");
          check(d->SetIndices(ib.p),"S1 cost index");
          check(d->SetVertexShader(vs.p),"S1 cost VS");
          check(d->SetPixelShader(ps.p),"S1 cost PS");
          check(d->SetVertexShaderConstantF(5,drawShift,1),"S1 cost VS c5");
          check(d->SetPixelShaderConstantF(2,drawTint,1),"S1 cost PS c2");
          check(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
                "S1 cost Draw");
        };
        for(int pair=-1;pair<6;++pair) {
          for(int ordinal=0;ordinal<3;++ordinal) {
            const int mode=(pair%2==0)?ordinal:2-ordinal;
            // BeginScene/EndScene/Clear and readback are equal operations,
            // excluded from submit_us but INCLUDED in complete_us.
            check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
                  "S1 cost clear");
            const auto totalStart=tick();
            check(d->BeginScene(),"S1 cost BeginScene");
            const auto submitStart=tick();
            if(mode==0) {
              for(unsigned draw=0;draw<DrawCount;++draw)ordinary(draw);
            }else if(mode==1) {
              for(unsigned draw=0;draw<DrawCount;++draw) {
                uint32_t count=0;
                const auto& packet=costSingles[draw%2];
                auto outcome=receiver->submit(d.p,Obj,packet.data(),
                    static_cast<uint32_t>(packet.size()),NativeCount,
                    costRefs.data(),costRefCount,batchResults.data(),128,&count);
                require(outcome==ldb_s1v5::Status::Ok && count==NativeCount,
                        "S1 cost single native batch failure");
                for(uint32_t n=0;n<count;++n)
                  require(SUCCEEDED(static_cast<HRESULT>(
                       batchResults[n].hresult)),"S1 cost batch HRESULT failure");
              }
            }else {
              for(auto& packet:grouped) {
                uint32_t count=0;
                auto outcome=receiver->submit(d.p,Obj,packet.data(),
                    static_cast<uint32_t>(packet.size()),GroupRecords,
                    costRefs.data(),costRefCount,
                    batchResults.data(),128,&count);
                require(outcome==ldb_s1v5::Status::Ok && count==GroupRecords,
                        "S1 cost 8-Draw native group failure");
                for(uint32_t n=0;n<count;++n)
                  require(SUCCEEDED(static_cast<HRESULT>(
                       batchResults[n].hresult)),"S1 cost group HRESULT failure");
              }
            }
            const auto submitEnd=tick();
            check(d->EndScene(),"S1 cost EndScene");
            const auto currentPixels=pixels(d.p,rt.p,sys.p);
            const auto completeEnd=tick();
            if(pair==-1) {
              warmupPixels[mode]=currentPixels;
            }else {
              require(currentPixels==warmupPixels[0],
                      "S1 cost modes must produce identical full-frame pixels");
            }
            if(pair>=0) {
              const double submitUs=elapsed(submitStart,submitEnd);
              const double completeUs=elapsed(totalStart,completeEnd);
              submissionSamples[mode].push_back(submitUs);
              completeSamples[mode].push_back(completeUs);
              std::printf("S1_LOCAL_DXVK_COST_SAMPLE mode=%s pair=%d "
                 "draws=%u submit_us=%.2f complete_us=%.2f "
                 "scope=x64_local_only%s\n",
                 labels[mode],pair,DrawCount,submitUs,completeUs,
                 churnMode?" workload=churn":"");
            }
          }
          if(pair==-1) {
            require(warmupPixels[0]==warmupPixels[1] &&
                    warmupPixels[0]==warmupPixels[2],
                    "S1 cost modes disagree on warmup full-frame pixels");
            if(churnMode)
              require(warmupPixels[0]!=baseline,
                      "S1 real texture and constants churn had no raster effect");
          }
        }
        auto median=[](std::vector<double> values) {
          require(!values.empty(),"S1 benchmark sample missing");
          std::sort(values.begin(),values.end());
          const size_t size=values.size();
          return size%2?values[size/2]:
             (values[size/2-1]+values[size/2])*0.5;
        };
        std::printf("S1_LOCAL_DXVK_COST_MEDIANS "
          "samples=6 draws_per_sample=%u "
          "scalar_submit_us=%.2f native14_submit_us=%.2f "
          "native112_submit_us=%.2f "
          "scalar_complete_us=%.2f native14_complete_us=%.2f "
          "native112_complete_us=%.2f "
          "scope=x64_only_no_game_fps_no_ipc%s\n",
          DrawCount,median(submissionSamples[0]),
          median(submissionSamples[1]),median(submissionSamples[2]),
          median(completeSamples[0]),median(completeSamples[1]),
          median(completeSamples[2]),churnMode?" workload=churn":"");
      }
      check(d->SetTexture(0,nullptr),"S1 combo unbind texture before release");
      check(d->SetVertexShader(nullptr),"S1 combo unbind VS before release");
      check(d->SetPixelShader(nullptr),"S1 combo unbind PS before release");
      check(d->SetStreamSource(0,nullptr,0,0),"S1 combo unbind VB before release");
      check(d->SetIndices(nullptr),"S1 combo unbind IB before release");
      unsigned colored=0;uint64_t hash=14695981039346656037ull;
      for(uint32_t px:direct){
        if(px!=Background)++colored;
        hash=(hash^px)*1099511628211ull;
      }
      require(colored>500 && colored<Side*Side/2,
              "S1 combo did not render textured programmable triangle");
      std::printf("S1_REAL_DXVK_V5_TEXTURE_SHADER_COMBO_PARITY_PASS "
           "cycle=%u colored=%u hash=%016llx\n",
           cycle,colored,static_cast<unsigned long long>(hash));
    }
    std::puts("S1_REAL_DXVK_V5_TEXTURE_SHADER_FLOAT_NEGATIVE_CONTROLS_PASS");
  }
  DestroyWindow(win);
  vsCode.p->Release();vsCode.p=nullptr;
  psCode.p->Release();psCode.p=nullptr;
  FreeLibrary(compilerDll);
}
} // namespace

int wmain(int argc,wchar_t** argv){
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try{
    require(argc==2 || (argc==3 &&
            (lstrcmpW(argv[2],L"--local-cost")==0 ||
             lstrcmpW(argv[2],L"--local-cost-churn")==0 ||
             lstrcmpW(argv[2],L"--local-cost-mt")==0 ||
             lstrcmpW(argv[2],L"--local-cost-churn-mt")==0)),
      "S1 expects DLL and --local-cost[-churn][-mt]");
    HMODULE module=LoadLibraryExW(argv[1],nullptr,
       LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(module!=nullptr,"S1 actual DXVK DLL could not load");
    run(module,argc==3,
        argc==3 && (lstrcmpW(argv[2],L"--local-cost-churn")==0 ||
                    lstrcmpW(argv[2],L"--local-cost-churn-mt")==0),
        argc==3 && (lstrcmpW(argv[2],L"--local-cost-mt")==0 ||
                    lstrcmpW(argv[2],L"--local-cost-churn-mt")==0));
    FreeLibrary(module);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"S1_V5_TEXTURE_SHADER_COMBO_FAIL %s win32=%lu\n",
       e.what(),GetLastError());
    return 1;
  }
}

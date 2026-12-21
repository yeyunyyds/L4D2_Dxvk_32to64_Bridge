// SPDX-License-Identifier: MIT
// S1 2.0: real DXVK v5 VS/PS constants across StateBlock Capture/Apply and
// actual D3D9 Reset; preserve independent v3/v4/v5 exports and pixel parity.
// HLSL is compiled on the Windows CI runner by the system D3DCompiler.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <d3dcompiler.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>
#include "s1_v5_shader_receiver.h"

namespace {
template<class T>struct Com {
  T* p=nullptr;
  ~Com() { if(p)p->Release(); }
  T** out() {return &p;}
  T* operator->() const{return p;}
  Com()=default;
  Com(const Com&)=delete;
  Com& operator=(const Com&)=delete;
};
void require(bool pass,const char* reason) {
  if(!pass)throw std::runtime_error(reason);
}
void check(HRESULT h,const char* why) {
  if(FAILED(h)) {
    std::fprintf(stderr,"C58_COM_ERROR reason=%s hr=0x%08lx\n",
                 why,static_cast<unsigned long>(h));
    throw std::runtime_error(why);
  }
}
struct Vertex {
  float pos[4];
  float color[4];
};
const Vertex Triangle[3]{
  {{-.8f,-.8f,.5f,1.f},{.1f,.8f,.25f,1.f}},
  {{0.f,.8f,.5f,1.f},{.9f,.3f,.15f,1.f}},
  {{.8f,-.8f,.5f,1.f},{.25f,.15f,.95f,1.f}}
};
const uint16_t Indices[3]{0,1,2};
constexpr UINT Side=128;
constexpr uint32_t Object=101;
constexpr D3DCOLOR Background=D3DCOLOR_ARGB(255,2,4,6);
const char* VertexHlsl=R"(
  struct In {float4 position: POSITION0; float4 color: COLOR0;};
  struct Out {float4 position: POSITION0; float4 color: COLOR0;};
  float4 offset : register(c5);
  Out main(In i) {Out o; o.position=i.position+offset; o.color=i.color; return o;}
)";
const char* PixelHlsl=R"(
  float4 tint : register(c2);
  float4 main(float4 color: COLOR0): COLOR0 {return color*tint;}
)";
using CompileProc=decltype(&D3DCompile);
void compile(CompileProc compileFn,const char* source,const char* profile,
             Com<ID3DBlob>& code) {
  Com<ID3DBlob> errors;
  const auto hr=compileFn(source,std::strlen(source),"c58-inline-hlsl",
      nullptr,nullptr,"main",profile,D3DCOMPILE_OPTIMIZATION_LEVEL3,
      0,code.out(),errors.out());
  if(FAILED(hr)&&errors.p)
    std::fprintf(stderr,"C58_HLSL_ERROR %s: %.*s\n",profile,
                 static_cast<int>(errors->GetBufferSize()),
                 static_cast<const char*>(errors->GetBufferPointer()));
  check(hr,"D3DCompile actual VS/PS bytecode");
}
void upload(IDirect3DVertexBuffer9* vb) {
  void* p=nullptr;
  check(vb->Lock(0,0,&p,0),"VB Lock");
  std::memcpy(p,Triangle,sizeof(Triangle));
  check(vb->Unlock(),"VB Unlock");
}
void upload(IDirect3DIndexBuffer9* ib) {
  void* p=nullptr;
  check(ib->Lock(0,0,&p,0),"IB Lock");
  std::memcpy(p,Indices,sizeof(Indices));
  check(ib->Unlock(),"IB Unlock");
}
void add(std::vector<uint8_t>& b,uint16_t op,uint32_t& uid,
         std::initializer_list<uint32_t> fields) {
  require(fields.size()==ldb_c51::words(op),"Native width mismatch");
  const ldb_c51::Record rec{op,ldb_c45::NativeLane,uid++,Object,
                            static_cast<uint32_t>(4*fields.size())};
  const size_t off=b.size();
  b.resize(off+sizeof(rec)+fields.size()*4);
  std::memcpy(b.data()+off,&rec,sizeof(rec));
  std::memcpy(b.data()+off+sizeof(rec),fields.begin(),fields.size()*4);
}
void addConstant(std::vector<uint8_t>& b,uint16_t op,uint32_t& uid,
                 uint32_t reg,const float data[4]) {
  require(ldb_s1v5::isConst(op),"S1 v5 float constant opcode");
  const ldb_s1v5::Record rec{op,ldb_c45::NativeLane,uid++,Object,24};
  const size_t off=b.size();
  b.resize(off+sizeof(rec)+24);
  const uint32_t prefix[2]{reg,1};
  std::memcpy(b.data()+off,&rec,sizeof(rec));
  std::memcpy(b.data()+off+sizeof(rec),prefix,8);
  std::memcpy(b.data()+off+sizeof(rec)+8,data,16);
}
void addConstantRange(std::vector<uint8_t>& b,uint16_t op,
                      uint32_t& uid,uint32_t start,
                      const float* values,uint32_t count) {
  require(ldb_s1v5::isConst(op) && values && count &&
          count<=ldb_s1v5::MaxConstVec,
          "S1 bounded native shader constant range required");
  const uint32_t size=8+16*count;
  const ldb_s1v5::Record header{op,ldb_c45::NativeLane,uid++,Object,size};
  const size_t at=b.size();
  b.resize(at+sizeof(header)+size);
  const uint32_t prefix[2]{start,count};
  std::memcpy(b.data()+at,&header,sizeof(header));
  std::memcpy(b.data()+at+sizeof(header),prefix,8);
  std::memcpy(b.data()+at+sizeof(header)+8,values,16*count);
}
std::vector<uint32_t> pixels(IDirect3DDevice9* device,
                             IDirect3DSurface9* rt,IDirect3DSurface9* sys) {
  check(device->GetRenderTargetData(rt,sys),"GetRenderTargetData");
  D3DLOCKED_RECT locked{};
  check(sys->LockRect(&locked,nullptr,D3DLOCK_READONLY),"Sysmem LockRect");
  std::vector<uint32_t> output(Side*Side);
  for(UINT i=0;i<Side;++i)
    std::memcpy(output.data()+i*Side,
      static_cast<const uint8_t*>(locked.pBits)+locked.Pitch*i,Side*4);
  check(sys->UnlockRect(),"Sysmem UnlockRect");
  return output;
}
void run(HMODULE module) {
  auto query=reinterpret_cast<ldb_s1v5::QueryV5>(
    GetProcAddress(module,"LdbDxvkQueryShaderTextureDrawBatchV5"));
  require(query!=nullptr,"C58 missing real DXVK v3 export");
  auto* receiver=query(ldb_s1v5::Abi,ldb_s1v5::Fingerprint);
  require(ldb_s1v5::compatible(receiver),"S1 v5 ABI incompatible");
  auto create=reinterpret_cast<IDirect3D9*(WINAPI*)(UINT)>(
    GetProcAddress(module,"Direct3DCreate9"));
  require(create!=nullptr,"C58 no DXVK D3D9 factory");
  HMODULE compiler=LoadLibraryW(L"d3dcompiler_47.dll");
  require(compiler!=nullptr,"C58 Windows SDK d3dcompiler_47.dll unavailable");
  auto compileFn=reinterpret_cast<CompileProc>(
    GetProcAddress(compiler,"D3DCompile"));
  require(compileFn!=nullptr,"C58 D3DCompile export unavailable");
  Com<ID3DBlob> vsCode,psCode;
  compile(compileFn,VertexHlsl,"vs_3_0",vsCode);
  compile(compileFn,PixelHlsl,"ps_3_0",psCode);
  HWND win=CreateWindowA("STATIC","C58 live DXVK v3 VS+PS",
                         WS_OVERLAPPEDWINDOW,0,0,Side,Side,nullptr,
                         nullptr,GetModuleHandleA(nullptr),nullptr);
  require(win!=nullptr,"C58 CreateWindow failed");
  ShowWindow(win,SW_SHOW);
  {
    Com<IDirect3D9> api;
    api.p=create(D3D_SDK_VERSION);
    require(api.p!=nullptr,"C58 Create D3D9");
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;
    pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=Side;pp.BackBufferHeight=Side;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.hDeviceWindow=win;
    pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> d;
    check(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,win,
          D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,d.out()),
          "C58 real customized DXVK D3D9 CreateDevice");
    Com<IDirect3DSurface9> rt,sys;
    check(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
          D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),"C58 RT");
    check(d->SetRenderTarget(0,rt.p),"C58 bind RT");
    check(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
          D3DPOOL_SYSTEMMEM,sys.out(),nullptr),"C58 readback surface");
    const D3DVERTEXELEMENT9 declaration[]{
      {0,0,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_POSITION,0},
      {0,16,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_COLOR,0},
      D3DDECL_END()
    };
    Com<IDirect3DVertexDeclaration9> decl;
    check(d->CreateVertexDeclaration(declaration,decl.out()),
          "C58 programmable vertex declaration");
    check(d->SetVertexDeclaration(decl.p),"C58 SetVertexDeclaration");
    for(unsigned cycle=0;cycle<4;++cycle) {
      {
      // All four D3DPOOL_DEFAULT and shader COM objects are NEW on
      // each cycle. Reuse the SAME Native resource numbers (21,22,31,32)
      // to detect incorrectly retained lookup or QI pointers.
      Com<IDirect3DVertexBuffer9> vb;
      Com<IDirect3DIndexBuffer9> ib;
      Com<IDirect3DVertexShader9> vs;
      Com<IDirect3DPixelShader9> ps;
      check(d->CreateVertexBuffer(sizeof(Triangle),0,0,
            D3DPOOL_DEFAULT,vb.out(),nullptr),"C58 VB create");
      check(d->CreateIndexBuffer(sizeof(Indices),0,D3DFMT_INDEX16,
            D3DPOOL_DEFAULT,ib.out(),nullptr),"C58 IB create");
      upload(vb.p);upload(ib.p);
      check(d->CreateVertexShader(
            reinterpret_cast<const DWORD*>(vsCode->GetBufferPointer()),
            vs.out()),"C58 real nonnull VS create");
      check(d->CreatePixelShader(
            reinterpret_cast<const DWORD*>(psCode->GetBufferPointer()),
            ps.out()),"C58 real nonnull PS create");
      const ldb_c51::ResourceRef refs[]{
        {21,ldb_c51::VertexBuffer,static_cast<IUnknown*>(vb.p)},
        {22,ldb_c51::IndexBuffer,static_cast<IUnknown*>(ib.p)},
        {31,ldb_c51::VertexProgram,static_cast<IUnknown*>(vs.p)},
        {32,ldb_c51::PixelProgram,static_cast<IUnknown*>(ps.p)}
      };
      const float shift[4]={.05f,.0f,.0f,.0f};
      const float tint[4]={1.f,.6f,.4f,1.f};
      uint32_t uid=500+cycle*20;
      std::vector<uint8_t> native;
      add(native,ldb_c50::RenderState,uid,{D3DRS_ZENABLE,FALSE});
      add(native,ldb_c50::RenderState,uid,{D3DRS_CULLMODE,D3DCULL_NONE});
      add(native,ldb_c50::RenderState,uid,{D3DRS_LIGHTING,FALSE});
      add(native,ldb_c50::SamplerState,uid,{0,D3DSAMP_MINFILTER,D3DTEXF_POINT});
      add(native,ldb_c51::StreamSource,uid,{0,21,0,sizeof(Vertex)});
      add(native,ldb_c51::Indices,uid,{22});
      add(native,ldb_c51::VertexShader,uid,{31});
      add(native,ldb_c51::PixelShader,uid,{32});
      addConstant(native,ldb_s1v5::VertexConstF,uid,5,shift);
      addConstant(native,ldb_s1v5::PixelConstF,uid,2,tint);
      add(native,ldb_c50::DrawIndexedPrimitive,uid,{D3DPT_TRIANGLELIST,0,0,3,0,1});
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"C58 baseline clear");
      check(d->BeginScene(),"C58 baseline BeginScene");
      check(d->SetRenderState(D3DRS_ZENABLE,FALSE),"C58 Z");
      check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE),"C58 CULL");
      check(d->SetRenderState(D3DRS_LIGHTING,FALSE),"C58 LIGHT");
      check(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT),"C58 Sampler");
      check(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),"C58 normal VB");
      check(d->SetIndices(ib.p),"C58 normal IB");
      check(d->SetVertexShader(vs.p),"C58 normal VS");
      check(d->SetPixelShader(ps.p),"C58 normal PS");
      // Reference D3D9 baseline; v5 will restore the same constants via receiver.
      check(d->SetVertexShaderConstantF(5,shift,1),"S1 baseline VS c5");
      check(d->SetPixelShaderConstantF(2,tint,1),"S1 baseline PS c2");
      check(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "C58 normal indexed Draw");
      check(d->EndScene(),"C58 baseline EndScene");
      auto baseline=pixels(d.p,rt.p,sys.p);
      // Force a true state difference: without the nonnull DXVK v3
      // binders, the following native Draw must fail the pixel test.
      check(d->SetVertexShader(nullptr),"C58 clear live VS");
      check(d->SetPixelShader(nullptr),"C58 clear live PS");
      check(d->SetStreamSource(0,nullptr,0,0),"C58 clear stream");
      check(d->SetIndices(nullptr),"C58 clear indices");
      // Deliberately perturb both constants; v5 native records MUST restore
      // them, otherwise raster pixel parity must fail.
      const float wrongShift[4]={.5f,0.f,0.f,0.f};
      const float wrongTint[4]={0.f,0.f,0.f,1.f};
      check(d->SetVertexShaderConstantF(5,wrongShift,1),"S1 perturb VS constant");
      check(d->SetPixelShaderConstantF(2,wrongTint,1),"S1 perturb PS constant");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"C58 direct clear");
      check(d->BeginScene(),"C58 direct BeginScene");
      ldb_c51::PerRecordResult results[16]{};
      uint32_t executed=0;
      auto status=receiver->submit(d.p,Object,native.data(),
          static_cast<uint32_t>(native.size()),11,refs,4,results,16,&executed);
      require(status==ldb_s1v5::Status::Ok && executed==11,
              "C58 actual DXVK v3 resource+nonnull VS/PS Draw failed");
      for(uint32_t i=0;i<11;++i)
        require(results[i].uid==500+cycle*20+i &&
                SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
                "C58 per-command UID/HRESULT failed");
      check(d->EndScene(),"C58 direct EndScene");
      auto direct=pixels(d.p,rt.p,sys.p);
      require(direct==baseline,"S1 v5 native VS and PS constant full pixels");
      // Verify D3D9 observable register state matches the native mutation.
      float afterVS[4]{},afterPS[4]{};
      check(d->GetVertexShaderConstantF(5,afterVS,1),"S1 read back VS c5");
      check(d->GetPixelShaderConstantF(2,afterPS,1),"S1 read back PS c2");
      require(std::memcmp(afterVS,shift,16)==0 &&
              std::memcmp(afterPS,tint,16)==0,
              "S1 native v5 constants did not update public D3D9 state");
      // Negative control: patch ONLY the two v5 constant payloads,
      // leaving resource IDs, UID order and the Draw identical.
      auto wrongNative=native;
      size_t cursor=0;
      unsigned modified=0;
      while(cursor<wrongNative.size()) {
        ldb_s1v5::Record h{};
        std::memcpy(&h,wrongNative.data()+cursor,sizeof(h));
        if(h.opcode==ldb_s1v5::VertexConstF ||
           h.opcode==ldb_s1v5::PixelConstF) {
          std::memcpy(wrongNative.data()+cursor+sizeof(h)+8,
            h.opcode==ldb_s1v5::VertexConstF?wrongShift:wrongTint,16);
          ++modified;
        }
        cursor+=sizeof(h)+h.bytes;
      }
      require(modified==2 && cursor==wrongNative.size(),
              "S1 expected two separately encoded constant records");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 negative clear");
      check(d->BeginScene(),"S1 negative BeginScene");
      uint32_t negativeExecuted=0;
      auto negative=receiver->submit(d.p,Object,wrongNative.data(),
          static_cast<uint32_t>(wrongNative.size()),11,refs,4,results,16,
          &negativeExecuted);
      require(negative==ldb_s1v5::Status::Ok && negativeExecuted==11,
              "S1 wrong native v5 shader constant draw failed");
      check(d->EndScene(),"S1 negative EndScene");
      require(pixels(d.p,rt.p,sys.p)!=baseline,
              "S1 v5 constant mutation is not visible in rendered pixels");
      // Adversarial preflight matrix: every case has an earlier native
      // RenderState record that would be observable if execution started.
      // The state is deliberately different from the batch's first record.
      auto rejectedCase=[&](const std::vector<uint8_t>& sample,
                            uint32_t declaredCount,
                            const char* label) {
        check(d->SetRenderState(D3DRS_ZENABLE,TRUE),
              "S1 set state before refused native batch");
        uint32_t attempted=999u;
        const auto rejected=receiver->submit(d.p,Object,sample.data(),
            static_cast<uint32_t>(sample.size()),declaredCount,
            refs,4,results,16,&attempted);
        require(rejected==ldb_s1v5::Status::Unsupported && attempted==0,
                label);
        DWORD zEnable=0;
        check(d->GetRenderState(D3DRS_ZENABLE,&zEnable),
              "S1 read back Z state after rejected native batch");
        require(zEnable==TRUE,"S1 rejected native batch modified prior state");
        float v[4]{},p[4]{};
        check(d->GetVertexShaderConstantF(5,v,1),
              "S1 rejected native batch VS readback");
        check(d->GetPixelShaderConstantF(2,p,1),
              "S1 rejected native batch PS readback");
        require(std::memcmp(v,wrongShift,16)==0 &&
                std::memcmp(p,wrongTint,16)==0,
                "S1 rejected native batch modified shader constants");
      };
      // Locate the two float constant packets without assuming adjacency.
      auto recordOffset=[&](uint16_t opcode)->size_t {
        size_t position=0;
        while(position<native.size()) {
          ldb_s1v5::Record header{};
          std::memcpy(&header,native.data()+position,sizeof(header));
          if(header.opcode==opcode)return position;
          position+=sizeof(header)+header.bytes;
        }
        throw std::runtime_error("S1 missing original float constant record");
      };
      const size_t vsOffset=recordOffset(ldb_s1v5::VertexConstF);
      const size_t psOffset=recordOffset(ldb_s1v5::PixelConstF);
      auto invalidU32=[&](size_t packet,size_t argument,uint32_t value,
                          const char* description) {
        auto bad=native;
        std::memcpy(bad.data()+packet+sizeof(ldb_s1v5::Record)+argument,
                    &value,sizeof(value));
        rejectedCase(bad,11,description);
      };
      invalidU32(vsOffset,4,0u,"S1 rejects empty native VS constants");
      invalidU32(vsOffset,4,2u,"S1 rejects truncated native VS constants");
      invalidU32(vsOffset,4,15u,"S1 rejects oversized native VS constants");
      invalidU32(vsOffset,0,0xffffffffu,
                 "S1 rejects overflow native VS constant start");
      invalidU32(vsOffset,0,256u,
                 "S1 rejects native VS constant beyond conservative cap");
      invalidU32(psOffset,0,224u,
                 "S1 rejects native PS constant beyond conservative cap");
      auto badHeader=native;
      ldb_s1v5::Record wrongObject{};
      std::memcpy(&wrongObject,badHeader.data(),sizeof(wrongObject));
      wrongObject.object^=0x40000000u;
      std::memcpy(badHeader.data(),&wrongObject,sizeof(wrongObject));
      rejectedCase(badHeader,11,
                   "S1 rejects object mismatch before prefix effects");
      badHeader=native;
      ldb_s1v5::Record badLength{};
      std::memcpy(&badLength,badHeader.data()+vsOffset,sizeof(badLength));
      badLength.bytes=23; // unaligned, truncated native float4 payload
      std::memcpy(badHeader.data()+vsOffset,&badLength,sizeof(badLength));
      rejectedCase(badHeader,11,
                   "S1 rejects misaligned float payload before prefix effects");
      badHeader=native;
      badHeader.push_back(0x5au);
      rejectedCase(badHeader,11,
                   "S1 rejects trailing garbage before prefix effects");
      std::printf("S1_REAL_DXVK_V5_ADVERSARIAL_ZERO_SIDE_EFFECT_PASS "
                  "cycle=%u cases=9\\n",cycle);
      // S1 2.0: preserve overlapping shader constant write order inside
      // one DXVK-locked batch, including a maximum-sized native record.
      // The 14-vector c5..c18 upload deliberately puts the WRONG value at
      // c5; a later c5 overwrite must win before Draw, while c18 survives.
      float span[4*ldb_s1v5::MaxConstVec]{};
      for(uint32_t r=0;r<ldb_s1v5::MaxConstVec;++r) {
        span[r*4]=static_cast<float>(r+1)/32.f;
        span[r*4+3]=1.f;
      }
      std::memcpy(span,wrongShift,16);
      uint32_t overlapUid=700+cycle*32;
      std::vector<uint8_t> overlap;
      add(overlap,ldb_c50::RenderState,overlapUid,{D3DRS_ZENABLE,FALSE});
      add(overlap,ldb_c50::RenderState,overlapUid,{D3DRS_CULLMODE,D3DCULL_NONE});
      add(overlap,ldb_c50::RenderState,overlapUid,{D3DRS_LIGHTING,FALSE});
      add(overlap,ldb_c50::SamplerState,overlapUid,{0,D3DSAMP_MINFILTER,D3DTEXF_POINT});
      add(overlap,ldb_c51::StreamSource,overlapUid,{0,21,0,sizeof(Vertex)});
      add(overlap,ldb_c51::Indices,overlapUid,{22});
      add(overlap,ldb_c51::VertexShader,overlapUid,{31});
      add(overlap,ldb_c51::PixelShader,overlapUid,{32});
      addConstantRange(overlap,ldb_s1v5::VertexConstF,overlapUid,
                       5,span,ldb_s1v5::MaxConstVec);
      addConstant(overlap,ldb_s1v5::VertexConstF,overlapUid,5,shift);
      addConstant(overlap,ldb_s1v5::PixelConstF,overlapUid,2,tint);
      add(overlap,ldb_c50::DrawIndexedPrimitive,overlapUid,
          {D3DPT_TRIANGLELIST,0,0,3,0,1});
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 max-vector-overlap clear");
      check(d->BeginScene(),"S1 max-vector-overlap begin");
      uint32_t overlapExecuted=0;
      const auto overlapStatus=receiver->submit(d.p,Object,overlap.data(),
          static_cast<uint32_t>(overlap.size()),12,refs,4,results,16,
          &overlapExecuted);
      require(overlapStatus==ldb_s1v5::Status::Ok && overlapExecuted==12,
              "S1 maximum-range and overlapping native VS constants failed");
      for(uint32_t i=0;i<12;++i)
        require(results[i].uid==700+cycle*32+i &&
                SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
                "S1 bounded overlap UID/HRESULT mismatch");
      check(d->EndScene(),"S1 max-vector-overlap end");
      require(pixels(d.p,rt.p,sys.p)==baseline,
              "S1 overlapping native shader constants changed final pixels");
      float finalC5[4]{},finalC18[4]{};
      check(d->GetVertexShaderConstantF(5,finalC5,1),
            "S1 overlap c5 readback");
      check(d->GetVertexShaderConstantF(18,finalC18,1),
            "S1 overlap c18 readback");
      require(std::memcmp(finalC5,shift,16)==0 &&
              std::memcmp(finalC18,span+13*4,16)==0,
              "S1 ordered overlap or last vector was not preserved");
      // Restore the deliberate wrong-value sentinel for the subsequent
      // malformed-preflight and no-partial-state tests.
      check(d->SetVertexShaderConstantF(5,wrongShift,1),
            "S1 restore wrong VS sentinel after overlapping test");
      check(d->SetPixelShaderConstantF(2,wrongTint,1),
            "S1 restore wrong PS sentinel after overlapping test");
      std::printf("S1_REAL_DXVK_V5_CONST_OVERLAP_MAX14_PASS cycle=%u\\n",cycle);
      // A tampered constant count must be rejected BEFORE the first opcode.
      auto malformed=native;
      cursor=0;
      bool modifiedCount=false;
      while(cursor<malformed.size()) {
        ldb_s1v5::Record h{};
        std::memcpy(&h,malformed.data()+cursor,sizeof(h));
        if(h.opcode==ldb_s1v5::VertexConstF) {
          const uint32_t zero=0;
          std::memcpy(malformed.data()+cursor+sizeof(h)+4,&zero,4);
          modifiedCount=true;
          break;
        }
        cursor+=sizeof(h)+h.bytes;
      }
      require(modifiedCount,"S1 missing VS constant record for malformed gate");
      uint32_t rejectedMalformed=123;
      auto badConstant=receiver->submit(d.p,Object,malformed.data(),
          static_cast<uint32_t>(malformed.size()),11,refs,4,results,16,
          &rejectedMalformed);
      require(badConstant==ldb_s1v5::Status::Unsupported &&
              rejectedMalformed==0,
              "S1 malformed shader constant count caused partial execution");
      unsigned painted=0;
      std::uint64_t hash=14695981039346656037ull;
      for(const uint32_t pixel:direct) {
        if(pixel!=Background)++painted;
        hash=(hash^pixel)*1099511628211ull;
      }
      require(painted>500 && painted<Side*Side/2,
              "C58 programmable pipeline did not draw triangle");
      // A typed mislabel must be fully rejected before any state change.
      ldb_c51::ResourceRef wrong[4]{refs[0],refs[1],refs[2],refs[3]};
      wrong[3].kind=ldb_c51::VertexProgram;
      uint32_t rejectedExecuted=99;
      const auto bad=receiver->submit(d.p,Object,native.data(),
         static_cast<uint32_t>(native.size()),11,wrong,4,results,16,
         &rejectedExecuted);
      require(bad==ldb_s1v5::Status::Unsupported && rejectedExecuted==0,
              "C58 nonnull PS wrong-kind preflight not rejected");
      // Two Draws in ONE direct v5 submit: stage mutations between Draws
      // must affect only the later Draw. This is a real contiguous execution
      // interval, not merely two independent batches or two synthetic UIDs.
      const float secondShift[4]={-.36f,0.f,0.f,0.f};
      const float secondTint[4]={.15f,.95f,.35f,1.f};
      auto twoDraws=native;
      uint32_t laterUid=900+cycle*20;
      addConstant(twoDraws,ldb_s1v5::VertexConstF,laterUid,5,secondShift);
      addConstant(twoDraws,ldb_s1v5::PixelConstF,laterUid,2,secondTint);
      add(twoDraws,ldb_c50::DrawIndexedPrimitive,laterUid,
          {D3DPT_TRIANGLELIST,0,0,3,0,1});
      require(laterUid==903+cycle*20,"S1 two-Draw UID drift");
      check(d->SetVertexShader(vs.p),"S1 ordinary 2Draw VS");
      check(d->SetPixelShader(ps.p),"S1 ordinary 2Draw PS");
      check(d->SetStreamSource(0,vb.p,0,sizeof(Vertex)),
            "S1 ordinary 2Draw VB");
      check(d->SetIndices(ib.p),"S1 ordinary 2Draw IB");
      check(d->SetVertexShaderConstantF(5,shift,1),
            "S1 ordinary 2Draw first VS constants");
      check(d->SetPixelShaderConstantF(2,tint,1),
            "S1 ordinary 2Draw first PS constants");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 ordinary 2Draw clear");
      check(d->BeginScene(),"S1 ordinary 2Draw begin");
      check(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "S1 ordinary 2Draw first Draw");
      check(d->SetVertexShaderConstantF(5,secondShift,1),
            "S1 ordinary 2Draw second VS constants");
      check(d->SetPixelShaderConstantF(2,secondTint,1),
            "S1 ordinary 2Draw second PS constants");
      check(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),
            "S1 ordinary 2Draw second Draw");
      check(d->EndScene(),"S1 ordinary 2Draw end");
      const auto referenceTwo=pixels(d.p,rt.p,sys.p);
      require(referenceTwo!=baseline,
              "S1 second Draw had no pixel impact");
      check(d->SetVertexShaderConstantF(5,wrongShift,1),
            "S1 2Draw wrong VS prestate");
      check(d->SetPixelShaderConstantF(2,wrongTint,1),
            "S1 2Draw wrong PS prestate");
      check(d->SetVertexShader(nullptr),"S1 2Draw clear VS");
      check(d->SetPixelShader(nullptr),"S1 2Draw clear PS");
      check(d->SetStreamSource(0,nullptr,0,0),"S1 2Draw clear VB");
      check(d->SetIndices(nullptr),"S1 2Draw clear IB");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 direct 2Draw clear");
      check(d->BeginScene(),"S1 direct 2Draw begin");
      uint32_t twoExecuted=0;
      const auto twoStatus=receiver->submit(d.p,Object,twoDraws.data(),
            static_cast<uint32_t>(twoDraws.size()),14,refs,4,
            results,16,&twoExecuted);
      require(twoStatus==ldb_s1v5::Status::Ok && twoExecuted==14,
              "S1 contiguous v5 two Draws did not both execute");
      for(unsigned i=0;i<14;++i) {
        const uint32_t expectedUid=i<11?500+cycle*20+i:
            900+cycle*20+(i-11);
        require(results[i].uid==expectedUid &&
                SUCCEEDED(static_cast<HRESULT>(results[i].hresult)),
                "S1 two-Draw UID/HRESULT mismatch");
      }
      check(d->EndScene(),"S1 direct 2Draw end");
      require(pixels(d.p,rt.p,sys.p)==referenceTwo,
              "S1 direct two Draws with interleaved shader constants pixels");
      std::printf("S1_REAL_DXVK_V5_CONTIGUOUS_TWO_DRAW_PARITY_PASS cycle=%u\n",
                  cycle);
      // StateBlock is an ordered scalar fence. It captures VS/PS constants
      // and RenderState as ordinary D3D9 state; neither StateBlock Capture
      // nor Apply is falsely encoded as a direct v5 command.
      check(d->SetVertexShaderConstantF(5,shift,1),
            "S1 set captured VS constant");
      check(d->SetPixelShaderConstantF(2,tint,1),
            "S1 set captured PS constant");
      check(d->SetRenderState(D3DRS_COLORWRITEENABLE,0xf),
            "S1 pre capture normal colorwrite");
      Com<IDirect3DStateBlock9> stateBlock;
      check(d->CreateStateBlock(D3DSBT_ALL,stateBlock.out()),
            "S1 full StateBlock creation");
      check(d->SetVertexShaderConstantF(5,wrongShift,1),
            "S1 mutate VS before Apply");
      check(d->SetPixelShaderConstantF(2,wrongTint,1),
            "S1 mutate PS before Apply");
      check(d->SetRenderState(D3DRS_COLORWRITEENABLE,0),
            "S1 mutate colorwrite before Apply");
      check(stateBlock->Apply(),"S1 StateBlock Apply before native v5");
      float restoredVS[4]{},restoredPS[4]{};
      check(d->GetVertexShaderConstantF(5,restoredVS,1),
            "S1 StateBlock VS getter");
      check(d->GetPixelShaderConstantF(2,restoredPS,1),
            "S1 StateBlock PS getter");
      DWORD colorwrite=0;
      check(d->GetRenderState(D3DRS_COLORWRITEENABLE,&colorwrite),
            "S1 StateBlock colorwrite getter");
      require(std::memcmp(restoredVS,shift,16)==0 &&
              std::memcmp(restoredPS,tint,16)==0 && colorwrite==0xf,
              "S1 StateBlock Apply did not restore native-visible VS/PS values");
      // Construct the same native resource-bind/Draw batch, but REMOVE
      // float constant records. It can only render the baseline if the
      // StateBlock restoration remains visible through the direct receiver.
      std::vector<uint8_t> withoutConstants;
      size_t walker=0;
      unsigned recordCount=0;
      while(walker<native.size()) {
        ldb_s1v5::Record header{};
        std::memcpy(&header,native.data()+walker,sizeof(header));
        const size_t end=walker+sizeof(header)+header.bytes;
        require(end<=native.size(),"S1 invalid native source record boundary");
        if(!ldb_s1v5::isConst(header.opcode)) {
          withoutConstants.insert(withoutConstants.end(),
                                  native.begin()+walker,native.begin()+end);
          ++recordCount;
        }
        walker=end;
      }
      require(recordCount==9 && walker==native.size(),
              "S1 StateBlock direct batch must contain 9 non-constant records");
      // Direct still must bind objects; we deliberately unbind them before
      // capture-based Draw. No constant write occurs in this native batch.
      check(d->SetVertexShader(nullptr),"S1 unbind VS after StateBlock");
      check(d->SetPixelShader(nullptr),"S1 unbind PS after StateBlock");
      check(d->SetStreamSource(0,nullptr,0,0),"S1 unbind stream after block");
      check(d->SetIndices(nullptr),"S1 unbind IB after block");
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 stateblock/direct clear");
      check(d->BeginScene(),"S1 stateblock/direct begin");
      uint32_t blockExecuted=0;
      const auto blockStatus=receiver->submit(d.p,Object,
            withoutConstants.data(),static_cast<uint32_t>(withoutConstants.size()),
            recordCount,refs,4,results,16,&blockExecuted);
      require(blockStatus==ldb_s1v5::Status::Ok && blockExecuted==recordCount,
              "S1 v5 Draw without constants failed after StateBlock Apply");
      check(d->EndScene(),"S1 stateblock/direct end");
      require(pixels(d.p,rt.p,sys.p)==baseline,
              "S1 StateBlock restored constants were invisible to native Draw");
      // Capture() overwrites the saved state. Verify a new wrong-value
      // snapshot is observable, including constants; then Apply restores.
      check(d->SetVertexShaderConstantF(5,wrongShift,1),
            "S1 wrong VS before StateBlock Capture");
      check(d->SetPixelShaderConstantF(2,wrongTint,1),
            "S1 wrong PS before StateBlock Capture");
      check(stateBlock->Capture(),"S1 capture modified shader constants");
      check(d->SetVertexShaderConstantF(5,shift,1),
            "S1 normal VS before applying captured wrong");
      check(d->SetPixelShaderConstantF(2,tint,1),
            "S1 normal PS before applying captured wrong");
      check(stateBlock->Apply(),"S1 Apply recaptured constants");
      check(d->GetVertexShaderConstantF(5,restoredVS,1),
            "S1 recaptured VS getter");
      check(d->GetPixelShaderConstantF(2,restoredPS,1),
            "S1 recaptured PS getter");
      require(std::memcmp(restoredVS,wrongShift,16)==0 &&
              std::memcmp(restoredPS,wrongTint,16)==0,
              "S1 StateBlock Capture failed VS/PS constant override");
      // Full v5 batch restores correct constants and Draw even after a
      // StateBlock Capture/Apply boundary.
      check(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),
            "S1 post Capture/Apply clear");
      check(d->BeginScene(),"S1 post Capture/Apply begin");
      uint32_t reenterExecuted=0;
      const auto reenter=receiver->submit(d.p,Object,native.data(),
          static_cast<uint32_t>(native.size()),11,refs,4,
          results,16,&reenterExecuted);
      require(reenter==ldb_s1v5::Status::Ok && reenterExecuted==11,
              "S1 v5 re-entry after StateBlock Capture/Apply failed");
      check(d->EndScene(),"S1 post Capture/Apply end");
      require(pixels(d.p,rt.p,sys.p)==baseline,
              "S1 StateBlock Capture/Apply -> native v5 pixels diverged");
      std::printf("S1_REAL_DXVK_V5_STATEBLOCK_CAPTURE_APPLY_PARITY_PASS cycle=%u\n",
                  cycle);
      std::printf("S1_REAL_DXVK_V5_DIRECT_SHADER_CONSTANT_PIXEL_PARITY_PASS "
                  "cycle=%u colored=%u hash=%016llx\n",
                  cycle,painted,static_cast<unsigned long long>(hash));
      check(d->SetVertexShader(nullptr),"C58 end unbind VS");
      check(d->SetPixelShader(nullptr),"C58 end unbind PS");
      check(d->SetStreamSource(0,nullptr,0,0),"C58 end unbind VB");
      check(d->SetIndices(nullptr),"C58 end unbind IB");
      } // Release all per-cycle D3DPOOL_DEFAULT resources and StateBlocks.
      if(cycle==1) {
        // Real Reset on the SAME device (not constructing a fresh device).
        // Drop every external default-pool surface and vertex declaration.
        Com<IDirect3DSurface9> backBuffer;
        check(d->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,backBuffer.out()),
              "S1 acquire implicit target before Reset");
        check(d->SetRenderTarget(0,backBuffer.p),
              "S1 restore implicit backbuffer before Reset");
        backBuffer.p->Release();backBuffer.p=nullptr;
        check(d->SetVertexDeclaration(nullptr),
              "S1 unbind vertex declaration before Reset");
        rt.p->Release();rt.p=nullptr;
        sys.p->Release();sys.p=nullptr;
        decl.p->Release();decl.p=nullptr;
        check(d->Reset(&pp),"S1 genuine D3D9 device Reset");
        check(d->CreateRenderTarget(Side,Side,D3DFMT_A8R8G8B8,
              D3DMULTISAMPLE_NONE,0,FALSE,rt.out(),nullptr),
              "S1 recreate RT after Reset");
        check(d->SetRenderTarget(0,rt.p),
              "S1 rebind RT after Reset");
        check(d->CreateOffscreenPlainSurface(Side,Side,D3DFMT_A8R8G8B8,
              D3DPOOL_SYSTEMMEM,sys.out(),nullptr),
              "S1 recreate readback after Reset");
        check(d->CreateVertexDeclaration(declaration,decl.out()),
              "S1 recreate vertex decl after Reset");
        check(d->SetVertexDeclaration(decl.p),
              "S1 rebind vertex decl after Reset");
        std::puts("S1_REAL_DXVK_V5_ACTUAL_D3D9_RESET_PASS after_cycle=1");
      }
    }
    std::puts("S1_REAL_DXVK_V5_SHADER_CONSTANT_NEGATIVE_CONTROL_PASS");
  }
  DestroyWindow(win);
  // ID3DBlob owns D3DCompiler's vtable code. Release the COM objects
  // BEFORE unloading their implementation DLL.
  vsCode.p->Release();vsCode.p=nullptr;
  psCode.p->Release();psCode.p=nullptr;
  FreeLibrary(compiler);
}
}
int wmain(int argc,wchar_t** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  try {
    if(argc==2 && lstrcmpW(argv[1],L"--compile-hlsl-only")==0) {
      HMODULE compiler=LoadLibraryW(L"d3dcompiler_47.dll");
      require(compiler!=nullptr,"C58 x64 D3DCompiler47 missing");
      auto fn=reinterpret_cast<CompileProc>(GetProcAddress(compiler,"D3DCompile"));
      require(fn!=nullptr,"C58 x64 D3DCompile unavailable");
      Com<ID3DBlob> vsCode,psCode;
      compile(fn,VertexHlsl,"vs_3_0",vsCode);
      compile(fn,PixelHlsl,"ps_3_0",psCode);
      vsCode.p->Release();vsCode.p=nullptr;
      psCode.p->Release();psCode.p=nullptr;
      FreeLibrary(compiler);
      std::puts("C58_HLSL_VS3_PS3_REAL_COMPILER_PASS");
      return 0;
    }
    require(argc==2,"usage: c58_shader.exe <exact modified DXVK DLL>");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    require(dll!=nullptr,"C58 real customized DXVK LoadLibrary failed");
    using M94Control=uint32_t(__cdecl*)(uint32_t,uint32_t);
    const auto control=reinterpret_cast<M94Control>(
        GetProcAddress(dll,"LdbDxvkM94IdentityReuseControlV1"));
    require(control!=nullptr,"M94 receiver opt-in export missing");
    require(control(0u,0u)==0u,"M94 unexpectedly enabled by default");
    require(control(1u,1u)==1u,"M94 could not enable independent fixture mode");
    // Original complete v5 real shader StateBlock, wrong-kind, device Reset,
    // recycled resource IDs and two-Draw parity run with M94 optimizations ON.
    run(dll);
    require(control(0u,0u)==1u,"M94 switched off mid-recovery");
    require(control(1u,0u)==0u,"M94 failed to restore default");
    std::puts("S1_M94_ON_REAL_SHADER_STATEBLOCK_RESET_WRONG_KIND_PASS");
    FreeLibrary(dll);
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"C58_NON_NULL_SHADER_LIFECYCLE_FAIL %s win32=%lu\n",
                 e.what(),GetLastError());
    return 1;
  }
}

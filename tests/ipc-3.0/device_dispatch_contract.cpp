// SPDX-License-Identifier: MIT
#include "pscs-core/d3d9_backend.h"
#include <cstdio>
#include <vector>
using namespace pscs_core;
struct Mock {
  std::vector<DeviceOp> calls;
  int32_t result=0;
  bool hasDevice(uint32_t d){return d==42;}
  bool hasVertexBuffer(uint32_t i){return i==11;}
  bool hasIndexBuffer(uint32_t i){return i==12;}
  bool hasTexture(uint32_t i){return i==13;}
  bool hasVertexShader(uint32_t i){return i==14;}
  bool hasPixelShader(uint32_t i){return i==15;}
  int32_t add(DeviceOp op){calls.push_back(op);return result;}
  int32_t renderState(uint32_t d,uint32_t t,uint32_t v){require(d==42&&t==7&&v==1,"state args");return add(DeviceOp::RenderState);}
  int32_t streamSource(uint32_t d,uint32_t s,uint32_t i,uint32_t o,uint32_t st){
    require(d==42&&s==2&&i==11&&o==64&&st==32,"stream args");return add(DeviceOp::StreamSource);}
  int32_t indices(uint32_t d,uint32_t i){require(d==42&&i==12,"indices args");return add(DeviceOp::Indices);}
  int32_t texture(uint32_t d,uint32_t s,uint32_t i){require(d==42&&s==1&&(i==13||i==0),"texture args");return add(DeviceOp::Texture);}
  int32_t vertexShader(uint32_t d,uint32_t i){require(d==42&&i==14,"vs args");return add(DeviceOp::VertexShader);}
  int32_t pixelShader(uint32_t d,uint32_t i){require(d==42&&i==15,"ps args");return add(DeviceOp::PixelShader);}
  int32_t draw(uint32_t d,uint32_t t,uint32_t s,uint32_t c){require(d==42&&t==4&&s==3&&c==9,"draw args");return add(DeviceOp::Draw);}
  int32_t drawIndexed(uint32_t d,uint32_t t,int32_t b,uint32_t m,uint32_t n,uint32_t s,uint32_t c){
    require(d==42&&t==4&&b==-7&&m==2&&n==16&&s==3&&c==5,"indexed args");return add(DeviceOp::DrawIndexed);}
};
#ifdef _WIN32
// Instantiate the real public API adapter against actual SDK signatures,
// without requiring a GPU, display or D3D9 driver in CI.
struct CompileResolver {
  IDirect3DDevice9* device(uint32_t){return nullptr;}
  IDirect3DVertexBuffer9* vertexBuffer(uint32_t){return nullptr;}
  IDirect3DIndexBuffer9* indexBuffer(uint32_t){return nullptr;}
  IDirect3DBaseTexture9* texture(uint32_t){return nullptr;}
  IDirect3DVertexShader9* vertexShader(uint32_t){return nullptr;}
  IDirect3DPixelShader9* pixelShader(uint32_t){return nullptr;}
};
template class pscs_core::D3D9Backend<CompileResolver>;
#endif
int main(){
  try{
    DeviceOpcodes codes{{100,101,102,103,104,105,106,107}};codes.validate();
    ldb_ipc_v2::Config cfg;cfg.blockCount=2;cfg.blockBytes=4096;cfg.build[0]^=BuildTag;
    const std::string name="pscs-dispatch-"+std::to_string(ldb_ipc_v2::processId())+"-"+std::to_string(ldb_ipc_v2::milliseconds());
    Channel tx(name,cfg,true),rx(name,cfg,false);
    StreamWriter w(tx,32);StreamReader r(rx);
    const uint32_t bodies[8][6]={{7,1},{2,11,64,32},{12},{1,13},{14},{15},{4,3,9},{4,uint32_t(-7),2,16,3,5}};
    Mock mock;uint32_t uid=0;
    for(uint32_t round=0;round<128;++round){
      for(uint32_t i=0;i<8;++i)
        w.append({codes.values[i],Lane::Scalar,round*8+i,42,4*fieldCount(static_cast<DeviceOp>(i))},bodies[i]);
      w.flush();
      r.consume([&](const Header& h,const uint8_t* p){
        mock.result=h.uid%2?-1:0;
        bool completed=false;
        auto status=dispatchDevice(codes,mock,[&](const Header& got,int32_t hr){
          require(!completed&&got.uid==uid&&hr==mock.result,"completion/order/result");
          completed=true;++uid;
        },h,p);
        return completed&&status==DispatchResult::Executed;
      },8);
    }
    require(uid==1024&&mock.calls.size()==uid,"call count");
    for(size_t i=0;i<mock.calls.size();++i)require(mock.calls[i]==static_cast<DeviceOp>(i%8),"dispatch order");
    auto completion=[](const Header&,int32_t){throw std::runtime_error("unexpected completion");};
    uint32_t wrong[4]{2,999,64,32};
    const auto* p=reinterpret_cast<const uint8_t*>(wrong);
    require(dispatchDevice(codes,mock,completion,{101,Lane::Scalar,0,42,16},p)==DispatchResult::Invalid,"unknown resource");
    require(dispatchDevice(codes,mock,completion,{101,Lane::Scalar,0,42,12},p)==DispatchResult::Invalid,"wrong size");
    require(dispatchDevice(codes,mock,completion,{100,Lane::Scalar,0,99,8},p)==DispatchResult::Invalid,"unknown device");
    require(dispatchDevice(codes,mock,completion,{999,Lane::Scalar,0,42,8},p)==DispatchResult::Unsupported,"unknown opcode");
    require(dispatchDevice(codes,mock,completion,{100,Lane::Generic,0,42,8},p)==DispatchResult::Unsupported,"generic fallback");
    uint32_t nullTex[]{1,0};bool done=false;
    require(dispatchDevice(codes,mock,[&](const Header&,int32_t){done=true;},
      {103,Lane::Scalar,0,42,8},reinterpret_cast<const uint8_t*>(nullTex))==DispatchResult::Executed&&done,"null binding");
    std::puts("PSCS_DEVICE_DISPATCH_PASS 1024 ordered typed calls; mock backend");
    return 0;
  }catch(const std::exception& e){std::fprintf(stderr,"PSCS_DEVICE_DISPATCH_FAIL %s\n",e.what());return 1;}
}

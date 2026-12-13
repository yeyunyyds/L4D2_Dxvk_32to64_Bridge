// SPDX-License-Identifier: MIT
// Direct M-owned OriginalD3D9S3Device imported unchanged from M PR #76.
// Actual Windows D3D9 COM resource lifetimes, no in-game CreateDevice/PSCS.
#include <Windows.h>
#include <d3d9.h>
#include "m105_original_s3_device_binding.h"
#include <cstdio>
#include <stdexcept>
using namespace ldb_m100;
using namespace ldb_m105;
namespace O=ldb_m105_s3;
namespace R=ldb_m102;
namespace C=ldb_m105_control;

static void check(bool b,const char* msg){
  if(!b)throw std::runtime_error(msg);
}
static ResourceToken tok(uint32_t slot,uint32_t generation,uint32_t epoch,Kind kind){
  return {slot,generation,epoch,uint16_t(kind),0};
}
int main(){
  std::setvbuf(stdout,nullptr,_IONBF,0);
  IDirect3D9* api=Direct3DCreate9(D3D_SDK_VERSION);
  HWND hwnd=CreateWindowExW(0,L"STATIC",L"M102OriginalOwner",
          WS_OVERLAPPEDWINDOW,0,0,64,64,nullptr,nullptr,
          GetModuleHandleW(nullptr),nullptr);
  if(!api||!hwnd) {
    if(api)api->Release();
    if(hwnd)DestroyWindow(hwnd);
    std::puts("S3_M105_ACTUAL_D3D9_OWNER_REQUIRED_DEVICE_CREATION_FAILED");
    return 2; // positive proof is mandatory
  }
  D3DPRESENT_PARAMETERS pp{};
  pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
  pp.hDeviceWindow=hwnd;pp.BackBufferWidth=64;pp.BackBufferHeight=64;
  IDirect3DDevice9* device=nullptr;
  const HRESULT hr=api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,
             hwnd,D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,&device);
  if(FAILED(hr)||!device){
    if(device)device->Release();
    api->Release();DestroyWindow(hwnd);
    std::puts("S3_M105_ACTUAL_D3D9_OWNER_REQUIRED_DEVICE_CREATION_FAILED");
    return 3;
  }
  IDirect3DVertexBuffer9* vb=nullptr;
  IDirect3DIndexBuffer9* ib=nullptr;
  IDirect3DTexture9* tx=nullptr;
  try{
    check(SUCCEEDED(device->CreateVertexBuffer(96,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&vb,nullptr)) && vb,
          "real VB created");
    check(SUCCEEDED(device->CreateIndexBuffer(6,0,D3DFMT_INDEX16,D3DPOOL_MANAGED,&ib,nullptr)) && ib,
          "real IB created");
    check(SUCCEEDED(device->CreateTexture(8,8,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&tx,nullptr)) && tx,
          "real Texture2D created");
    const DeviceKey oldKey{0x500c000dbeefULL,3,2,0x789abc};
    const DeviceKey nextKey{0x500c000dbeefULL,3,3,0x789abc};
    const DeviceKey stranger{0x500c000dbeefULL,3,2,0x789abd};
    const ResourceToken vbT=tok(1,1,2,Kind::VertexBuffer);
    const ResourceToken ibT=tok(2,1,2,Kind::IndexBuffer);
    const ResourceToken txT=tok(3,1,2,Kind::Texture2D);
    {
      // M's REAL Host owner and separate original FIFO witness, not an S3
      // reimplementation of its verified/attestation/teardown code.
      O::OriginalD3D9S3Device owner(oldKey,device);
      check(owner.isFor(oldKey,device),"original identity recognized");
      check(!owner.isFor(stranger,device),"foreign host device key rejected");
      check(!owner.actualVerifiedApi().onRegister,"unbound real session refuses registering");
      C::OriginalOrderedWitness witness{};
      check(witness.arm(oldKey,0x567,100,0,true),"original source cursor armed");
      check(owner.bindOriginalWitness(&witness,oldKey,device),"original witness installed");
      check(!owner.bindOriginalWitness(&witness,stranger,device),"foreign witness rejected");
      const auto callbacks=owner.actualVerifiedApi();
      check(callbacks.onRegister && callbacks.onRetire &&
            callbacks.resolveAndPin && callbacks.releasePin &&
            callbacks.verifyOriginalUid,"actual M105 ResourceApi fully provisioned");
      C::Hint hint{};
      check(C::create(0x567,71,Kind::VertexBuffer,C::Event::Create,100,0,hint),
            "real original create hint constructed");
      check(witness.observe(oldKey,100,71,Kind::VertexBuffer,C::Event::Create,
                            &hint,sizeof(hint)),"original FIFO control witness observed");
      check(callbacks.verifyOriginalUid(callbacks.context,oldKey,0,100),
            "original Host UID oracle belongs to same session");
      check(!callbacks.verifyOriginalUid(callbacks.context,oldKey,1,100),
            "independent ordinal not inferred from UID");
      check(!callbacks.onRegister(callbacks.context,stranger,vbT,vb),
            "foreign Host cannot register");
      check(!callbacks.onRegister(callbacks.context,oldKey,ibT,vb),
            "D3D9 VB cannot impersonate an IB");
      check(callbacks.onRegister(callbacks.context,oldKey,vbT,vb),
            "actual VB registration via M owner");
      check(callbacks.onRegister(callbacks.context,oldKey,ibT,ib),
            "actual IB registration via M owner");
      check(callbacks.onRegister(callbacks.context,oldKey,txT,tx),
            "actual texture registration via M owner");
      check(!owner.proveOldEpochDrained(3),"live registered COM owner blocks detach");

      PinnedResource pin{};
      check(callbacks.resolveAndPin(callbacks.context,oldKey,vbT,&pin) &&
            pin.hostLocalObject==vb && pin.referenceCookie,
            "real VB scoped Pin");
      check(callbacks.onRetire(callbacks.context,oldKey,vbT),"VB retired while pinned");
      check(callbacks.onRetire(callbacks.context,oldKey,ibT),"IB retired");
      check(callbacks.onRetire(callbacks.context,oldKey,txT),"Texture retired");
      check(!owner.proveOldEpochDrained(3),
            "actual Owner::proveOldEpochDrained still refuses in-flight COM pin");
      check(!owner.quiescent(),"owner cannot be quiescent with in-flight pin");
      callbacks.releasePin(callbacks.context,oldKey,&pin);
      check(!pin.referenceCookie && !pin.hostLocalObject,
            "release scrubs old Host local resource identity");
      check(owner.proveOldEpochDrained(3),
            "actual Owner::proveOldEpochDrained succeeds only after COM release and old epoch retire");
      check(owner.quiescent(),"actual M Host owner reports quiescent only after Registry reset");
      check(!owner.proveOldEpochDrained(4),"retired original owner is one-way, never double reset");
      check(!callbacks.onRegister(callbacks.context,oldKey,vbT,vb),
            "old epoch cannot register after retirement");
      check(!callbacks.onRegister(callbacks.context,nextKey,tok(1,1,3,Kind::VertexBuffer),vb),
            "old bound callback cannot reach next epoch");
      check(!callbacks.verifyOriginalUid(callbacks.context,nextKey,0,100),
            "old witness cannot authorize next device epoch");
      std::puts("M102_M105_ACTUAL_OWNER_OLD_EPOCH_DRAIN_PASS real_com=3 pin=1 reset_busy=1 quiescence=1 repeat_reset_reject=1");
    }
    {
      // Reset must create a new trusted owner/session, never mutate the old
      // owner in place while using an old FIFO witness.
      O::OriginalD3D9S3Device rebuilt(nextKey,device);
      C::OriginalOrderedWitness newer{};
      check(newer.arm(nextKey,0x567,200,0,true),"new original source frontier");
      check(rebuilt.bindOriginalWitness(&newer,nextKey,device),
            "new bound owner is independent");
      const auto apiNew=rebuilt.actualVerifiedApi();
      const ResourceToken newToken=tok(1,1,3,Kind::VertexBuffer);
      check(apiNew.onRegister(apiNew.context,nextKey,newToken,vb),
            "real COM VB installed for new epoch");
      check(!apiNew.onRegister(apiNew.context,oldKey,vbT,vb),
            "old Host DeviceKey cannot inject resource into rebuilt owner");
      PinnedResource fresh{};
      check(apiNew.resolveAndPin(apiNew.context,nextKey,newToken,&fresh) &&
            fresh.hostLocalObject==vb,"new epoch pins native COM under new trusted key");
      check(apiNew.onRetire(apiNew.context,nextKey,newToken),"new epoch resource retired");
      check(!rebuilt.proveOldEpochDrained(4),"new epoch still has live scoped Pin");
      apiNew.releasePin(apiNew.context,nextKey,&fresh);
      check(rebuilt.proveOldEpochDrained(4) && rebuilt.quiescent(),
            "rebuilt real Host owner successfully drains");
      std::puts("M102_M105_ACTUAL_OWNER_NEW_EPOCH_REBUILD_PASS real_device_same=1 old_uid_reject=1 new_generation=1");
    }
    vb->Release();ib->Release();tx->Release();
    device->Release();api->Release();DestroyWindow(hwnd);
    std::puts("M102_M105_REAL_HOST_OWNER_DRRAIN_REBUILD_FULL_PASS");
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M102_M105_REAL_HOST_OWNER_DRAIN_REBUILD_FAIL %s\n",e.what());
    if(vb)vb->Release();
    if(ib)ib->Release();
    if(tx)tx->Release();
    device->Release();api->Release();DestroyWindow(hwnd);
    return 1;
  }
}

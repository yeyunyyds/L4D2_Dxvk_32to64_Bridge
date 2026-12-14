// SPDX-License-Identifier: MIT
// Windows-only real COM smoke. Positive D3D9 resource test is conditional
// because the hosted CI worker may have no display-adapter / usable device.
// Never rebrand a no-device skip as full native-DXVK verification.
#include <initguid.h>
#include "m102_d3d9_attestation.h"
#include <objidl.h>
#include <cassert>
#include <cstdio>
using namespace ldb_m102;
static void add(void* p) noexcept {reinterpret_cast<IUnknown*>(p)->AddRef();}
static void sub(void* p) noexcept {reinterpret_cast<IUnknown*>(p)->Release();}
int main() {
  HostDeviceIdentity key{77,3,2,101};
  D3D9StaticIdentityContext ctx{key,nullptr};
  Token vertex{7,1,2,uint16_t(Kind::VertexBuffer),0};
  assert(!verifyD3D9StaticIdentity(&ctx,vertex,nullptr,key));
  const HostDeviceIdentity wrong{77,4,2,999};
  assert(!verifyD3D9StaticIdentity(&ctx,vertex,nullptr,wrong));
  IDirect3D9* d3d=Direct3DCreate9(D3D_SDK_VERSION);
  HWND hwnd=CreateWindowExW(0,L"STATIC",L"M102CI",WS_OVERLAPPEDWINDOW,
                            0,0,64,64,nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
  if(!d3d||!hwnd){
    if(d3d)d3d->Release();
    if(hwnd)DestroyWindow(hwnd);
    std::puts("M102_D3D9_REAL_DEVICE_UNAVAILABLE_NOT_A_POSITIVE_TEST");
    return 0;
  }
  D3DPRESENT_PARAMETERS pp{};
  pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
  pp.hDeviceWindow=hwnd;pp.BackBufferWidth=64;pp.BackBufferHeight=64;
  pp.BackBufferFormat=D3DFMT_UNKNOWN;
  IDirect3DDevice9* device=nullptr;
  HRESULT hr=d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,hwnd,
        D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,&device);
  if(FAILED(hr)||!device) {
    if(device)device->Release();
    d3d->Release();DestroyWindow(hwnd);
    std::puts("M102_D3D9_REAL_DEVICE_UNAVAILABLE_NOT_A_POSITIVE_TEST");
    return 0;
  }
  ctx.trustedHostDevice=device;
  IDirect3DVertexBuffer9* vb=nullptr;
  IDirect3DIndexBuffer9* ib=nullptr;
  IDirect3DTexture9* texture=nullptr;
  const HRESULT vbhr=device->CreateVertexBuffer(96,0,D3DFVF_XYZ,
                       D3DPOOL_MANAGED,&vb,nullptr);
  const HRESULT ibhr=device->CreateIndexBuffer(6,0,D3DFMT_INDEX16,
                       D3DPOOL_MANAGED,&ib,nullptr);
  const HRESULT txhr=device->CreateTexture(8,8,1,0,D3DFMT_A8R8G8B8,
                       D3DPOOL_MANAGED,&texture,nullptr);
  if(FAILED(vbhr)||FAILED(ibhr)||FAILED(txhr)||!vb||!ib||!texture){
    if(vb)vb->Release();
    if(ib)ib->Release();
    if(texture)texture->Release();
    device->Release();d3d->Release();DestroyWindow(hwnd);
    std::puts("M102_REAL_D3D9_RESOURCE_TRIPLE_UNAVAILABLE_NOT_A_FULL_POSITIVE_TEST");
    return 0;
  }
  const Token indexed{8,2,2,uint16_t(Kind::IndexBuffer),0};
  const Token tex{9,5,2,uint16_t(Kind::Texture2D),0};
  assert(verifyD3D9StaticIdentity(&ctx,vertex,vb,key));
  assert(verifyD3D9StaticIdentity(&ctx,indexed,ib,key));
  assert(verifyD3D9StaticIdentity(&ctx,tex,texture,key));
  assert(!verifyD3D9StaticIdentity(&ctx,vertex,vb,wrong));
  assert(!verifyD3D9StaticIdentity(&ctx,indexed,vb,key));
  assert(!verifyD3D9StaticIdentity(&ctx,tex,ib,key));

  IDirect3DDevice9* another=nullptr;
  const HRESULT secondhr=d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,
        hwnd,D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,&another);
  if(SUCCEEDED(secondhr)&&another){
    D3D9StaticIdentityContext alien{key,another};
    assert(!verifyD3D9StaticIdentity(&alien,vertex,vb,key));
    assert(!verifyD3D9StaticIdentity(&alien,indexed,ib,key));
    assert(!verifyD3D9StaticIdentity(&alien,tex,texture,key));
    another->Release();
    std::puts("M102_REAL_D3D9_DIFFERENT_CANONICAL_DEVICE_REJECT_PASS");
  } else {
    if(another)another->Release();
    std::puts("M102_D3D9_SECOND_DEVICE_UNAVAILABLE_CROSS_DEVICE_COM_TEST_UNKNOWN");
  }

  VerifiedDeviceRegistry registry(key,Refs{add,sub});
  assert(registry.registerVerified(key,vertex,vb,
                     &verifyD3D9StaticIdentity,&ctx)==Status::Ok);
  assert(registry.registerVerified(key,indexed,ib,
                     &verifyD3D9StaticIdentity,&ctx)==Status::Ok);
  assert(registry.registerVerified(key,tex,texture,
                     &verifyD3D9StaticIdentity,&ctx)==Status::Ok);
  Pin vbPin,ibPin,txPin;
  assert(registry.acquire(key,vertex,vbPin)==Status::Ok);
  assert(registry.acquire(key,indexed,ibPin)==Status::Ok);
  assert(registry.acquire(key,tex,txPin)==Status::Ok);
  assert(vbPin.get()==vb && ibPin.get()==ib && txPin.get()==texture);
  assert(registry.retire(key,vertex)==Status::Ok);
  assert(registry.retire(key,indexed)==Status::Ok);
  assert(registry.retire(key,tex)==Status::Ok);
  assert(registry.reset(key,HostDeviceIdentity{77,3,3,101})==Status::Busy);
  vbPin.release();ibPin.release();txPin.release();
  assert(registry.reset(key,HostDeviceIdentity{77,3,3,101})==Status::Ok);
  assert(registry.registryCounters().outstandingPins==0);
  std::puts("M102_REAL_D3D9_VB_IB_TEXTURE_CANONICAL_OWNER_AND_PIN_PASS");
  vb->Release();ib->Release();texture->Release();
  device->Release();d3d->Release();DestroyWindow(hwnd);
  return 0;
}

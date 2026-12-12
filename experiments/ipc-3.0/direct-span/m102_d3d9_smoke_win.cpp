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
  hr=device->CreateVertexBuffer(96,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&vb,nullptr);
  if(SUCCEEDED(hr)&&vb){
    assert(verifyD3D9StaticIdentity(&ctx,vertex,vb,key));
    assert(!verifyD3D9StaticIdentity(&ctx,vertex,vb,wrong));
    Token ib=vertex;ib.kind=uint16_t(Kind::IndexBuffer);
    assert(!verifyD3D9StaticIdentity(&ctx,ib,vb,key));
    VerifiedDeviceRegistry registry(key,Refs{add,sub});
    assert(registry.registerVerified(key,vertex,vb,
                       &verifyD3D9StaticIdentity,&ctx)==Status::Ok);
    Pin held;assert(registry.acquire(key,vertex,held)==Status::Ok);
    assert(held.get()==vb);
    assert(registry.retire(key,vertex)==Status::Ok);
    assert(registry.reset(key,HostDeviceIdentity{77,3,3,101})==Status::Busy);
    held.release();
    assert(registry.reset(key,HostDeviceIdentity{77,3,3,101})==Status::Ok);
    std::puts("M102_REAL_D3D9_COM_CANONICAL_OWNER_KIND_AND_PIN_PASS");
    vb->Release();
  }else{
    if(vb)vb->Release();
    std::puts("M102_D3D9_RESOURCE_UNAVAILABLE_NOT_A_POSITIVE_TEST");
  }
  device->Release();d3d->Release();DestroyWindow(hwnd);
  return 0;
}

// SPDX-License-Identifier: MIT
// S3 M102: real Windows D3D9/COM registration-time resource attestation.
// Host x64 only, opt-in and never serialized to M100. No game runtime hook.
#pragma once
#if !defined(_WIN64)
#error "M102 D3D9 canonical COM attestation is x64 Host-local only"
#endif
#include "m102_verified_device.h"
#include <d3d9.h>

namespace ldb_m102 {
struct D3D9StaticIdentityContext {
  HostDeviceIdentity key{};
  // Borrowed from M-owned Host device registration. Must remain alive, with a
  // strong reference, throughout any registration call and concurrent Reset.
  IDirect3DDevice9* trustedHostDevice=nullptr;
};

// COM QueryInterface/GetDevice is allowed exactly at ordered Host CREATE or
// REPLACE. This helper is not called by receiver resolve or per-Draw lookup.
// 'native' must already be an actual Host-owned D3D9 COM interface pointer;
// no untrusted x86 address or serialized pointer is accepted here.
inline bool verifyD3D9StaticIdentity(void* opaque, const Token& token,
                     void* native, const HostDeviceIdentity& expected) noexcept {
  auto* context=static_cast<D3D9StaticIdentityContext*>(opaque);
  if(!context || !native || !context->trustedHostDevice ||
     !sameHostDevice(context->key,expected) ||
     token.deviceEpoch!=expected.deviceEpoch ||
     token.slot==0 || token.generation==0 || token.reserved!=0)
    return false;

  auto* object=reinterpret_cast<IUnknown*>(native); // genuine x64 COM only
  IDirect3DDevice9* owner=nullptr;
  void* typedVoid=nullptr;
  HRESULT result=E_NOINTERFACE;
  switch(static_cast<Kind>(token.kind)) {
    case Kind::VertexBuffer: {
      result=object->QueryInterface(IID_IDirect3DVertexBuffer9,&typedVoid);
      if(SUCCEEDED(result) && typedVoid) {
        auto* typed=static_cast<IDirect3DVertexBuffer9*>(typedVoid);
        result=typed->GetDevice(&owner);
        typed->Release();
      }
      break;
    }
    case Kind::IndexBuffer: {
      result=object->QueryInterface(IID_IDirect3DIndexBuffer9,&typedVoid);
      if(SUCCEEDED(result) && typedVoid) {
        auto* typed=static_cast<IDirect3DIndexBuffer9*>(typedVoid);
        result=typed->GetDevice(&owner);
        typed->Release();
      }
      break;
    }
    case Kind::Texture2D: {
      result=object->QueryInterface(IID_IDirect3DTexture9,&typedVoid);
      if(SUCCEEDED(result) && typedVoid) {
        auto* typed=static_cast<IDirect3DTexture9*>(typedVoid);
        result=typed->GetDevice(&owner);
        typed->Release();
      }
      break;
    }
    default: return false;
  }
  if(FAILED(result) || !owner) {
    if(owner) owner->Release();
    return false;
  }
  // Compare canonical IUnknown identities, not interface-pointer bit patterns:
  // the Host device may expose a different inherited interface pointer.
  IUnknown* lhs=nullptr;
  IUnknown* rhs=nullptr;
  const HRESULT q1=owner->QueryInterface(IID_IUnknown,
                                          reinterpret_cast<void**>(&lhs));
  const HRESULT q2=context->trustedHostDevice->QueryInterface(
                                          IID_IUnknown,
                                          reinterpret_cast<void**>(&rhs));
  const bool valid=SUCCEEDED(q1)&&SUCCEEDED(q2)&&lhs&&rhs&&lhs==rhs;
  if(lhs)lhs->Release();
  if(rhs)rhs->Release();
  owner->Release();
  return valid;
}
} // namespace ldb_m102

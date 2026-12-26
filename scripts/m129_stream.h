// SPDX-License-Identifier: MIT
#pragma once
#include "host_extension_client_api.h"
#include <atomic>
#include <new>
namespace ldb_extension {
template<class Device> class Stream final : public IStream {
 std::atomic<ULONG> refs_{1};
 Device* device_;
public:
 explicit Stream(Device* d):device_(d){device_->AddRef();}
 ~Stream(){device_->Release();}
 HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid,void** out) override {
  if(!out)return E_POINTER;*out=nullptr;
  if(iid==StreamGuid){*out=static_cast<IStream*>(this);AddRef();return S_OK;}
  return device_->QueryInterface(iid,out);
 }
 ULONG STDMETHODCALLTYPE AddRef() override {return ++refs_;}
 ULONG STDMETHODCALLTYPE Release() override {const auto n=--refs_;if(!n)delete this;return n;}
 HRESULT STDMETHODCALLTYPE Activate(uint32_t version) override {
  if(version!=Version)return E_INVALIDARG;
  return device_->submitHostExtension(0,0,nullptr,0);
 }
 HRESULT STDMETHODCALLTYPE Submit(uint32_t channel,uint32_t type,const void* bytes,uint32_t size) override {
  if(!channel||!type||!bytes||!size||size>MaxPayload)return E_INVALIDARG;
  return device_->submitHostExtension(channel,type,bytes,size);
 }
};
}

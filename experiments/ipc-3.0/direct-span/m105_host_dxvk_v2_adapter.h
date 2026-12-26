// SPDX-License-Identifier: MIT
// M105 Host x64 thin adapter: ORIGINAL ordered PSCS queue remains authoritative.
// This binds the real S1 M105-v2 DXVK DLL to the original S3 M102 ResourceApi.
// The Host sees only the 80-byte block header and original lease metadata.
// The actual six records are validated/decrypted only inside official DXVK261.
#pragma once
#if !defined(_WIN64)
#error "M105 actual DXVK receiver adapter is Host-local x64 only"
#endif
#include "m105_integration_seam.h"
#include "m105_dxvk_uid_v2.h"
#include <Windows.h>
#include <d3d9.h>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
namespace ldb_m105 {
struct HostDxvkV2 {
  DeviceKey deviceIdentity{};
  IDirect3DDevice9* actualDevice=nullptr; // caller's existing Host D3D9 device
  HMODULE actualDxvkD3D9Module=nullptr;    // same installed DXVK261 module
  const ldb_m105uid::ReceiverV2* exportedReceiver=nullptr;
  uint64_t deliveredBlocks=0;
  uint64_t preflightRejects=0;
  uint64_t noReplayStops=0;
  uint64_t decodedRecords=0;
  uint32_t lastExecuted=0;

  bool bind(const DeviceKey& d,IDirect3DDevice9* gameDevice,HMODULE dxvkModule) {
    exportedReceiver=nullptr;
    actualDxvkD3D9Module=nullptr;actualDevice=nullptr;deviceIdentity={};
    if(!gameDevice || !dxvkModule || !d.sessionNonce || !d.streamId ||
       !d.deviceEpoch || !d.hostDeviceId)return false;
    const auto proc=reinterpret_cast<ldb_m105uid::QueryV2>(
      GetProcAddress(dxvkModule,"LdbDxvkM105QueryDirectSpanReceiverV2"));
    if(!proc)return false; // no silent fall back to unsafe diagnostic V1
    const auto* receiver=proc(ldb_m105uid::NativeAbi,ldb_m105uid::Fingerprint);
    if(!ldb_m105uid::compatible(receiver))return false;
    deviceIdentity=d;actualDevice=gameDevice;
    actualDxvkD3D9Module=dxvkModule;exportedReceiver=receiver;
    return true;
  }

  struct Scope {
    const ResourceApi* source=nullptr;
    DeviceKey device{};
    IDirect3DDevice9* actualDevice=nullptr;
    struct Entry {
      PinnedResource pin{};
      IUnknown* exposed=nullptr;
      bool live=false;
    };
    std::array<Entry,ldb_m100::MaxRecords> entries{};
    uint32_t held=0;
    uint32_t returned=0;
    bool invalidRelease=false;
    static bool __cdecl resolve(void* ctx,
        const ldb_m100::ResourceToken* token,
        IDirect3DDevice9* requested,IUnknown** out) {
      auto* s=static_cast<Scope*>(ctx);
      if(!out || !token || !s || requested!=s->actualDevice ||
         !s->source || !s->source->resolveAndPin ||
         !s->source->releasePin || s->held==s->entries.size())return false;
      *out=nullptr;
      auto& entry=s->entries[s->held];
      if(!s->source->resolveAndPin(s->source->context,s->device,*token,
                                   &entry.pin))return false;
      if(!entry.pin.hostLocalObject ||
         entry.pin.hostDeviceId!=s->device.hostDeviceId) {
        s->source->releasePin(s->source->context,s->device,&entry.pin);
        return false;
      }
      auto* obj=static_cast<IUnknown*>(entry.pin.hostLocalObject);
      // This additional COM reference is one locally returned providerRef.
      // The S3 scoped Pin also owns a separate lifetime reference.
      obj->AddRef();entry.exposed=obj;entry.live=true;
      *out=obj;++s->held;
      return true;
    }
    static void __cdecl release(void* ctx,IUnknown* obj) {
      auto* s=static_cast<Scope*>(ctx);
      if(!s || !obj)return;
      for(uint32_t i=0;i<s->held;++i) {
        auto& e=s->entries[i];
        if(e.live && e.exposed==obj) {
          e.live=false;
          obj->Release();
          s->source->releasePin(s->source->context,s->device,&e.pin);
          ++s->returned;return;
        }
      }
      s->invalidRelease=true; // never release a foreign COM pointer
    }
    static bool __cdecl uid(void* ctx,uint64_t ordinal,uint32_t uid) {
      auto* s=static_cast<Scope*>(ctx);
      return s && s->source && s->source->verifyOriginalUid &&
        s->source->verifyOriginalUid(s->source->context,s->device,ordinal,uid);
    }
    void cleanup() {
      for(uint32_t i=0;i<held;++i) {
        auto& e=entries[i];
        if(e.live) {
          e.live=false;
          if(e.exposed)e.exposed->Release();
          source->releasePin(source->context,device,&e.pin);
        }
      }
    }
    ~Scope(){cleanup();}
  };
  static ldb_m100::Delivery consume(void* context,const DeviceKey& key,
      const uint8_t* shared,uint32_t bytes,const BlockHeader& trusted,
      const ResourceApi& source) {
    auto* host=static_cast<HostDxvkV2*>(context);
    using ldb_m100::Delivery;
    if(!host || !host->exportedReceiver || !host->actualDevice ||
       !host->actualDxvkD3D9Module || !shared || !source.resolveAndPin ||
       !source.releasePin || !source.verifyOriginalUid ||
       key.sessionNonce!=host->deviceIdentity.sessionNonce ||
       key.streamId!=host->deviceIdentity.streamId ||
       key.deviceEpoch!=host->deviceIdentity.deviceEpoch ||
       key.hostDeviceId!=host->deviceIdentity.hostDeviceId ||
       trusted.requiredCaps!=FullV1Capabilities) {
      if(host)++host->preflightRejects;
      return Delivery::PreflightRejectedNoEffects;
    }
    Scope scope{};scope.source=&source;scope.device=key;
    scope.actualDevice=host->actualDevice;
    ldb_m105uid::RegistryV2 registry{};
    registry.resources=ldb_s1m103::Registry{sizeof(ldb_s1m103::Registry),0,
        &scope,&Scope::resolve,&Scope::release};
    registry.orderedUidContext=&scope;
    registry.verifyOriginalUid=&Scope::uid;
    std::array<ldb_s1m103::RecordResult,ldb_m100::MaxRecords> results{};
    uint32_t executed=0;
    // One synchronous read of the original borrowed span. No Host opcode
    // scan, no rebuilt resource snapshot, no Host scalar setter replay.
    const Delivery state=host->exportedReceiver->submit(
      host->actualDevice,shared,bytes,&trusted,trusted.reservedCapacity,
      FullV1Capabilities,&registry,results.data(),uint32_t(results.size()),
      &executed);
    host->lastExecuted=executed;
    if(scope.invalidRelease || scope.returned!=scope.held) {
      ++host->noReplayStops;
      return Delivery::PartialExecutionStopNoReplay;
    }
    if(state==Delivery::Accepted) {
      if(executed!=trusted.recordCount) {
        ++host->noReplayStops;
        return Delivery::PartialExecutionStopNoReplay;
      }
      ++host->deliveredBlocks;host->decodedRecords+=executed;
    }else if(state==Delivery::PreflightRejectedNoEffects)
      ++host->preflightRejects;
    else ++host->noReplayStops;
    return state;
  }
  Receiver originalReceiver(const ResourceApi& api) {
    Receiver r{};r.context=this;r.consumeBorrowed=&HostDxvkV2::consume;
    r.resources=api;return r;
  }
};
} // namespace ldb_m105

# SPDX-License-Identifier: MIT
"""Synchronous Host-only pin batches for M114. The wire contains no pointers."""
import m113_stage
from m105_stage_resource_capacity import swap


def binding(s):
    s=m113_stage.binding(s)
    anchor='inline bool m105KeyMatches('
    s=swap(s,anchor,'''// Only the ordered synchronous submit activates this arena. Nested
// submissions have distinct cookie ranges and restore their parent.
struct Batch114 {
  inline static thread_local Batch114* current=nullptr;
  Batch114* parent=current;
  M105VerifiedBinding* owner=nullptr;
  uint64_t base=0,returned=0;
  unsigned count=0;
  alignas(Pin) unsigned char storage[64][sizeof(Pin)];
  Pin* at(unsigned i) noexcept {
    return std::launder(reinterpret_cast<Pin*>(storage[i]));
  }
  explicit Batch114(bool active) noexcept { current=active?this:nullptr; }
  Batch114(const Batch114&)=delete;
  Batch114& operator=(const Batch114&)=delete;
  bool take(M105VerifiedBinding* b,Pin& pin,ldb_m105::PinnedResource* out){
    if(count==64 || (owner && owner!=b))return false;
    if(!owner){
      std::lock_guard<std::mutex> lock(b->pinMutex);
      if(!b->nextCookie || b->nextCookie>UINT64_MAX-64)return false;
      base=b->nextCookie;
      b->nextCookie+=64;
      ++b->releasingPins; // keep teardown fenced until the last native Release returns
      owner=b;
    }
    auto* held=new(storage[count]) Pin(std::move(pin));
    out->hostLocalObject=held->get();
    out->hostDeviceId=b->identity.hostDeviceId;
    out->referenceCookie=base+count++;
    if(ldb_m100::probe113)++ldb_m100::probe113[12];
    return true;
  }
  ~Batch114() noexcept {
    current=nullptr; // no reentrant allocation into a draining arena
    if(owner){
      for(unsigned i=0;i<count;++i)at(i)->~Pin();
      std::lock_guard<std::mutex> lock(owner->pinMutex);
      --owner->releasingPins;
    }
    current=parent;
  }
};
'''+anchor)
    s=swap(s,'  if(ldb_m100::direct113){','''  if(Batch114::current && Batch114::current->take(b,local113,out))return true;
  if(ldb_m100::direct113){''')
    return swap(s,'  std::unique_ptr<Pin> owned;', '''  auto* batch=Batch114::current;
  if(batch && batch->owner==b && out->referenceCookie-batch->base<batch->count){
    const unsigned i=unsigned(out->referenceCookie-batch->base);
    const auto bit=uint64_t(1)<<i;
    if(!(batch->returned&bit) && out->hostDeviceId==d.hostDeviceId &&
       out->hostLocalObject==batch->at(i)->get()){
      batch->returned|=bit;
      *out={};
      return;
    }
    std::lock_guard<std::mutex> lock(b->pinMutex);
    ++b->releaseRefusals;
    return;
  }
  std::unique_ptr<Pin> owned;''')


def host(s):
    s=swap(s,'#include "m105_integration_seam.h"', '#include "m105_integration_seam.h"\n#include "m102_m105_verified_adapter.h"')
    s=swap(s,'    Scope scope{};', '''    ldb_m102::Batch114 batch114(trusted.reserved==ldb_m100::BatchTag114);
    Scope scope{};''')
    return s.replace('trusted.reserved==ldb_m100::Direct113','(trusted.reserved==ldb_m100::Direct113 || trusted.reserved==ldb_m100::BatchTag114)')

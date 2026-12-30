// SPDX-License-Identifier: MIT
#pragma once
#include "hev2.h"

namespace ldb_host {
class Exchange {
  struct Slot { uint64_t owner; uint32_t topic; IDirect3DResource9* resource; };
  Slot slots[16];
  unsigned used=0;
  uint64_t producer=0;
  IDirect3DDevice9* current=nullptr;
  static inline thread_local Exchange* active=nullptr;
  static BOOL WINAPI publish(uint32_t topic, IDirect3DResource9* image) {
    auto* x=active;
    if (!x || !x->producer || !topic || !image || x->used==16) return FALSE;
    for (unsigned i=0;i<x->used;i++)
      if (x->slots[i].owner==x->producer && x->slots[i].topic==topic) return FALSE;
    IDirect3DDevice9* device=nullptr;
    if (!SUCCEEDED(image->GetDevice(&device)) || !device) return FALSE;
    bool match=device==x->current;
    device->Release();
    if (!match) return FALSE;
    image->AddRef();
    x->slots[x->used++]={x->producer,topic,image};
    return TRUE;
  }
  static IDirect3DResource9* WINAPI read(uint64_t owner,uint32_t topic) {
    auto* x=active;
    if (!x || !x->producer || !owner || owner==x->producer) return nullptr;
    for (unsigned i=0;i<x->used;i++)
      if (x->slots[i].owner==owner && x->slots[i].topic==topic)
        return x->slots[i].resource;
    return nullptr;
  }
public:
  static inline const LDBExchangeV2 api{sizeof(LDBExchangeV2),1,publish,read};
  explicit Exchange(IDirect3DDevice9* device):current(device) { active=this; }
  Exchange(const Exchange&)=delete;
  ~Exchange() {
    active=nullptr;
    while (used) slots[--used].resource->Release();
  }
  void enter(uint64_t id) { producer=id; }
  void leave(bool success) {
    if (!success)
      while (used && slots[used-1].owner==producer) slots[--used].resource->Release();
    producer=0;
  }
};
}

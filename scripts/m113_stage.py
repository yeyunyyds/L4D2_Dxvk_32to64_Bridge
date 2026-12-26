# SPDX-License-Identifier: MIT
from m105_stage_resource_capacity import swap


def binding(s):
    s=swap(s,'  uint64_t nextCookie=1;', '''  struct Cell113 { Pin pin; uint64_t cookie=0; };
  Cell113 cells113[64];
  unsigned used113=0;
  uint64_t nextCookie=1;''')
    s=swap(s,'return inFlight.empty()', 'return !used113 && inFlight.empty()')
    a=s.index('  auto pin=std::unique_ptr<Pin>')
    b=s.index('  try {',a)
    s=s[:a]+'''  Pin local113;
  if(b->verified->acquire(fromM105(d),t,local113,
                       b->dynamicVerifier,b->dynamicContext)!=Status::Ok ||
     !local113.get())return false;
  if(ldb_m100::direct113){
    std::lock_guard<std::mutex> lock(b->pinMutex);
    const auto cookie=b->nextCookie;
    if(!cookie || cookie==UINT64_MAX)return false;
    auto& cell=b->cells113[cookie&63u];
    if(!cell.cookie){
      cell.pin=std::move(local113);
      cell.cookie=cookie;
      ++b->used113;
      ++b->nextCookie;
      out->hostLocalObject=cell.pin.get();
      out->referenceCookie=cookie;
      out->hostDeviceId=d.hostDeviceId;
      if(ldb_m100::probe113)++ldb_m100::probe113[10];
      return true;
    }
  }
  // A nested or concurrent submit may still own the cell. Keep unique cookies.
  auto pin=std::unique_ptr<Pin>(new(std::nothrow) Pin(std::move(local113)));
  if(!pin)return false;
'''+s[b:]
    s=swap(s,'  std::unique_ptr<Pin> owned;', '  Pin local113;\n  std::unique_ptr<Pin> owned;')
    a=s.index('    const auto it=b->inFlight.find')
    b=s.index('    ++b->releasingPins;',a)
    s=s[:a]+'''    if(out->hostDeviceId!=d.hostDeviceId || !out->hostLocalObject || !out->referenceCookie){
      ++b->releaseRefusals;return;
    }
    auto& cell=b->cells113[out->referenceCookie&63u];
    if(cell.cookie==out->referenceCookie){
      if(cell.pin.get()!=out->hostLocalObject){++b->releaseRefusals;return;}
      local113=std::move(cell.pin);
      cell.cookie=0;
      --b->used113;
    }else{
      const auto it=b->inFlight.find(out->referenceCookie);
      if(it==b->inFlight.end() || out->hostLocalObject!=it->second->get()){
        ++b->releaseRefusals;return;
      }
      owned=std::move(it->second);
      b->inFlight.erase(it);
    }
'''+s[b:]
    return swap(s,'  owned.reset();','  local113.release();\n  owned.reset();')


def registry(s):
    s=swap(s,'  std::unordered_map<uint32_t,Slot> slots;', '''  std::unordered_map<uint32_t,Slot> slots;
  // Rehash preserves node addresses. Retire clears obj in place. Every
  // wholesale swap invalidates this index while still under State::mutex.
  struct Index113 { uint32_t key=0; Slot* node=nullptr; };
  std::array<Index113,1024> index113{};''')
    assert s.count('prior.swap(s->slots);')==3 and 'slots.erase(' not in s
    s=s.replace('prior.swap(s->slots);','s->index113.fill(State::Index113{});prior.swap(s->slots);')
    return swap(s,''' auto it=s->slots.find(t.slot);
 if(it==s->slots.end())return fail(Status::NotFound);
 const auto& slot=it->second;''',''' auto& hint=s->index113[t.slot&1023u];
 Slot* node=nullptr;
 if(ldb_m100::direct113 && hint.node && hint.key==t.slot){
   node=hint.node;
   if(ldb_m100::probe113)++ldb_m100::probe113[11];
 }else{
   auto it=s->slots.find(t.slot);
   if(it==s->slots.end())return fail(Status::NotFound);
   node=&it->second;
   if(ldb_m100::direct113)hint={t.slot,node};
 }
 const auto& slot=*node;''')

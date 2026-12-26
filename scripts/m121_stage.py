# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def receipts(s):
    anchor='  std::array<Entry,N> entries_{};'
    s=swap(s,anchor,anchor+'''
  struct Cached121 {uint32_t source=0; ResourceToken token{};};
  std::array<Cached121,256> cache121{};
  static uint32_t bucket121(uint32_t key){return (key^(key>>8)^(key>>16))&255u;}''')
    s=swap(s,'ids_.clear();','ids_.clear();cache121.fill(Cached121{});',3)
    anchor='e.active=false;e.retiring=true;return true;'
    s=swap(s,anchor,'''auto& item=cache121[bucket121(sourceId)];
      if(item.source==sourceId)item={};
      '''+anchor)
    anchor='  static bool resolveExisting('
    return swap(s,anchor,'''  // Writer-only. Retire invalidates before ACK. Reset freezes scope then clears.
  bool lookup121(const TrustedIdentity& id,uint32_t source,Kind expected,
                 ResourceToken& out,bool& hit) noexcept {
    hit=false;
    if(!source || !scope(id))return false;
    auto& item=cache121[bucket121(source)];
    if(item.source==source){
      if(item.token.kind!=uint16_t(expected))return false;
      out=item.token;hit=true;return true;
    }
    if(!lookup(id,source,expected,&out))return false;
    item={source,out};return true;
  }
'''+anchor)


def client(s):
    anchor='  Call call{};call.kind=kind;call.originalResourceId=id;'
    s=swap(s,anchor,'''  if(Bridge::mode121() && ready() &&
     Bridge::bind121(runtime().identity,runtime().receipts,kind,id,stage,offset,stride))return true;
'''+anchor)
    anchor='  if(mode!=1 && mode!=2)return IndexedDrawRoute::StopNoReplay;'
    return swap(s,anchor,anchor+'''
  if(mode==2 && OriginalBridge::mode121()){
    uint32_t uid121=0;
    if(OriginalBridge::draw121(s.identity,ldb_m100::DrawIndexed{
        primitive,baseVertex,minIndex,vertices,startIndex,count},uid121)){
      if(publishedUid)*publishedUid=uid121;
      return IndexedDrawRoute::OriginalTypedPublished;
    }
  }''')


def commands(s):
    anchor='  static Result m105SubmitOriginalTyped('
    s=swap(s,anchor,Path(__file__).with_name('m121_append.inc').read_text()+anchor)
    anchor='      lease.hits=lease.slow=lease.grants=0;'
    return swap(s,anchor,'''      if(mode121()){
        auto& c=counts121();
        if(lease.hits || lease.slow)try{
          Logger::info("M121_INLINE frames=120 binds="+std::to_string(c.binds)+
            " cached="+std::to_string(c.cached)+" draws="+std::to_string(c.draws));
        }catch(...){}
        c={};
      }
'''+anchor)


def install(util,patch):
    ipc=util/'ipc_full'
    patch(ipc/'m105_source_resource_receipts.h',receipts)
    patch(ipc/'m105_original_client_resource_callsites.h',client)
    patch(util/'util_bridgecommand.h',commands)

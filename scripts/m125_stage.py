# SPDX-License-Identifier: MIT
"""Offline-only Direct113 specialization. No changes to the wire or DXVK."""
from m105_stage_resource_capacity import swap


def install(util,patch):
    ipc=util/'ipc_full'
    patch(util/'m120_lease.h',lease)
    patch(ipc/'m108_stream.h',stream)
    patch(ipc/'m105_source_resource_receipts.h',receipts)
    patch(util/'util_bridgecommand.h',commands)
    patch(ipc/'m105_original_client_resource_callsites.h',client)
    patch(util.parent/'client/d3d9_device.cpp',device)


def lease(s):
    return s[:s.index('#include <atomic>')]+'''#include <cstdlib>
#include <cstdint>
#include <thread>
#include "m122_front.h"

// This build assumes a single Writer between ordinary mutex acquisitions.
// Fail closed BEFORE a foreign control call can mutate a live span. Never
// wait with the mutex held for the original producer to make another call.
class LdbLease120 {
  std::thread::id primary{};
  bool armed=false; // guarded by normal
public:
  inline static thread_local LdbLease120* span125=nullptr;
  uint32_t hits=0,slow=0,grants=0;
  void arm(bool indexed) noexcept {
    const auto me=std::this_thread::get_id();
    if(indexed && primary==std::thread::id{})primary=me;
    if(me!=primary)return;
    ++grants;
    armed=true;
    span125=this;
  }
  void revoke() noexcept {
    if(!armed)return;
    if(span125!=this)std::abort();
    span125=nullptr;
    armed=false;
  }
};
'''


def stream(s):
    # Only Direct113, under an open span. Keep room() even for fixed records.
    a='  bool seal(ldb_m105_provenance::Envelope& proof){'
    return swap(s,a,'''  bool fixed125(Opcode op,const void* body,uint32_t n,const uint8_t* =nullptr,
                const float* vectors=nullptr){
    const bool render=op==Opcode::Render106;
    const uint32_t total=render?8:4+n;
    if(!room(total))return false;
    auto* dst=bytes+sizeof(header)+header.payloadBytes;
    uint16_t pair[2]={uint16_t(op),uint16_t(n)};
    if(render){
      State106 state;std::memcpy(&state,body,sizeof(state));
      if(!state.a || state.a>209 || state.c)return false;
      pair[1]=uint16_t(state.a);
      std::memcpy(dst+4,&state.b,4);
    }else if(vectors){
      std::memcpy(dst+4,body,4);
      std::memcpy(dst+8,vectors,n-4);
      wide+=n>260;
    }else std::memcpy(dst+4,body,n);
    std::memcpy(dst,pair,4);
    header.payloadBytes+=total;
    ++header.recordCount;
    return true;
  }
'''+a)


def receipts(s):
    # Keep cold-path retire and epoch invalidation. Cached slots are values.
    s=swap(s,'resetPhase_=ResetPhase::Frozen;return true;',
           'cache121.fill(Cached121{});resetPhase_=ResetPhase::Frozen;return true;')
    s=swap(s,'std::array<Cached121,256>','std::array<Cached121,4096>')
    s=swap(s,'(key^(key>>8)^(key>>16))&255u','key&4095u')
    a='  bool lookup121('
    return swap(s,a,'''  bool resolve125(const TrustedIdentity& id,uint32_t source,Kind expected,
                  ResourceToken& out,uint32_t& misses) noexcept {
    auto& item=cache121[bucket121(source)];
    if(source && item.source==source && item.token.kind==uint16_t(expected)){
      out=item.token;
      return true;
    }
    ++misses;
    if(!source || !lookup(id,source,expected,&out))return false;
    item={source,out};
    return true;
  }
'''+a)


def commands(s):
    a=s.index('      if(mode124()){')
    b=s.index('      lease.hits=lease.slow',a)
    s=s[:a]+'''      auto& b125=counts121();auto& f125=counts122();
      if(lease.hits || lease.slow)try{
        Logger::info("M125_RAW frames=120 hits="+std::to_string(lease.hits)+
          " misses="+std::to_string(b125.cached)+" binds="+std::to_string(b125.binds)+" draws="+std::to_string(b125.draws)+
          " states="+std::to_string(f125.states)+" vs="+std::to_string(f125.vs)+
          " ps="+std::to_string(f125.ps));
      }catch(...){}
      b125={};f125={};
'''+s[b:]
    a=s.index('  static int mode124()')
    b=s.index('  static bool scalar120(',a)
    s=s[:a]+'''  template<class Emit>
  static bool try120(const ldb_m101_callsite::TrustedIdentity& id,uint32_t& uid,Emit emit){
    auto* span=LdbLease120::span125;
    if(!span || s_commandOwned)return false;
    auto& stream=pending108().stream;
    const auto n=stream.count();
    if(n>=ldb_m108::Limit-1 || stream.header.deviceEpoch!=id.deviceEpoch)return false;
    if(!(n&31u) && stream.due(std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count()))return false;
    if(!emit(stream))return false;
    uid=uint32_t(s_cmdUID);
    ++s_cmdUID;++s_cmdCounter;++span->hits;
    return true;
  }
'''+s[b:]
    s=swap(s,'lease.arm(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed,mode124()!=0);',
        '''{
          static const bool raw125=bridge_util::Config::getOption<bool>("client.m125Raw",false);
          if(raw125 && healthy() && identity.negotiatedFullV1 && identity.sourceDeviceIdentity &&
             s.header.sessionNonce==identity.sessionNonce && s.header.streamId==identity.streamId &&
             s.header.deviceEpoch==identity.deviceEpoch)
            lease.arm(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed);
        }''')
    a=s.index('      bool hit=false;',s.index('  static bool bind121('))
    b=s.index('      if(k==K::SetTexture)',a)
    s=s[:a]+'''      if(!receipts.resolve125(id,source,expected,token,counts121().cached))return false;
'''+s[b:]
    a=s.index('  static bool bind121(')
    b=s.index('  static Result m105SubmitOriginalTyped(',a)
    return s[:a]+s[a:b].replace('stream.append(','stream.fixed125(').replace('c.cached+=hit;','')+s[b:]


def client(s):
    s=swap(s,'mode==2 && (OriginalBridge::mode121() || OriginalBridge::mode124()==2)','mode==2')
    return swap(s,'(Bridge::mode121() || Bridge::mode124()==2) && ready()','ready()')


def device(s):
    start='if((EnableSync ? DeviceBridge::mode122() : DeviceBridge::mode124()==2) && !GlobalOptions::getSendAllServerResponses() &&\n       !l4d2_data::enabled.load(std::memory_order_relaxed))'
    assert s.count(start)==5
    for _ in range(5):
        a=s.index(start)
        b=s.index('}))return D3D_OK;',a)
        t=s[a:b].replace(start,'if constexpr(!EnableSync)').replace('try120<EnableSync,!EnableSync>','try120')
        t=t.replace('stream.append(','stream.fixed125(')
        t=t.replace('!m_resetState.ready() || !ctx122.enabled || ctx122.faulted ||','!m_resetState.ready() || ctx122.faulted ||')
        t=t.replace('ctx122.identity.sourceDeviceIdentity!=uint64_t(getId()) ||\n           ctx122.drawMode.load(std::memory_order_acquire)!=2','ctx122.identity.sourceDeviceIdentity!=uint64_t(getId())')
        s=s[:a]+t+s[b:]
    return s

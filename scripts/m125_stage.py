# SPDX-License-Identifier: MIT
"""Offline-only Direct113 specialization. No changes to the wire or DXVK."""
from pathlib import Path
from m105_stage_resource_capacity import swap


def install(util,patch,changes):
    changes[util/'m124_owner.h']=Path(__file__).with_name('m124_owner.h').read_bytes()
    patch(util/'m115_gate.h',lambda s:swap(s,'  LdbLease120 lease120;',"""  LdbLease120 lease120;
  bool enter125(int mode,LdbLease120::Guard& guard){
    return guard.enter(lease120,mode,normal);
  }"""))
    ipc=util/'ipc_full'
    patch(util/'m120_lease.h',lease)
    patch(ipc/'m108_stream.h',stream)
    patch(ipc/'m105_source_resource_receipts.h',receipts)
    patch(util/'util_bridgecommand.h',commands)
    patch(ipc/'m105_original_client_resource_callsites.h',client)
    patch(util.parent/'client/d3d9_device.cpp',device)
    patch(util.parent/'server/main.cpp',host)


def lease(s):
    return Path(__file__).with_name('m125_writer.h').read_text()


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
                  ResourceToken& out) noexcept {
    auto& item=cache121[bucket121(source)];
    if(source && item.source==source && item.token.kind==uint16_t(expected)){
      out=item.token;
      return true;
    }
    if(!source || !lookup(id,source,expected,&out))return false;
    item={source,out};
    return true;
  }
'''+a)


def cut(s,start,end,replacement=''):
    a=s.index(start)
    return s[:a]+replacement+s[s.index(end,a):]


def host(s):
    s=cut(s,'      // Sample a random 1/256','      if(!ldb_m105_create_device::originalGameOwner')
    return cut(s,'      ldb_m105uid::localTimes111=nullptr;','      // This fires once')


def commands(s):
    # Publish and reset the stream exactly as before. Skip only reporting.
    s=cut(s,'  static void present116()', '  static bool m108FlushLocked(')
    s=swap(s,'    if(command==Commands::IDirect3DSwapChain9_Present)present116();\n','')
    s=cut(s,'    delta116().totals.records+=s.count();','  static bool continuous115(',
          '    s={};\n    return true;\n  }\n')
    s=cut(s,'  static void record115(', '  static bool mode120(')
    s=cut(s,'    using Clock111=', '    const bool active115=')
    s=cut(s,'  struct Counts121 ', '  // Inside the M120 lease')
    s=cut(s,'      if(op==Op::Render106 || op==Op::Sampler106 || op==Op::Stage106)\n        ++delta116().totals.setters;', '      return true;')
    s=swap(s,'      using Op=ldb_m100::Opcode;\n      if(!ldb_m100::valid106','      if(!ldb_m100::valid106')
    s=''.join(line for line in s.splitlines(True) if not any(k in line for k in
        ('sample111','uint64_t open113=','++lease.slow;', '++delta116().totals.draws;',
         'auto& c=counts121();++c.binds;')))
    a=s.index('  struct Counts122 ')
    b=s.index('  static bool scalar120(',a)
    s=s[:a]+'''  static int writerMode125(){
    static const int mode=LdbLease120::normalize(
      bridge_util::Config::getOption<int>("client.m125RawMode",1));
    return mode;
  }
  static void downgrade125() noexcept {
    try{Logger::info("M125_WRITER mode=1 -> 0 foreign Writer takeover");}catch(...){}
  }
  template<class Emit>
#if defined(_MSC_VER)
  __forceinline
#else
  inline __attribute__((always_inline))
#endif
  static bool append125(const ldb_m101_callsite::TrustedIdentity& id,uint32_t& uid,Emit emit){
    auto& stream=pending108().stream;
    const auto n=stream.count();
    if(n>=ldb_m108::Limit-1 || stream.header.deviceEpoch!=id.deviceEpoch)return false;
    if(!(n&31u) && stream.due(std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count()))return false;
    if(!emit(stream))return false;
    uid=uint32_t(s_cmdUID);
    ++s_cmdUID;++s_cmdCounter;
    return true;
  }
  // Keep the record emitter in the caller. Passing it to a non-inlined
  // policy helper spills all of its captures even on a RAW hit.
#if defined(_MSC_VER)
  __declspec(noinline)
#else
  __attribute__((noinline))
#endif
  static bool enter125(LdbLease120::Guard& guard){
    const int mode=writerMode125();
    if(mode==2 || !s_pWriterChannel || !mode120())return false;
    return s_pWriterChannel->m_mutex.enter125(mode,guard);
  }
  template<class Emit>
  static bool try120(const ldb_m101_callsite::TrustedIdentity& id,uint32_t& uid,Emit emit){
    if(s_commandOwned)return false;
    if(LdbLease120::span125)return append125(id,uid,emit);
    LdbLease120::Guard guard;
    return enter125(guard) && append125(id,uid,emit);
  }
'''+s[b:]
    s=swap(s,'lease.arm(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed);',
        '''{
          if(healthy() && identity.negotiatedFullV1 && identity.sourceDeviceIdentity &&
             s.header.sessionNonce==identity.sessionNonce && s.header.streamId==identity.streamId &&
             s.header.deviceEpoch==identity.deviceEpoch)
            lease.authorize(writerMode125(),calls->kind==ldb_m101_callsite::CallKind::DrawIndexed,&downgrade125);
        }''')
    a=s.index('      bool hit=false;',s.index('  static bool bind121('))
    b=s.index('      if(k==K::SetTexture)',a)
    s=s[:a]+'''      if(!receipts.resolve125(id,source,expected,token))return false;
'''+s[b:]
    a=s.index('  static bool bind121(')
    b=s.index('  static Result m105SubmitOriginalTyped(',a)
    s=s[:a]+s[a:b].replace('stream.append(','stream.fixed125(')+s[b:]
    # Pass the ordinary function arguments before building a capture. This
    # isolates mutex/owner state and closure storage from the RAW stack frame.
    for name,args in [('bind121','id,receipts,k,source,stage,offset,stride'),
                      ('draw121','id,draw,uid'),('scalar120','id,op,data'),
                      ('floats120','id,kind,start,data,count'),('mapped120','id,auth,call,uid')]:
        a=s.index('  static bool '+name+'(')
        b=s.index('{',a)+1
        end=s.index('\n  }',b)+4
        signature=s[a:b]
        body=s[b:end].replace('return try120(', 'return append125(')
        # Reject uploads before attempting any Writer access, as RC3 did.
        prefix=''
        if name=='mapped120':
            pos=body.index('    return append125(')
            prefix=body[:pos]
            body='\n'+body[pos:]
        extra='  template<class Receipts>\n' if name=='bind121' else ''
        fast=signature+prefix+'\n    if(s_commandOwned)return false;\n    if(!LdbLease120::span125)return guarded_'+name+'('+args+');'+body
        slow=extra+"""#if defined(_MSC_VER)
  __declspec(noinline)
#else
  __attribute__((noinline))
#endif
"""+signature.replace(name,'guarded_'+name)+"""
    LdbLease120::Guard guard;
    if(!enter125(guard))return false;"""+('\n    using K=ldb_m101_callsite::CallKind;' if name=='mapped120' else '')+body
        s=s[:a]+fast+'\n'+slow+s[end:]
    return s


def client(s):
    s=swap(s,'mode==2 && OriginalBridge::mode121()','mode==2')
    return swap(s,'Bridge::mode121() && ready()','ready()')


def device(s):
    start='  if constexpr(EnableSync){\n    if(DeviceBridge::mode122() && !GlobalOptions::getSendAllServerResponses() &&\n       !l4d2_data::enabled.load(std::memory_order_relaxed))'
    assert s.count(start)==5
    for _ in range(5):
        a=s.index(start)
        b=s.index('}))return D3D_OK;',a)
        t=s[a:b].replace(start,'  {\n    if constexpr(!EnableSync)').replace('try120<true>','try120')
        t=t.replace('stream.append(','stream.fixed125(')
        t=t.replace('!m_resetState.ready() || !ctx122.enabled || ctx122.faulted ||','!m_resetState.ready() || ctx122.faulted ||')
        t=t.replace('ctx122.identity.sourceDeviceIdentity!=uint64_t(getId()) ||\n           ctx122.drawMode.load(std::memory_order_acquire)!=2','ctx122.identity.sourceDeviceIdentity!=uint64_t(getId())')
        t=''.join(line for line in t.splitlines(True) if '++DeviceBridge::' not in line)
        # Only synchronized devices acquire the existing D3D device lock.
        end=s.index('\n    }',b)+6
        unsync=t+s[b:end]
        locked=unsync[unsync.index('      auto& ctx122='):]
        s=s[:a]+unsync+' else {\n      BRIDGE_DEVICE_LOCKGUARD();\n'+locked+s[end:]
    return s

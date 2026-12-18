# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def install(util,changes,patch):
    changes[util/'m124_owner.h']=Path(__file__).with_name('m124_owner.h').read_bytes()
    patch(util/'m120_lease.h',lease)
    patch(util/'util_bridgecommand.h',commands)
    patch(util/'ipc_full/m105_original_client_resource_callsites.h',client)
    patch(util.parent/'client/d3d9_device.cpp',device)


def lease(s):
    s=swap(s,'#include "m122_front.h"','#include "m122_front.h"\n#include "m124_owner.h"')
    s=swap(s,'  void arm(bool indexed) noexcept {','  LdbOwner124 owner124;\n  void arm(bool indexed,bool use124=false) noexcept {')
    s=swap(s,'      ++grants;','      ++grants;\n      if(use124)owner124.arm();')
    return swap(s,'  void revoke() noexcept {','  void revoke() noexcept {\n    owner124.close();')


def commands(s):
    anchor='  template<bool Front=false,class Emit>'
    s=swap(s,anchor,'''  static int mode124(){
    static const auto mode=bridge_util::Config::getOption<int>("client.m124Mode",0);
    static const int enabled=(mode==1 || mode==2) && mode120() && !mode121() && !mode122() ? mode : 0;
    return enabled;
  }
  template<bool Front=false,bool OwnerOnly=false,class Emit>''')
    anchor='    ldb117::Lease123 trace123;'
    s=swap(s,anchor,'''    if(!Front && mode124()){
      auto& owner=lease.owner124;
      LdbOwner124::Use use(owner);
      if(use.held){
        auto& stream=pending108().stream;
        const auto n=stream.count();
        const auto& h=stream.header;
        if(n>=ldb_m108::Limit-1 || !healthy() || h.sessionNonce!=id.sessionNonce ||
           h.streamId!=id.streamId || h.deviceEpoch!=id.deviceEpoch ||
           !id.negotiatedFullV1 || !id.sourceDeviceIdentity)return false;
        if(!(n&7u) && stream.due(std::chrono::duration_cast<std::chrono::microseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count()))return false;
        if(!emit(stream))return false;
        uid=uint32_t(s_cmdUID);
        ++s_cmdUID;++s_cmdCounter;++lease.hits;++owner.hits;
        return true;
      }
    }
    if constexpr(OwnerOnly)return false;
'''+anchor)
    s=swap(s,'lease.arm(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed);',
             'lease.arm(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed,mode124()!=0);')
    # Share M121 record layout but always consult the live receipt in MINIMAL.
    s=swap(s,'      if(!receipts.lookup121(id,source,expected,token,hit))return false;',
             '''      if(mode124()==2){
        if(!receipts.lookup(id,source,expected,&token))return false;
      }else if(!receipts.lookup121(id,source,expected,token,hit))return false;''')
    anchor='      lease.hits=lease.slow=lease.grants=0;'
    return swap(s,anchor,'''      if(mode124()){
        auto& o=lease.owner124;
        auto& b=counts121();auto& f=counts122();
        if(lease.hits || lease.slow)try{
          Logger::info("M124_OWNER frames=120 mode="+std::to_string(mode124())+
            " owner="+std::to_string(o.hits)+" retired="+std::to_string(o.retired)+
            " binds="+std::to_string(b.binds)+" draws="+std::to_string(b.draws)+
            " states="+std::to_string(f.states)+" vs="+std::to_string(f.vs)+" ps="+std::to_string(f.ps));
        }catch(...){}
        o.hits=0;b={};f={};
      }
'''+anchor)


def client(s):
    s=swap(s,'if(mode==2 && OriginalBridge::mode121())',
           'if(mode==2 && (OriginalBridge::mode121() || OriginalBridge::mode124()==2))')
    return swap(s,'if(Bridge::mode121() && ready() &&',
                'if((Bridge::mode121() || Bridge::mode124()==2) && ready() &&')


def device(s):
    # Reuse the five M122 bodies, but do not enter the fused M122 lock
    # protocol for the opt-in unsynchronized device specialization.
    s=swap(s,'''  if constexpr(EnableSync){
    if(DeviceBridge::mode122() &&''','''  {
    if((EnableSync ? DeviceBridge::mode122() : DeviceBridge::mode124()==2) &&''',5)
    return swap(s,'if(DeviceBridge::try120<true>(ctx122.identity,',
                'if(DeviceBridge::try120<EnableSync,!EnableSync>(ctx122.identity,',5)

# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def install(util,changes,patch):
    changes[util/'m120_lease.h']=Path(__file__).with_name('m120_lease.h').read_bytes()
    def gate(s):
        s=swap(s,'#include "m119_probe.h"','#include "m119_probe.h"\n#include "m120_lease.h"')
        s=swap(s,'  LdbRuns119 runs119;', '  LdbRuns119 runs119;\n  LdbLease120 lease120;')
        return swap(s,'    normal.lock();','    normal.lock();\n    lease120.revoke();')
    patch(util/'m115_gate.h',gate)
    patch(util/'util_bridgecommand.h',commands)
    patch(util/'ipc_full/m105_original_client_resource_callsites.h',client)


def client(s):
    anchor='  ldb_m100::State106 data{a,b,c};'
    s=swap(s,anchor,anchor+'''
  if(!recording116 && Bridge::mode120() && ready() &&
     Bridge::scalar120(runtime().identity,op,data))return true;''')
    anchor='    Call span{};span.kind=kind;span.startRegister=start;'
    return swap(s,anchor,'''    if(Bridge::mode120() && ready() &&
       Bridge::floats120(runtime().identity,kind,start,data,n))return true;
'''+anchor)


def commands(s):
    anchor='  static Result m105SubmitOriginalTyped('
    s=swap(s,anchor,Path(__file__).with_name('m120_append.inc').read_text()+anchor)
    anchor='    auto& q=s_pWriterChannel->commands;\n    using Clock111='
    s=swap(s,anchor,'''    if(count==1 && mode120() && mapped120(identity,authority,*calls,firstUidOut))
      return Result::Success;
'''+anchor)
    anchor='    lock.unlock();\n    if(sample111)record115('
    s=swap(s,anchor,'''    if(mode120()){
      auto& lease=s_pWriterChannel->m_mutex.lease120;
      ++lease.slow;
      if(s.count() && !p.borrowed && p.span.active && s.header.reserved==ldb_m100::Direct113 &&
         s_cmdUID<UINT32_MAX-ldb_m108::Limit && s_cmdCounter<UINT32_MAX-ldb_m108::Limit &&
         s.first+s.count()==s_cmdUID && s.header.firstSequence+s.count()==s_cmdCounter)
        lease.arm(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed);
    }
'''+anchor)
    anchor='    if(++t.frames%120)return;'
    return swap(s,anchor,anchor+'''
    if(mode120()){
      auto& lease=s_pWriterChannel->m_mutex.lease120;
      if(lease.slow || lease.hits)try{
        Logger::info("M120_LEASE frames=120 hits="+std::to_string(lease.hits)+
          " slow="+std::to_string(lease.slow)+" grants="+std::to_string(lease.grants));
      }catch(...){}
      lease.hits=lease.slow=lease.grants=0;
    }''')

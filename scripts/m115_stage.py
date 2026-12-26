# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def source(name):
    return Path(__file__).with_name('m115_'+name).read_text('utf8')


def install(util,changes,patch):
    changes[util/'m115_gate.h']=source('gate.h').encode()
    def channel(s):
        s=swap(s,'#include <mutex>','#include <mutex>\n#include "m115_gate.h"')
        return swap(s,'mutable std::mutex m_mutex;', 'mutable LdbWriter115 m_mutex;')
    def locks(s):
        anchor='<std::mutex> lock(s_pWriterChannel->m_mutex'
        assert anchor in s
        return s.replace(anchor,'<LdbWriter115> lock(s_pWriterChannel->m_mutex')
    patch(util/'util_ipcchannel.h',channel)
    patch(util/'util_bridgecommand.cpp',locks)
    patch(util/'util_bridgecommand.h',lambda s:locks(commands(s)))


def commands(s):
    start=s.index('  static Result m105SubmitOriginalTyped(')
    i=s.index('    if(sample111){\n      auto end111=',start)
    j=s.index('    firstUidOut=first;',i)
    probe=s[i:j].replace('    if(sample111){','''  static void record115(std::chrono::steady_clock::time_point start111,
      std::chrono::steady_clock::time_point locked111,unsigned opens113,
      uint64_t open113,bool fast115,uint32_t authenticatedEpoch){
      using Clock111=std::chrono::steady_clock;
      static thread_local unsigned hits115=0;
      hits115+=fast115;''')
    probe=probe.replace('" write_ns="','" continuous_hits="+std::to_string(hits115)+" write_ns="').replace('waitNs=writeNs=', 'hits115=0;waitNs=writeNs=')
    s=s[:i]+'''    lock.unlock();
    if(sample111)record115(start111,locked111,opens113,open113,false,authenticatedEpoch);
'''+s[j:]
    anchor='    if(sample111)start111=Clock111::now();'
    s=swap(s,anchor,anchor+'\n'+source('try.inc'))
    anchor='    if(sample111)locked111=Clock111::now();\n    if(!healthy()'
    s=swap(s,anchor,'    if(active115)s_pWriterChannel->m_mutex.enableLocked();\n'+anchor)
    return s[:start]+source('append.inc')+probe+s[start:]

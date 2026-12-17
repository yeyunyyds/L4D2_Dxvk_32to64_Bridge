# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def install(util,changes,patch):
    changes[util/'m119_probe.h']=Path(__file__).with_name('m119_probe.h').read_bytes()
    def gate(s):
        s=swap(s,'#include <thread>','#include <thread>\n#include "m119_probe.h"')
        s=swap(s,'  void lock(){','  LdbRuns119 runs119;\n  void lock(){')
        return swap(s,'    normal.lock();','''    normal.lock();
    if(runs119.enabled)runs119.gate(std::this_thread::get_id());''')
    patch(util/'m115_gate.h',gate)
    patch(util/'util_bridgecommand.h',commands)


def commands(s):
    anchor='    if(active115)s_pWriterChannel->m_mutex.enableLocked();'
    s=swap(s,anchor,anchor+'''
    static const bool probe119=bridge_util::Config::getOption<bool>("client.m119Probe",false);
    auto& r119=s_pWriterChannel->m_mutex.runs119;
    if(probe119 && !active115 && !r119.enabled){
      r119.enabled=true;r119.gate(std::this_thread::get_id());
    }''')
    anchor='    if(p.failed)return Result::Failure;\n    lock.unlock();'
    s=swap(s,anchor,'''    if(p.failed)return Result::Failure;
    if(r119.enabled){
      const bool upload119=calls->upload108 || calls->loan110 ||
        (calls->kind==ldb_m101_callsite::CallKind::Extended106 && calls->op106==ldb_m100::Opcode::Update106);
      r119.submit(count,authenticatedEpoch,count==1 && !upload119 && s.count() && !p.borrowed,upload119);
    }
    lock.unlock();''')
    anchor='    delta116().totals.records+=s.count();'
    s=swap(s,anchor,'''    auto& stats119=s_pWriterChannel->m_mutex.runs119;
    if(stats119.enabled)stats119.publish(rollover116);
'''+anchor)
    anchor='    if(command==Commands::IDirect3DSwapChain9_Present)present116();'
    s=swap(s,anchor,'''    auto& gate119=s_pWriterChannel->m_mutex.runs119;
    if(gate119.enabled){
      ++gate119.commands;
      gate119.resets+=command==Commands::IDirect3DDevice9Ex_Reset || command==Commands::IDirect3DDevice9Ex_ResetEx;
    }
'''+anchor)
    anchor='    if(++t.frames%120)return;'
    return swap(s,anchor,anchor+'''
    auto& stats119=s_pWriterChannel->m_mutex.runs119;
    if(stats119.enabled){
      if(stats119.calls)try{Logger::info(stats119.report());}catch(...){}
      stats119=LdbRuns119{};stats119.enabled=true;
    }''')

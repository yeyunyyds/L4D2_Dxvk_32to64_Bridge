# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def install(util,changes,patch):
    client=util.parent/'client'
    patch(util/'ipc_full/m117_probe.h',probe)
    patch(util/'util_bridgecommand.h',commands)
    patch(client/'lockable_buffer.h',buffers)
    patch(client/'d3d9_device.cpp',device)
    patch(util.parent/'server/main.cpp',host)


def probe(s):
    anchor='template<class Emit>'
    s=swap(s,anchor,Path(__file__).with_name('m123_detail.inc').read_text()+anchor)
    return swap(s,'    emit(line);','    const auto extra=detail123(side,frames,uid);\n    emit(line);emit(extra);')


def commands(s):
    anchor='#include "ipc_full/m108_stream.h"'
    s=swap(s,anchor,anchor+'\n#include "ipc_full/m117_probe.h"')
    anchor='    LdbLease120::Scope scope(lease,Front);'
    s=swap(s,anchor,'    ldb117::Lease123 trace123;\n'+anchor)
    s=swap(s,'    if(!emit(stream))return false;','''    if(trace123.start)trace123.enter=ldb117::now();
    if(!emit(stream))return false;
    if(trace123.start)trace123.emitted=ldb117::now();''')
    anchor='    std::unique_lock<LdbWriter115> lock(s_pWriterChannel->m_mutex);\n    if(active115)'
    s=swap(s,anchor,'''    ldb117::Slow123 slow123;
    std::unique_lock<LdbWriter115> lock(s_pWriterChannel->m_mutex);
    if(slow123.start)slow123.held=ldb117::now();
    if(active115)''')
    anchor='      lease.hits=lease.slow=lease.grants=0;'
    return swap(s,anchor,'''      if(ldb117::on()){
        ldb117::work123[0]=lease.hits;ldb117::work123[1]=lease.slow;
        ldb117::work123[2]=t.draws;ldb117::work123[3]=t.records;
      }
'''+anchor)


def buffers(s):
    for name,op in [('lock','Lock'),('unlock','Unlock')]:
        a=s.index('  HRESULT '+name+'(')
        b=s.index('{',a)+1
        s=s[:b]+f'\n    ldb117::Span123 buffer123(bIsVertexBuffer?ldb117::V{op}:ldb117::I{op},ldb117::pick123());'+s[b:]
    anchor='      m_dataTrace.upload(size, m_bUseSharedHeap, m_optimizedLock && !m_bUseSharedHeap);'
    return swap(s,anchor,anchor+'''
      if(ldb117::on())ldb117::upload123[bIsVertexBuffer?0:1].fetch_add(size,std::memory_order_relaxed);''')


def device(s):
    for part,names in [('Texture','SetTexture'),('Shader','SetVertexShader SetPixelShader'),
                       ('Geometry','SetStreamSource SetIndices SetVertexDeclaration')]:
        for name in names.split():
            a=s.index('>::'+name+'(')
            b=s.index('  ldb117::Scope api117(ldb117::Binding,ldb117::sampled());',a)
            assert b-a<600
            s=s[:b]+f'  ldb117::Span123 api123(ldb117::{part}Api,ldb117::sampled());'+s[s.index('\n',b):]
    return s


def host(s):
    anchor='        static thread_local uint64_t totals111[13]{};'
    return swap(s,anchor,'''        if(ldb117::on()){
          static const auto hz123=[](){LARGE_INTEGER f{};QueryPerformanceFrequency(&f);return f.QuadPart;}();
          ldb117::host123(times111,hz123);
        }
'''+anchor)

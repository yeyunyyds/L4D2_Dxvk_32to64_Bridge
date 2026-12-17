# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def source(name):
    return Path(__file__).with_name('m116_'+name).read_text('utf8')


def install(util,changes,patch):
    ipc=util/'ipc_full'
    changes[ipc/'m116_delta.h']=source('delta.h').encode()
    patch(ipc/'m101_d3d9_typed_mapper.h',lambda s:swap(s,'struct Call {','struct Call {\n  bool recording116=false;'))
    def client(s):
        s=swap(s,'bool state(Op op,uint32_t a=0,uint32_t b=0,uint32_t c=0) {',
               'bool state(Op op,uint32_t a=0,uint32_t b=0,uint32_t c=0,bool recording116=false) {')
        return swap(s,'call.op106=op;\n  call.payload106=reinterpret_cast<uint8_t*>(&data);',
            'call.op106=op;call.recording116=recording116;\n  call.payload106=reinterpret_cast<uint8_t*>(&data);')
    patch(ipc/'m105_original_client_resource_callsites.h',client)
    patch(util/'util_bridgecommand.h',commands)
    patch(util.parent/'client/d3d9_device.cpp',device)


def commands(s):
    s=swap(s,'#include "ipc_full/m108_stream.h"','#include "ipc_full/m108_stream.h"\n#include "ipc_full/m116_delta.h"')
    s=swap(s,'  static bool m108FlushLocked(){',source('bridge.inc')+'''
  static bool m108FlushLocked(bool rollover116=false){
    if(rollover116)delta116().freeze();else delta116().boundary();''')
    s=swap(s,'    if(auto mask=ldb_m100::features109(s.header.reserved)){',
        '    delta116().totals.records+=s.count();\n    if(auto mask=ldb_m100::features109(s.header.reserved)){')
    s=swap(s,'    return m105OriginalResetWriterBarrier().admitOriginalCommand(',
        '    if(command==Commands::IDirect3DSwapChain9_Present)present116();\n    return m105OriginalResetWriterBarrier().admitOriginalCommand(')
    s=swap(s,'s.append(one.opcode,data,one.bytes,call.upload108,call.span109?call.vectors:nullptr)',
           'append116(s,one.opcode,data,one.bytes,call)')
    s=swap(s,'        if(tail){\n          if(inPlace)', '        if(inPlace)delta116().boundary();\n        if(tail){\n          if(inPlace)')
    return swap(s,'&& !m108FlushLocked())\n          throw std::runtime_error("M108', '&& !m108FlushLocked(true))\n          throw std::runtime_error("M108',2)


def device(s):
    for name in ['RenderState','TextureStageState','SamplerState']:
        a=s.index('>::Set'+name+'(')
        b=s.index('WAIT_FOR_OPTIONAL_SERVER_RESPONSE("Set'+name+'()',a)
        section=s[a:b]
        section=swap(section,'UID currentUID = 0;', 'UID currentUID = 0;\n  bool recording116=false;')
        section=swap(section,'if (m_stateRecording) {','recording116=!!m_stateRecording;\n      if (m_stateRecording) {')
        section=swap(section,'          return S_OK;', '''#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
          ldb_m116::upstream.fetch_add(1,std::memory_order_relaxed);
#endif
          return S_OK;''',2)
        section=swap(section,',Value))) {',',Value,'+('0,' if name=='RenderState' else '')+'recording116))) {')
        s=s[:a]+section+s[b:]
    return s

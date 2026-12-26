# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def install(util,changes,patch):
    ipc=util/'ipc_full'
    client=util.parent/'client'
    changes[ipc/'m117_probe.h']=Path(__file__).with_name('m117_probe.h').read_bytes()
    patch(ipc/'pscs_stream.h',lambda s:swap(swap(s,'#include <cstring>',
           '#include <cstring>\n#include "m117_probe.h"'),'        const auto r=c.wait(true,',
           '        ldb117::Scope credit117(ldb117::Credit);\n        const auto r=c.wait(true,'))
    patch(ipc/'message_queue.h',queue)
    patch(util/'util_scopedlock.h',lambda s:swap(swap(s,'#include <type_traits>',
        '#include <type_traits>\n#include "ipc_full/m117_probe.h"'),'        pObj->lockImpl();',
        '        ldb117::Scope lock117(ldb117::DeviceLock,ldb117::sampled());\n        pObj->lockImpl();'))
    patch(util/'util_bridgecommand.cpp',lambda s:swap(s,'  l4d2_api_wait::Span apiResponseTiming(',
        '  ldb117::Scope reply117(ldb117::Response,ldb117::on() && command==Commands::Bridge_Response);\n  l4d2_api_wait::Span apiResponseTiming('))
    patch(client/'d3d9_query.cpp',query)
    patch(client/'d3d9_device.cpp',device)
    patch(client/'d3d9_swapchain.cpp',present)
    patch(util.parent/'server/main.cpp',host)


def queue(s):
    s=swap(s,'        ldb_ipc_v2::Metrics metrics;\n        const auto r = m_channel.wait(',
           '        ldb117::Scope pool117(ldb117::Pool);\n        ldb_ipc_v2::Metrics metrics;\n        const auto r = m_channel.wait(')
    s=swap(s,'      bool grown = false;', '      ldb117::Scope grow117(ldb117::Pool);\n      bool grown = false;')
    s=swap(s,'          bool interrupted = false;', '          ldb117::Scope empty117(ldb117::Empty,ldb117::deviceReader);\n          bool interrupted = false;')
    s=swap(s,'              shared.cold.producerPid.load(), metrics);',
           '              shared.cold.producerPid.load(), metrics);\n          empty117.finish();')
    return swap(s,'      span.upload.bytes=committed;', '      ldb117::Scope publish117(ldb117::Publish);\n      span.upload.bytes=committed;')


def query(s):
    s=swap(s,'  l4d2_api_wait::ApiScope apiTiming(l4d2_api_wait::Api::QueryGetData);',
           '''  ldb117::Scope query117(ldb117::QueryApi);
  if(ldb117::on() && (dwGetDataFlags&D3DGETDATA_FLUSH))++ldb117::flushes;
  l4d2_api_wait::ApiScope apiTiming(l4d2_api_wait::Api::QueryGetData);''')
    s=swap(s,'  WAIT_FOR_SERVER_RESPONSE("Direct3DQuery9_LSS::GetData()',
           '  ldb117::Scope wait117(ldb117::QueryWait);\n  WAIT_FOR_SERVER_RESPONSE("Direct3DQuery9_LSS::GetData()')
    a=s.index('  HRESULT hresult = DeviceBridge::get_data();',s.index('ldb117::Scope wait117'))
    b=s.index('\n',a)
    return s[:a]+'  wait117.finish();\n'+s[a:b]+'\n  if(ldb117::on() && hresult==S_FALSE)++ldb117::pending;'+s[b:]


def device(s):
    for name,methods in [('Draw','DrawIndexedPrimitive'),('State','SetRenderState SetSamplerState SetTextureStageState'),
                         ('Binding','SetTexture SetVertexShader SetPixelShader SetStreamSource SetIndices SetVertexDeclaration'),
                         ('Constants','SetVertexShaderConstantF SetPixelShaderConstantF')]:
        for method in methods.split():
            a=s.index('>::'+method+'(')
            b=s.index('try {',a)+5
            assert b-a<500
            s=s[:b]+f'\n  ldb117::Scope api117(ldb117::{name},ldb117::sampled());'+s[b:]
    return s


def present(s):
    anchor='  l4d2_api_wait::ApiScope apiTiming(l4d2_api_wait::Api::SwapChainPresent);'
    s=swap(s,anchor,'''  static const bool audit117=bridge_util::Config::getOption<bool>("client.m117Audit",false);
  if(audit117)ldb117::enabled.store(true,std::memory_order_relaxed);
  ldb117::Scope present117(ldb117::Present);
  uint32_t uid117=0;uint64_t stamp117=0;
'''+anchor)
    a=s.index('    if (c.finish()',s.index('ClientMessage c(Commands::IDirect3DSwapChain9_Present,'))
    s=s[:a]+'''    if(audit117){uid117=uint32_t(c.get_uid());stamp117=ldb117::now();}
'''+s[a:]
    end=s.index('\n  }',a)+4
    return s[:end]+"""
  if(audit117)ldb117::mark("client",uid117,stamp117,[](const std::string& line){Logger::info(line);});
"""+s[end:]


def host(s):
    anchor='    if(DeviceBridge::m105OriginalHeadReady()) {'
    s=swap(s,anchor,anchor+'\n      ldb117::Scope typed117(ldb117::Typed);')
    anchor='    l4d2_api_wait::ApiScope apiHandlerTiming(l4d2_api_wait::commandApi(rpcHeader.command));'
    s=swap(s,anchor,'    ldb117::Scope legacy117(ldb117::Legacy);\n'+anchor)
    anchor='      case IDirect3DSwapChain9_Present:\n      {'
    s=swap(s,anchor,anchor+'''
        static const bool audit117=bridge_util::Config::getOption<bool>("server.m117Audit",false);
        if(audit117)ldb117::enabled.store(true,std::memory_order_relaxed);
        ldb117::deviceReader=audit117;
        const uint64_t stamp117=audit117?ldb117::now():0;''')
    anchor='          return pSwapChain->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion, dwFlags);\n        });'
    s=swap(s,anchor,'''          ldb117::Scope present117(ldb117::Present);
'''+anchor+'''
        if(audit117)ldb117::mark("host",uint32_t(currentUID),stamp117,[](const std::string& line){Logger::info(line);});''')
    anchor='          hresult = l4d2_api_wait::backend([&]() { return pQuery->GetData('
    return swap(s,anchor,'          ldb117::Scope query117(ldb117::QueryBackend);\n'+anchor)

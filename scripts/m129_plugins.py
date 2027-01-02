# SPDX-License-Identifier: MIT
"""HEV2 x86 Client and x64 Host source overlay."""
from pathlib import Path
from m105_stage_resource_capacity import swap

HERE=Path(__file__).resolve().parent
SDK=HERE.parent/'plugins/host'


def commands(s):
    for name,value in [('Activate','0xff01'),('Message','0xff02')]:
        op='Bridge_HostExtension'+name
        if value in s.lower(): raise ValueError('Device opcode collision: '+value)
        key='    Bridge_TestReadbackRecovery = 0xff00,'
        s=swap(s,key,f'    {op} = {value},\n'+key)
        key='    case Bridge_TestReadbackRecovery:'
        s=swap(s,key,f'    case {op}: return "{op}";\n'+key)
    return s


def client_header(s):
    return swap(s,'  void setupFPU();','''  void setupFPU();
  uint32_t m_hostExtensionState=0;
  DWORD m_hostExtensionThread=0;
public:
  HRESULT submitHostExtension(uint32_t channel,uint32_t type,const void* data,uint32_t bytes);''')


def client(s):
    s=swap(s,'#include "d3d9_device.h"','#include "d3d9_device.h"\n#include "m129_stream.h"')
    key='  if (riid == __uuidof(IUnknown)'
    s=swap(s,key,'''  if (riid == ldb_extension::StreamGuid) {
    if(!bridge_util::Config::getOption<bool>("server.plugins",false))return E_NOINTERFACE;
    auto* stream=new(std::nothrow) ldb_extension::Stream<Direct3DDevice9Ex_LSS>(this);
    if(!stream)return E_OUTOFMEMORY;
    *ppvObj=static_cast<ldb_extension::IStream*>(stream);
    return S_OK;
  }
'''+key)
    key='// Always instantiate non-syncable variant'
    return swap(s,key,(HERE/'m129_submit.inc').read_text()+key)


def bracket(s,needle,prefix,before,after,end):
    if s.count(needle)!=1: raise ValueError(needle)
    i=s.index(needle)
    a=s.rindex(prefix,0,i)
    b=s.index(end,i)+len(end)
    return s[:a]+before+'\n'+s[a:b]+'\n'+after+s[b:]


def host(s):
    key='#include "steam_availability_diagnostics.h"'
    s=swap(s,key+'\n',key+'\n#include "m129_host.h"\n')
    s=swap(s,'#include "m129_host.h"', '''#include "m129_host.h"
#include "hev2_exit.h"
static Hev2ClientExit hev2ClientExit;''')
    key='case Bridge_Terminate:\n      {'
    s=swap(s,key,key+'\n        hev2ClientExit.onTerminate();')
    key='    l4d2_peer_error::show("client", exitCode, showClientExitCrashDialog);'
    s=swap(s,key,'''    if (hev2ClientExit.shouldCheckReport(showClientExitCrashDialog)) {
  '''+key+'''
    }''')
    # onStart may resolve optional Remote DXVK exports. The module must be
    # loaded but must not have created its D3D9/Vulkan instance yet.
    key='    if (nullptr == (gpD3D = Direct3DCreate9(D3D_SDK_VERSION))) {'
    s=swap(s,key,'''    if (Config::getOption<bool>("server.plugins", false))
    {
      ldb_host::wsiAvailable = GetProcAddress(ghModule, "LdbHev2RegisterWsiV2") &&
        GetProcAddress(ghModule, "LdbHev2ReleaseWsiV2");
      ldb_host::idleFault = ldb_host::disablePresent;
      ldb_host::pinOutput = reinterpret_cast<ldb_host::PinOutput>(
        GetProcAddress(ghModule, "LdbHev2PinOutputV2"));
      ldb_host::dropOutput = [](void* surface) { static_cast<IDirect3DSurface9*>(surface)->Release(); };
      ldb_host::outputSurface = reinterpret_cast<LDBOutputSurfaceV2>(
        GetProcAddress(ghModule, "LdbHev2OutputSurfaceV2"));
      ldb_host::primarySwapchain = ldb_host::isPrimarySwapchain;
      ldb_host::setOrigin = reinterpret_cast<ldb_host::SetOrigin>(
        GetProcAddress(ghModule, "LdbHev2SetOriginV2"));
      ldb_host::outputBatch = reinterpret_cast<LDBPresentBatchV2>(
        GetProcAddress(ghModule, "LdbHev2PresentBatchV2"));
    }
    ldb_host::initialize(Config::getOption<bool>("server.plugins", false),
                         [](const char* message) { Logger::info(message); });
'''+key)
    for cast in ('','(IDirect3DDevice9Ex*) '):
        key='          gpD3DDevices[pHandle] = '+cast+'pD3DDevice;'
        s=swap(s,key,key+'\n          ldb_host::dispatch(ldb_host::DeviceCreated,pHandle,pD3DDevice,currentUID);')
    key='        safeDestroy(pD3DDevice, pD3DDeviceHandle);'
    s=swap(s,key,'''        ldb_host::dispatch(ldb_host::DeviceDestroy,pD3DDeviceHandle,pD3DDevice,currentUID);
        if(ldb_host::initialized)ldb_host::streams().erase(pD3DDeviceHandle);
'''+key)
    for method,flag in [('Reset',''),('ResetEx',',ldb_host::ResetEx')]:
        s=bracket(s,'->'+method+'(&PresentationParameters','        const auto resetStart =',
            '        ldb_host::dispatch(ldb_host::BeforeReset,pD3DDeviceHandle,pD3DDevice,currentUID,S_OK'+flag+');',
            '        ldb_host::dispatch(ldb_host::AfterReset,pD3DDeviceHandle,pD3DDevice,currentUID,hresult'+flag+');','});')
    prefix='        const auto hresult = l4d2_api_wait::backend([&]() {'
    s=bracket(s,'return pD3DDevice->Present(',prefix,
        '        ldb_host::dispatch(ldb_host::BeforePresent,pD3DDeviceHandle,pD3DDevice,currentUID);',
        '        ldb_host::dispatch(ldb_host::AfterPresent,pD3DDeviceHandle,pD3DDevice,currentUID,hresult);','});')
    s=bracket(s,'return pSwapChain->Present(',prefix,'''        IDirect3DDevice9* extensionDevice=nullptr;
        uint32_t extensionId=0;
        if(ldb_host::active() && SUCCEEDED(pSwapChain->GetDevice(&extensionDevice)) && extensionDevice){
          for(const auto& entry:gpD3DDevices)
            if(entry.second==extensionDevice){extensionId=entry.first;break;}
          ldb_host::dispatch(ldb_host::BeforePresent,extensionId,extensionDevice,currentUID,S_OK,ldb_host::SwapChain,pSwapChain);
        }''','''        if(extensionDevice){
          ldb_host::dispatch(ldb_host::AfterPresent,extensionId,extensionDevice,currentUID,hresult,ldb_host::SwapChain,pSwapChain);
          extensionDevice->Release();
        }''','});')
    for method in ('DrawPrimitive','DrawIndexedPrimitive','DrawPrimitiveUP','DrawIndexedPrimitiveUP'):
        s=bracket(s,'pD3DDevice->'+method+'(','        const auto hresult =',
            '        if (ldb_host::drawsActive()) ldb_host::dispatch(ldb_host::BeforeDraw,pD3DDeviceHandle,pD3DDevice,currentUID);',
            '        if (ldb_host::drawsActive()) ldb_host::dispatch(ldb_host::AfterDraw,pD3DDeviceHandle,pD3DDevice,currentUID,hresult);',';')
    from hev2_route import route
    s=route(s)
    key='      // NV-DXVK start: Forced readback writes only an independent experiment section.'
    return swap(s,key,(HERE/'m129_dispatch.inc').read_text()+key)


def stage(root):
    # Only edit generated sources. Leave upstream fingerprints and the M100 wire intact.
    from hev2_schedule import patch_wait
    wait=root/'util'/'util_bridgecommand.cpp'
    outputs={wait:patch_wait(wait.read_text(encoding='utf8')).encode(),
             root/'util'/'hev2_schedule.h':(HERE/'hev2_schedule.h').read_bytes()}
    for name,fn in [('util/util_commands.h',commands),('client/d3d9_device.h',client_header),
                    ('client/d3d9_device.cpp',client),('server/main.cpp',host)]:
        path=root/name
        outputs[path]=fn(path.read_text(encoding='utf8')).encode()
    for name in ('host_extension_api.h','host_extension_client_api.h','hev2.h','hev2_latest.h','hev2_present.h'):
        outputs[root/'util'/name]=(SDK/name).read_bytes()
    outputs[root/'server'/'hev2_gpu.h']=(SDK.parent/'backend'/'hev2_gpu.h').read_bytes()
    outputs[root/'server'/'ldb_gpu.h']=(SDK.parent/'sdk'/'v2'/'ldb_gpu.h').read_bytes()
    outputs[root/'server'/'ldb_device.h']=(SDK.parent/'sdk'/'v2'/'ldb_device.h').read_bytes()
    for side,name in [('server','hev2_exit.h'),('client','m129_stream.h'),('server','m129_host.h'),('server','hev2_route.h'),('server','hev2_exchange.h')]:
        outputs[root/side/name]=(HERE/name).read_bytes()
    for path,data in outputs.items():path.write_bytes(data)
    print('M129 Host Extension V2 staged')


if __name__=='__main__':
    import sys
    stage(Path(sys.argv[1]))

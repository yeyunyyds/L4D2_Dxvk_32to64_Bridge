# SPDX-License-Identifier: MIT
"""Compose the M107 consumer into the pinned, already staged DXVK 2.6.1 device."""
import re
from pathlib import Path
from m105_stage_resource_capacity import swap


def code(name):
    return Path(__file__).with_name('m107_'+name+'.inc').read_text('utf8')


def dispatch(s):
    s=swap(s,'IDirect3DDevice9* device,Pinned& slot) {',
           'IDirect3DDevice9* device,Pinned& slot,const BlockHeader& receipt) {')
    # Cache identity only. A fresh strong provider reference is mandatory even on hits.
    anchor='  if(FAILED(slot.providerRef->QueryInterface(*id,'
    s=swap(s,anchor,"""  struct Identity109 {
    uint64_t session;
    uint32_t stream;
    ResourceToken token;
    uintptr_t device,object;
  };
  static thread_local Identity109 cache[1024]{};
  auto& entry=cache[token.slot%1024];
  const bool fast=(features109(receipt.reserved)&1u)!=0;
  if(fast && entry.session==receipt.sessionNonce && entry.stream==receipt.streamId &&
     entry.device==reinterpret_cast<uintptr_t>(device) &&
     entry.object==reinterpret_cast<uintptr_t>(slot.providerRef) &&
     std::memcmp(&entry.token,&token,sizeof(token))==0){
    // Only cache QI identities with zero interface adjustment. No typed ref to release.
    return true;
  }
"""+anchor)
    s=swap(s,'  if(owner)owner->Release();',"""  if(owner)owner->Release();
  if(valid && fast && slot.typed==slot.providerRef)
    entry={receipt.sessionNonce,receipt.streamId,token,reinterpret_cast<uintptr_t>(device),
           reinterpret_cast<uintptr_t>(slot.providerRef)};""")
    start=s.index('  // Unlike the original native v5 routine,')
    end=s.index('// S1 diagnostic v1',start)
    s=s[:start]+code('dispatch')+s[end:]
    s=swap(s,'#include "m103_dxvk_receiver.h"','#include "m103_dxvk_receiver.h"\n#include "d3d9_device.h"')
    if re.search(r'->(?:Set\w+|Draw\w+|Lock|Unlock)\(',s+code('device')):
        raise ValueError('M107 direct consumer contains public replay')
    return s


SHARED=['SetRenderTarget','SetDepthStencilSurface','SetViewport','SetClipPlane',
        'SetScissorRect','SetVertexDeclaration','SetFVF','SetStreamSourceFreq',
        'SetStateTransform','SetStateTextureStageState']


def device(root):
    header=root/'d3d9_device.h'
    source=root/'d3d9_device.cpp'
    h=header.read_text('utf8')
    s=source.read_text('utf8')
    h=swap(h,'#include "c45_bridge_receiver.h"','#include "c45_bridge_receiver.h"\n#include "m103_dxvk_receiver.h"')
    h=swap(h,'    // C50: internal Draw', '''    ldb_m100::Delivery M107Consume(const ldb_m100::Decoded*, IUnknown* const*,
      uint32_t, ldb_s1m103::RecordResult*, uint32_t*, bool);
    // C50: internal Draw''')
    declarations=[]
    for name in SHARED:
        # Share DXVK's exact body between its ordinary wrapper and direct consumer.
        pattern=r'  HRESULT (?:STDMETHODCALLTYPE )?D3D9DeviceEx::'+name+r'\(([^)]*)\) \{'
        match,=list(re.finditer(pattern,s))
        params=' '.join(match[1].split())
        args=', '.join(part.split()[-1] for part in params.split(','))
        end=s.index('\n  }',match.end())
        body=swap(s[match.end():end],'    D3D9DeviceLock lock = LockDevice();','')
        if name=='SetFVF':
            body=swap(body,'this->SetVertexDeclaration(decl)','M107SetVertexDeclaration(decl)')
        declarations.append('    HRESULT M107'+name+'('+params+');')
        s=s[:match.end()]+f'''
    D3D9DeviceLock lock = LockDevice();
    return M107{name}({args});
  }}

  HRESULT D3D9DeviceEx::M107{name}({params}) {{'''+body+s[end:]
    h=swap(h,'  private:', '  private:\n'+'\n'.join(declarations))
    assert s.rstrip().endswith('}')
    s=s[:s.rindex('}')]+code('device')+'\n}\n'
    return {header:h.encode(),source:s.encode()}

AUDIT = '''#pragma once
namespace ldb_m107 {
  inline thread_local unsigned depth=0;
  inline thread_local unsigned long long native=0, publicCalls=0;
  struct Scope {
    bool enabled;
    explicit Scope(bool on):enabled(on) { if(enabled)++depth; }
    ~Scope() { if(enabled)--depth; }
  };
  inline void publicEntry() { if(depth) ++publicCalls; }
}
'''

PUBLIC = ('SetRenderTarget SetDepthStencilSurface SetTransform SetViewport SetClipPlane '
          'SetRenderState SetTexture SetTextureStageState SetSamplerState SetScissorRect '
          'SetVertexDeclaration SetFVF SetVertexShader SetVertexShaderConstantF '
          'SetVertexShaderConstantI SetVertexShaderConstantB SetStreamSource '
          'SetStreamSourceFreq SetIndices SetPixelShader SetPixelShaderConstantF '
          'SetPixelShaderConstantI SetPixelShaderConstantB DrawIndexedPrimitive').split()


def stage(root, changes, test):
    updates=device(root)
    cpp=root/'d3d9_device.cpp'
    s=updates[cpp].decode()
    for name in PUBLIC:
        sig,=re.findall(r'HRESULT STDMETHODCALLTYPE D3D9DeviceEx::'+name+r'\([^)]*\) \{',s)
        s=swap(s,sig,sig+'\n    ldb_m107::publicEntry();')
    s=swap(s,'    *executed=i+1;\n  }\n  return Delivery::Accepted;',
           '    *executed=i+1;\n  }\n  if(ldb_m107::depth)ldb_m107::native+=count;\n  return Delivery::Accepted;')
    updates[cpp]=('#include "m107_audit.h"\n'+s).encode()
    updates[root/'m107_audit.h']=AUDIT.encode()
    buf=root/'d3d9_buffer.h'
    b=buf.read_text('utf8')
    for name in ('Lock','Unlock'):
        anchor='      return m_buffer.'+name+'('
        b=swap(b,anchor,'      ldb_m107::publicEntry();\n'+anchor)
    updates[buf]=('#include "m107_audit.h"\n'+b).encode()
    rx=root/'m103_dxvk_receiver.cpp'
    r=swap(changes[rx].decode(),'  if(executed)*executed=0;\n  if(!device',
           '  ldb_m107::Scope scope107(!trusted || (!ldb_m100::features109(trusted->reserved) && trusted->reserved!=ldb_m100::Lite108 && trusted->reserved!=ldb_m100::NoFnv108));\n  if(executed)*executed=0;\n  if(!device')
    r+='''
extern "C" __declspec(dllexport) void __cdecl LdbM107ReadThreadCounters(
    unsigned long long* native, unsigned long long* publicCalls) {
  if(native)*native=ldb_m107::native;
  if(publicCalls)*publicCalls=ldb_m107::publicCalls;
}
'''
    updates[rx]=('#include "m107_audit.h"\n'+r).encode()
    anchor='    require(direct==original,"M103 direct output vs ordinary full pixel mismatch");'
    updates[test]=swap(changes[test].decode(),anchor,anchor+'''
    using Read107=void(__cdecl*)(unsigned long long*,unsigned long long*);
    auto trace107=reinterpret_cast<Read107>(GetProcAddress(module,"LdbM107ReadThreadCounters"));
    require(trace107!=nullptr,"M107 missing native counters");
    unsigned long long native107=0,public107=0;
    trace107(&native107,&public107);
    require(native107>=11 && public107==0,"M107 public replay or missing native records");
    std::printf("M107_NATIVE_PIXEL_PASS records=%llu public_calls=%llu\\n",native107,public107);
''').encode()
    changes.update(updates)

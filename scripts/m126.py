# SPDX-License-Identifier: MIT
"""Specialize the Device vtable, never the FIFO or its UID allocator."""
from pathlib import Path
from m105_stage_resource_capacity import swap


def specialize(s):
    s=s[:s.index('  static bool mode122()')]+s[s.index('  template<class Emit>\n  static bool try120('):]
    s=s[:s.index('  static bool mode121()')]+s[s.index('  // Inside the M120 lease'):]
    a=s.index('  template<class Emit>\n  static bool try120(')
    b=s.index('    auto& stream=pending108().stream;',a)
    c=s.index('  static Result m105SubmitOriginalTyped(',b)
    end=s.index('\n#endif',c)
    submit=s[c:end].replace('          static const bool raw125=bridge_util::Config::getOption<bool>("client.m125Raw",false);\n','').replace('if(raw125 && healthy()', 'if(healthy()').replace('lease.arm(', 'lease.template grant<Raw>(')
    return s[:a]+'''  static bool raw126(){
    static const bool selected=bridge_util::Config::getOption<bool>("client.m125Raw",false);
    return selected;
  }
  template<bool Raw> struct Writer126 {
  using Result=::bridge_util::Result;
  static bool mode120(){return Bridge::mode120();}
  static bool healthy(){return Bridge::healthy();}
  static auto m109Features(){return Bridge::m109Features();}
  template<class Emit>
  static bool try120(const ldb_m101_callsite::TrustedIdentity& id,uint32_t& uid,Emit emit){
    if constexpr(Raw){
      auto* span=LdbLease120::span125;
      if(!span || s_commandOwned)return false;
      return append126(id,uid,emit);
    }else{
      if(s_commandOwned || !s_pWriterChannel)return false;
      auto& gate=s_pWriterChannel->m_mutex;
      std::lock_guard<std::mutex> lock(gate.appendMutex126());
      return gate.lease120.lockedReady && append126(id,uid,emit);
    }
  }
  template<class Emit>
  static bool append126(const ldb_m101_callsite::TrustedIdentity& id,uint32_t& uid,Emit& emit){
'''+s[b:c]+submit+'''
  };
'''+s[end:]


def device(s):
    s=s.replace('template<bool EnableSync>', 'template<bool EnableSync,bool RawWriter>')
    s=s.replace('Direct3DDevice9Ex_LSS<EnableSync>', 'Direct3DDevice9Ex_LSS<EnableSync,RawWriter>')
    s=swap(s,'bool ldbFrontConfigured122(){','bool ldbRaw126(){').replace('return DeviceBridge::mode122();','return DeviceBridge::raw126();')
    s=s.replace('DeviceBridge::try120(', 'DeviceBridge::Writer126<RawWriter>::try120(')
    for name in ('state','bind','constants','originalIndexedDraw','fixed106','indexed106<16,','indexed106<4,','registers106'):
        key=name+('' if name.endswith(',') else '<')+'DeviceBridge>'
        s=s.replace(key,key.replace('DeviceBridge','DeviceBridge::Writer126<RawWriter>'))
    for flag in ('true','false'):
        key='template class Direct3DDevice9Ex_LSS<'+flag+'>;'
        s=swap(s,key,'\n'.join(key.replace('>',','+raw+'>') for raw in ('true','false')))
    for kind in ('Vertex','Index'):
        base='Direct3D'+kind+'Buffer9_LSS'
        s=swap(s,'new '+base+'(this, desc)',
               'new std::conditional_t<RawWriter,'+base+'Raw126,'+base+'>(this, desc)')
    assert s.count('Writer126<RawWriter>::try120(')==10
    return s


def header(s):
    s=swap(s,'bool ldbFrontConfigured122();','bool ldbRaw126();\ntemplate<class T> inline T ldbDeviceLock126;')
    s=swap(s,'template<bool EnableSync>', 'template<bool EnableSync,bool RawWriter>')
    s=swap(s,'inline static LockType s_globalLock;', 'inline static LockType& s_globalLock=ldbDeviceLock126<LockType>;')
    return ''.join(l for l in s.splitlines(True) if 'if(ldbFrontConfigured122())' not in l)


def module(s):
    for flag in ('true','false'):
        a=s.index('    pNewDevice = new Direct3DDevice9Ex_LSS<'+flag+'>')
        b=s.index(';',a)+1
        stmt=s[a:b]
        s=s[:a]+'    if(ldbRaw126())\n  '+stmt.replace('>(', ',true>(')+'\n    else\n  '+stmt.replace('>(', ',false>(')+s[b:]
    return s


def buffers(root):
    # Reuse the existing COM Unlock slot. Only RAW buffers override it.
    path=root/'lockable_buffer.h'
    s=swap(path.read_text(encoding='utf8'),'  HRESULT unlock() {',
           '  template<bool RawWriter=false> HRESULT unlock() {')
    s=swap(s,'upload<DeviceBridge>(', 'upload<DeviceBridge::Writer126<RawWriter>>(')
    path.write_bytes(s.encode())
    for kind in ('Vertex','Index'):
        stem='d3d9_'+kind.lower()+'buffer'
        base='Direct3D'+kind+'Buffer9_LSS'
        raw=base+'Raw126'
        h=root/(stem+'.h')
        decl=f"""
class {raw} final : public {base} {{
public:
  using {base}::{base};
  STDMETHOD(Unlock)(THIS) override;
}};
"""
        h.write_bytes((h.read_text(encoding='utf8')+decl).encode())
        cpp=root/(stem+'.cpp')
        s=cpp.read_text(encoding='utf8')
        a=s.index('HRESULT '+base+'::Unlock()')
        b=s.index('\n}',a)+2
        impl=swap(s[a:b],'return unlock();','return unlock<true>();').replace(base+'::',raw+'::')
        cpp.write_bytes((s[:b]+'\n\n'+impl+s[b:]).encode())


if __name__=='__main__':
    import sys
    root=Path(sys.argv[1])/'client'
    buffers(root)
    for name,fn in [('d3d9_device.cpp',device),('d3d9_device.h',header),('d3d9_module.cpp',module)]:
        p=root/name
        p.write_bytes(fn(p.read_text(encoding='utf8')).encode())
    print('M126 device variants staged')
    # Both matching Client and Host builds use this final source stage.
    import m129_plugins
    m129_plugins.stage(root.parent)

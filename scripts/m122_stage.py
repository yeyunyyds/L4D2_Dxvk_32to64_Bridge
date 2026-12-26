# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap


def lease(s):
    s=swap(s,'#include <thread>','#include <thread>\n#include "m122_front.h"')
    s=swap(s,'    granted.store(false);','    granted.store(false);\n    LdbFront122::drain();')
    s=swap(s,'    LdbLease120& gate;', '    std::atomic<bool>& marker;')
    s=swap(s,'explicit Scope(LdbLease120& g) noexcept:gate(g){',
        'explicit Scope(LdbLease120& g,bool front=false) noexcept:marker(front?LdbFront122::active:g.active){')
    # The SC announcement and recheck cover both Writer revocation and device exclusion.
    s=swap(s,'''      g.active.store(true);
      held=g.granted.load();
      if(!held)g.active.store(false);''','''      if(front && (!LdbFront122::select(token()) || marker.load(std::memory_order_relaxed)))return;
      marker.store(true);
      held=g.granted.load() && (!front || !LdbFront122::blocked.load());
      if(!held)marker.store(false);''')
    return swap(s,'if(held)gate.active.store(false);','if(held)marker.store(false);')


def commands(s):
    s=swap(s,'  template<class Emit>\n  static bool try120(','''  static bool mode122(){
    static const bool enabled=bridge_util::Config::getOption<bool>("client.m122Front",false)
      && mode120() && !mode121();
    return enabled;
  }
  struct Counts122 { uint32_t states=0,vs=0,ps=0; };
  static Counts122& counts122(){static Counts122 c;return c;}
  template<bool Front=false,class Emit>
  static bool try120(''')
    s=swap(s,'LdbLease120::Scope scope(lease);','LdbLease120::Scope scope(lease,Front);')
    anchor='      lease.hits=lease.slow=lease.grants=0;'
    return swap(s,anchor,'''      if(mode122()){
        auto& c=counts122();
        if(lease.hits || lease.slow)try{
          Logger::info("M122_FRONT frames=120 states="+std::to_string(c.states)+
            " vs="+std::to_string(c.vs)+" ps="+std::to_string(c.ps));
        }catch(...){}
        c={};
      }
'''+anchor)


def header(s):
    s=swap(s,'#include "device_reset.h"','#include "device_reset.h"\n#include "m122_front.h"\nbool ldbFrontConfigured122();')
    s=swap(s,'    s_globalLock.lock();','''    s_globalLock.lock();
    if constexpr(EnableSync)if(ldbFrontConfigured122())LdbFront122::acquired();''')
    return swap(s,'    s_globalLock.unlock();','''    if constexpr(EnableSync)if(ldbFrontConfigured122())LdbFront122::leaving();
    s_globalLock.unlock();''')


GUARD='#if defined(WITH_MULTITHREADED_DEVICE) && defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK'
def entry(body):
    return GUARD+'''
  if constexpr(EnableSync){
    if(DeviceBridge::mode122() && !GlobalOptions::getSendAllServerResponses() &&
       !l4d2_data::enabled.load(std::memory_order_relaxed)){
      auto& ctx122=ldb_m105_client_lifecycle::runtime();
      uint32_t uid122=0;
      if(DeviceBridge::try120<true>(ctx122.identity,uid122,[&](ldb_m108::Stream& stream){
        if(m_stateRecording || !m_resetState.ready() || !ctx122.enabled || ctx122.faulted ||
           ctx122.identity.sourceDeviceIdentity!=uint64_t(getId()) ||
           ctx122.drawMode.load(std::memory_order_acquire)!=2)return false;
'''+body+'''
        return true;
      }))return D3D_OK;
    }
  }
#endif
'''


def device(s):
    anchor='extern NamedSemaphore* gpPresent;'
    s=swap(s,anchor,anchor+'''
bool ldbFrontConfigured122(){
'''+GUARD+'''
  return DeviceBridge::mode122();
#else
  return false;
#endif
}''')
    for name,op,args,dst in [
        ('RenderState','Render106','uint32_t(State),Value,0','renderStates[State]'),
        ('SamplerState','Sampler106','Sampler,uint32_t(Type),Value','samplerStates[samplerIdx][typeIdx]'),
        ('TextureStageState','Stage106','Stage,uint32_t(Type),Value','textureStageStates[stageIdx][typeIdx]')]:
        a=s.index('>::Set'+name+'(')
        b=s.index('  UID currentUID = 0;',a)
        assert b-a<1600
        s=s[:b]+entry('''        constexpr auto op=ldb_m100::Opcode::'''+op+''';
        const ldb_m100::State106 data{'''+args+'''};
        if(!ldb_m100::valid106(op,&data,sizeof(data),ctx122.identity.deviceEpoch) ||
           !stream.append(op,&data,sizeof(data)))return false;
        m_state.'''+dst+'''=Value;
        ++DeviceBridge::delta116().totals.setters;
        ++DeviceBridge::counts122().states;''')+s[b:]
    for shader,op,field in [('Vertex','SetVSFloat','vs'),('Pixel','SetPSFloat','ps')]:
        a=s.index('>::Set'+shader+'ShaderConstantF(')
        b=s.index('  HRESULT hresult = D3DERR_INVALIDCALL;',a)
        assert b-a<1000 and 'pConstantData == nullptr' in s[a:b]
        mark='' if field=='ps' else '''
        if(m_stateDedup.constantsEnabled)
          m_stateDedup.markConstants(StartRegister,Vector4fCount,true);'''
        s=s[:b]+entry('''        const auto limit=BaseDirect3DDevice9Ex_LSS::ShaderConstants::getHardwareRegCount<ShaderType::'''+shader+''',ConstantType::Float>();
        if(!Vector4fCount || StartRegister>=limit || Vector4fCount>limit-StartRegister ||
           StartRegister>=256 || Vector4fCount>256-StartRegister)return false;
        const ldb_m100::FloatRange range{uint16_t(StartRegister),uint16_t(Vector4fCount)};
        if(!stream.append(ldb_m100::Opcode::'''+op+''',&range,4+16*Vector4fCount,nullptr,pConstantData))return false;
        auto* dest=m_state.'''+shader.lower()+'''Constants.fConsts[StartRegister].data;
        if(Vector4fCount==1)std::memcpy(dest,pConstantData,16);
        else std::memcpy(dest,pConstantData,16*Vector4fCount);'''+mark+'''
        ++DeviceBridge::counts122().'''+field+''';''')+s[b:]
    return s


def install(util,changes,patch):
    changes[util/'m122_front.h']=Path(__file__).with_name('m122_front.h').read_bytes()
    patch(util/'m120_lease.h',lease)
    patch(util/'util_bridgecommand.h',commands)
    patch(util.parent/'client/d3d9_device.h',header)
    patch(util.parent/'client/d3d9_device.cpp',device)

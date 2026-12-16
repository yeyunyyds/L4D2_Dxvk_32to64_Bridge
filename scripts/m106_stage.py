# SPDX-License-Identifier: MIT
"""Matched research build. Keep the imported M100 sources immutable."""
from pathlib import Path
from m105_stage_resource_capacity import swap


def inc(name):
    return Path(__file__).with_name('m106_'+name+'.inc').read_text('utf8')


def wire(s):
    s=swap(s,'DrawIndexed=6 };','''DrawIndexed=6,
      Render106=0x1060,Sampler106,Stage106,Freq106,
      NullTex106,NullVB106,NullIB106,Update106 };''')
    s=swap(s,'inline Delivery decodeOnce(',inc('wire')+'inline Delivery decodeOnce(')
    return swap(s,'      default:return Delivery::PreflightRejectedNoEffects;', '''      default:
        ok=header.recordCount==1 && valid106(Opcode(rec.opcode),body,rec.payloadBytes,header.deviceEpoch);
        break;''')


def writer(s):
    s=swap(s,'if(!valid(op,data,size))','if(!valid(op,data,size,grant_.deviceEpoch))')
    s=swap(s,'static bool valid(Opcode op,const void* data,uint32_t bytes)',
           'static bool valid(Opcode op,const void* data,uint32_t bytes,uint32_t epoch)')
    return swap(s,'      default:return false;', '      default:return valid106(op,data,bytes,epoch);')


def mapper(s):
    s=swap(s,'DrawIndexed, UnsupportedSyncOrState','DrawIndexed, Extended106, UnsupportedSyncOrState')
    s=swap(s,'struct Call {','''struct Call {
  Opcode op106{};
  Kind kind106{};
  uint8_t* payload106=nullptr;
  uint32_t bytes106=0;''')
    s=swap(s,'  switch(call.kind){','''  switch(call.kind){
    case CallKind::Extended106:{
      if(!call.payload106)return Result::LegacyBeforePublish;
      if(call.op106==Opcode::Update106){
        if(call.bytes106<=sizeof(ldb_m100::Update106) ||
           !resolveToken(auth,id,call.originalResourceId,call.kind106,token))
          return Result::LegacyBeforePublish;
        // Caller owns a private chunk, never the application's buffer.
        std::memcpy(call.payload106,&token,sizeof(token));
      }
      if(!ldb_m100::valid106(call.op106,call.payload106,call.bytes106,id.deviceEpoch))
        return Result::LegacyBeforePublish;
      out.opcode=call.op106;out.bytes=call.bytes106;
      return Result::FastEligible;
    }''')
    s=swap(s,'  Prepared one{};\n  for(uint32_t i=0;i<count;++i) {',
           '''  Prepared one{};
  for(uint32_t i=0;i<count;++i) {
    if(count!=1 && calls[i].kind==CallKind::Extended106)return '''+'false;',2)
    s=s.replace('if(count!=1 && calls[i].kind==CallKind::Extended106)return false;',
                'if(count!=1 && calls[i].kind==CallKind::Extended106)return Result::LegacyBeforePublish;',1)
    return swap(s,'!appendOriginalUid(writer,originalUids[i],one)',
                '''!(calls[i].kind==CallKind::Extended106?
           writer.append(one.opcode,originalUids[i],calls[i].payload106,one.bytes):
           appendOriginalUid(writer,originalUids[i],one))''')


def receiver(s):
    s=swap(s,'  if(requireOriginalUid) {','''  for(uint32_t i=0;i<decoded.count;++i)
    if(!requireOriginalUid && uint16_t(decoded.records[i].opcode)>=0x1060)
      return Delivery::PreflightRejectedNoEffects;
  if(requireOriginalUid) {''')
    s=swap(s,'||op==Opcode::BindTexture)', '||op==Opcode::BindTexture||op==Opcode::Update106)')
    return swap(s,'      case Opcode::BindVB: {',inc('receiver')+'      case Opcode::BindVB: {')


def fingerprint(s):
    return swap(s,'0x3530314du','0x3630314du')

HOOK='#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK\n'


def client(s):
    anchor='} // namespace ldb_m105_client_lifecycle'
    return swap(s,anchor,inc('client')+anchor)


def device(s):
    s=swap(s,'  IDirect3DBaseTexture9* pD3DObject = nullptr;',
           '  uint32_t tex106=0;\n  IDirect3DBaseTexture9* pD3DObject = nullptr;')
    anchor='        pD3DObject = (pLssTexture->D3D<IDirect3DBaseTexture9>());'
    s=swap(s,anchor,anchor+'\n        tex106=uint32_t(pLssTexture->getId());')
    routes={
      'RenderState':'state<DeviceBridge>(Op::Render106,uint32_t(State),Value)',
      'SamplerState':'state<DeviceBridge>(Op::Sampler106,Sampler,uint32_t(Type),Value)',
      'TextureStageState':'state<DeviceBridge>(Op::Stage106,Stage,uint32_t(Type),Value)',
      'StreamSourceFreq':'state<DeviceBridge>(Op::Freq106,StreamNumber,Divider)',
      'StreamSource':'id?bind<DeviceBridge>(CallKind::SetStreamSource,uint32_t(id),StreamNumber,OffsetInBytes,Stride):state<DeviceBridge>(Op::NullVB106,StreamNumber,OffsetInBytes,Stride)',
      'Indices':'id?bind<DeviceBridge>(CallKind::SetIndices,uint32_t(id)):state<DeviceBridge>(Op::NullIB106)',
      'Texture':'pTexture?bind<DeviceBridge>(CallKind::SetTexture,tex106,Stage):state<DeviceBridge>(Op::NullTex106,Stage)',
      'VertexShaderConstantF':'constants<DeviceBridge>(CallKind::SetVSFloat,StartRegister,pConstantData,Vector4fCount)',
      'PixelShaderConstantF':'constants<DeviceBridge>(CallKind::SetPSFloat,StartRegister,pConstantData,Vector4fCount)'}
    for name,expr in routes.items():
        start=s.index('>::Set'+name+'(')
        end=s.index('WAIT_FOR_OPTIONAL_SERVER_RESPONSE("Set'+name+'()',start)
        part=s[start:end]
        markers=['ClientMessage c(Commands::IDirect3DDevice9Ex_Set'+name+',',
                 'if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_Set'+name+',',
                 'SetShaderConst(Set'+name+',']
        marker,=[a for a in markers if a in part]
        extra={'StreamSource':'m_stateDedup.streams[StreamNumber] = true;',
               'Indices':'m_stateDedup.indices = true;',
               'VertexShaderConstantF':'m_stateDedup.markConstants(StartRegister, Vector4fCount, true);'}
        mark='    if(dedup) '+extra[name]+'\n' if name in extra else ''
        condition=' && (!pTexture || type==D3DRTYPE_TEXTURE)' if name=='Texture' else ''
        body=HOOK+'''  if(ldb_m105_client_lifecycle::hot106::active(uint64_t(getId())) &&
     !GlobalOptions::getSendAllServerResponses()'''+condition+''') {
    using namespace ldb_m105_client_lifecycle::hot106;
    if(!('''+expr+''')) {
      ldb_m105_client_lifecycle::poison();
      return D3DERR_DEVICELOST;
    }
'''+mark+'''    return D3D_OK;
  }
#endif
    '''
        s=s[:start]+swap(part,marker,body+marker)+s[end:]
    return s


def buffer(s):
    # The typed route needs a local source, never a reference into the old FIFO.
    anchor='  LockableBuffer(T* const pD3dBuf'
    s=swap(s,anchor,'''  static bool typed106(BaseDirect3DDevice9Ex_LSS* device) {
'''+HOOK+'''    return ldb_m105_client_lifecycle::hot106::active(uint64_t(device->getId()));
#else
    return false;
#endif
  }
'''+anchor)
    s=swap(s,'#include "util_bridgecommand.h"','#include "util_bridgecommand.h"\n'+HOOK+'#include "ipc_full/m105_original_client_resource_callsites.h"\n#endif')
    s=swap(s,'m_bUseSharedHeap(getSharedHeapPolicy(desc))','m_bUseSharedHeap(!typed106(pDevice) && getSharedHeapPolicy(desc))')
    s=swap(s,'m_optimizedLock((desc.Usage','m_optimizedLock(!typed106(pDevice) && (desc.Usage')
    anchor='        if (m_bUseSharedHeap || m_optimizedLock) {'
    return swap(s,anchor,HOOK+'''        if(typed106(this->m_pDevice)) {
          if(m_optimizedLock || m_bUseSharedHeap ||
             !ldb_m105_client_lifecycle::hot106::upload<DeviceBridge>(
               bIsVertexBuffer,uint32_t(getId()),offset,ptr,uint32_t(size),lockInfo.flags)) {
            ldb_m105_client_lifecycle::poison();
            return D3DERR_DEVICELOST;
          }
        } else
#endif
'''+anchor)


def stage(root):
    prefix='util/ipc_full/'
    patches={prefix+'m100_contract.h':wire,prefix+'m101_direct_writer.h':writer,
             prefix+'m101_d3d9_typed_mapper.h':mapper,prefix+'m105_dxvk_uid_v2.h':fingerprint,
             prefix+'m105_original_client_resource_callsites.h':client,
             'client/d3d9_device.cpp':device,'client/lockable_buffer.h':buffer}
    return {root/name:patch((root/name).read_text('utf8')).encode() for name,patch in patches.items()}


if __name__=='__main__':
    import sys
    from hashlib import sha256
    if sys.argv[1:]==['bridge']:
        changes=stage(Path('.deps/dxvk-remix/bridge/src'))
    elif sys.argv[1:]==['receiver']:
        root=Path('dxvk-s1/src/d3d9')
        changes={root/name:patch((root/name).read_text('utf8')).encode()
                 for name,patch in [('m100_contract.h',wire),('m105_dxvk_uid_v2.h',fingerprint),
                                    ('m103_dxvk_receiver.cpp',receiver)]}
        # Test binaries must query the same private receiver fingerprint.
        probe=Path('ldb/experiments/ipc-3.0/direct-span/m105_dxvk_uid_v2.h')
        changes[probe]=fingerprint(probe.read_text('utf8')).encode()
    else:
        raise SystemExit('expected bridge or receiver')
    for path,data in changes.items():
        path.write_bytes(data)
        print('M106',path,sha256(data).hexdigest())

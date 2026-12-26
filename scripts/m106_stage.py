# SPDX-License-Identifier: MIT
"""Matched research build. Keep the imported M100 sources immutable."""
from pathlib import Path
from m105_stage_resource_capacity import swap


def inc(name):
    return Path(__file__).with_name('m106_'+name+'.inc').read_text('utf8')


import m108_stage

def wire(s):
    return m108_stage.wire(wire106(s))

def wire106(s):
    s=swap(s,'DrawIndexed=6 };','''DrawIndexed=6,
      Render106=0x1060,Sampler106,Stage106,Freq106,
      NullTex106,NullVB106,NullIB106,Update106,VS106,PS106,Decl106,Fvf106,
      Viewport106,Scissor106,VSI106,PSI106,VSB106,PSB106,RT106,Depth106,OtherTex106,Transform106,Clip106,Packet110=0x1100 };''')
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
    if(count!=1 && calls[i].kind==CallKind::Extended106)return false;''',2)
    s=s.replace('if(count!=1 && calls[i].kind==CallKind::Extended106)return false;',
                'if(count!=1 && calls[i].kind==CallKind::Extended106)return Result::LegacyBeforePublish;',1)
    return swap(s,'!appendOriginalUid(writer,originalUids[i],one)',
                '''!(calls[i].kind==CallKind::Extended106?
           writer.append(one.opcode,originalUids[i],calls[i].payload106,one.bytes):
           appendOriginalUid(writer,originalUids[i],one))''')


def receiver(s):
    s=swap(s,'VerifyOriginalUid uidAuthority) {',
           'VerifyOriginalUid uidAuthority,ldb_m105uid::Lookup106 lookup106=nullptr,int64_t* times111=nullptr) {')
    s=swap(s,'provider->verifyOriginalUid);','provider->verifyOriginalUid,provider->lookup106,provider->times111);')
    s=swap(s,'  if(requireOriginalUid) {','''  for(uint32_t i=0;i<decoded.count;++i)
    if(!requireOriginalUid && uint16_t(decoded.records[i].opcode)>=0x1060)
      return Delivery::PreflightRejectedNoEffects;
  if(requireOriginalUid) {''')
    s=swap(s,'  DecodedBatch decoded{};',"""  auto mark111=[&](unsigned i){
    LARGE_INTEGER t{};QueryPerformanceCounter(&t);times111[i]=t.QuadPart;
  };
  if(times111)mark111(1);
  DecodedBatch decoded{};""")
    from m107_native import dispatch
    s=swap(s,'  if(requireOriginalUid) {',"""  if(times111){
    mark111(6);
    times111[7]=trusted->payloadBytes;
    times111[8]=decoded.count;
    times111[9]=0;
  }
  const bool range112=is112(trusted->reserved);
  if(range112 && !requireOriginalUid)return Delivery::PreflightRejectedNoEffects;
  if(requireOriginalUid) {""")
    s=swap(s,"""    for(uint32_t i=0;i<decoded.count;++i)
      if(!uidAuthority""","""    // Both compact decoder and M108 proof derive every UID as base + i.
    const auto stride112=range112 && decoded.count>1?decoded.count-1:1u;
    for(uint32_t i=0;i<decoded.count;i+=stride112)
      if(!uidAuthority""")
    return dispatch(s)


def fingerprint(s):
    s=swap(s,'0x3530314du','0x3431314du')
    s=swap(s,'struct RegistryV2 {','''using Lookup106=IUnknown* (__cdecl *)(IDirect3DDevice9*,uint16_t,uint32_t);
inline thread_local Lookup106 localObjects106=nullptr;
inline thread_local int64_t* localTimes111=nullptr;
struct RegistryV2 {''')
    s=swap(s,'  VerifyOriginalUid verifyOriginalUid=nullptr;',
           '  VerifyOriginalUid verifyOriginalUid=nullptr;\n  Lookup106 lookup106=nullptr;\n  int64_t* times111=nullptr;')
    return swap(s,'sizeof(RegistryV2)==64','sizeof(RegistryV2)==80')


def host(s):
    s=swap(s,"    scope.actualDevice=host->actualDevice;", """    scope.actualDevice=host->actualDevice;
    struct Guard113 {
      bool prior=ldb_m100::direct113;
      int64_t* probe=ldb_m100::probe113;
      ~Guard113(){ldb_m100::direct113=prior;ldb_m100::probe113=probe;}
    } guard113;
    ldb_m100::direct113=trusted.reserved==ldb_m100::Direct113;
    ldb_m100::probe113=ldb_m105uid::localTimes111;""")
    anchor='    registry.verifyOriginalUid=&Scope::uid;'
    # S3 already pins the object until releasePin on the synchronous callback.
    s=swap(s,'bool invalidRelease=false;', 'bool invalidRelease=false,borrowed112=false;')
    s=swap(s,'obj->AddRef();entry.exposed=obj;', 'if(!s->borrowed112){obj->AddRef();}entry.exposed=obj;')
    s=swap(s,'          obj->Release();','          if(!s->borrowed112)obj->Release();')
    s=swap(s,'if(e.exposed)e.exposed->Release();','if(!borrowed112 && e.exposed)e.exposed->Release();')
    s=swap(s,anchor,'    scope.borrowed112=trusted.reserved==ldb_m100::Fast112 || trusted.reserved==ldb_m100::Lite112 || trusted.reserved==ldb_m100::Direct113;\n'+anchor)
    return swap(s,anchor,anchor+'\n    registry.lookup106=ldb_m105uid::localObjects106;\n    registry.times111=ldb_m105uid::localTimes111;')


def server(s):
    anchor='    if(DeviceBridge::m105OriginalHeadReady()) {'
    s=swap(s,anchor,anchor+'\n'+inc('objects')+Path(__file__).with_name('m111_host.inc').read_text())
    marker='      // This fires once on the first truly accepted original game M100'
    return swap(s,marker,Path(__file__).with_name('m111_finish.inc').read_text()+marker)

HOOK='#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK\n'


def client(s):
    anchor='} // namespace ldb_m105_client_lifecycle'
    return swap(s,anchor,inc('client')+anchor)


def device(s):
    s=swap(s,'  IDirect3DBaseTexture9* pD3DObject = nullptr;',
           '  uint32_t tex106=0;\n  IDirect3DBaseTexture9* pD3DObject = nullptr;')
    anchor='        pD3DObject = (pLssTexture->D3D<IDirect3DBaseTexture9>());'
    s=swap(s,anchor,anchor+'\n        tex106=uint32_t(pLssTexture->getId());')
    for var in ['pLssCubeTexture','pLssVolumeTexture']:
        anchor=f'        pD3DObject = ({var}->D3D<IDirect3DBaseTexture9>());'
        s=swap(s,anchor,anchor+f'\n        tex106=uint32_t({var}->getId());')
    routes={
      'RenderTarget':'state<DeviceBridge>(Op::RT106,uint32_t(id),RenderTargetIndex)',
      'DepthStencilSurface':'state<DeviceBridge>(Op::Depth106,uint32_t(id))',
      'Transform':'indexed106<16,DeviceBridge>(Op::Transform106,uint32_t(State),pMatrix)',
      'ClipPlane':'indexed106<4,DeviceBridge>(Op::Clip106,Index,pPlane)',
      'FVF':'state<DeviceBridge>(Op::Fvf106,FVF)',
      'Viewport':'fixed106<DeviceBridge>(Op::Viewport106,pViewport)',
      'ScissorRect':'fixed106<DeviceBridge>(Op::Scissor106,pRect)',
      'VertexShaderConstantI':'registers106<DeviceBridge>(Op::VSI106,StartRegister,pConstantData,Vector4iCount)',
      'PixelShaderConstantI':'registers106<DeviceBridge>(Op::PSI106,StartRegister,pConstantData,Vector4iCount)',
      'VertexShaderConstantB':'registers106<DeviceBridge>(Op::VSB106,StartRegister,pConstantData,BoolCount)',
      'PixelShaderConstantB':'registers106<DeviceBridge>(Op::PSB106,StartRegister,pConstantData,BoolCount)',
      'VertexShader':'state<DeviceBridge>(Op::VS106,uint32_t(id))',
      'PixelShader':'state<DeviceBridge>(Op::PS106,uint32_t(id))',
      'VertexDeclaration':'state<DeviceBridge>(Op::Decl106,uint32_t(id))',
      'RenderState':'state<DeviceBridge>(Op::Render106,uint32_t(State),Value)',
      'SamplerState':'state<DeviceBridge>(Op::Sampler106,Sampler,uint32_t(Type),Value)',
      'TextureStageState':'state<DeviceBridge>(Op::Stage106,Stage,uint32_t(Type),Value)',
      'StreamSourceFreq':'state<DeviceBridge>(Op::Freq106,StreamNumber,Divider)',
      'StreamSource':'id?bind<DeviceBridge>(CallKind::SetStreamSource,uint32_t(id),StreamNumber,OffsetInBytes,Stride):state<DeviceBridge>(Op::NullVB106,StreamNumber,OffsetInBytes,Stride)',
      'Indices':'id?bind<DeviceBridge>(CallKind::SetIndices,uint32_t(id)):state<DeviceBridge>(Op::NullIB106)',
      'Texture':'!pTexture?state<DeviceBridge>(Op::NullTex106,Stage):(type!=D3DRTYPE_TEXTURE || Stage>=16)?state<DeviceBridge>(Op::OtherTex106,tex106,Stage,uint32_t(type)):bind<DeviceBridge>(CallKind::SetTexture,tex106,Stage)',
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
        body=HOOK+'''  if(ldb_m105_client_lifecycle::hot106::active(uint64_t(getId())) &&
     !GlobalOptions::getSendAllServerResponses()) {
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
    anchor='  const bool m_sendWhole = false;'
    s=swap(s,anchor,HOOK+'  DeviceBridge::Loan110 m_loan110{};\n#endif\n'+anchor)
    anchor='    m_dataTrace.destroyLocked(m_lockInfos.size());'
    s=swap(s,anchor,HOOK+'    DeviceBridge::abandon110(m_loan110);\n#endif\n'+anchor)
    anchor='      // NV-DXVK start: Roll back the mapping pin if lock metadata allocation fails.'
    s=swap(s,anchor,HOOK+"""      if(m_lockInfos.empty() && !m_sendWhole && !m_mappedShadow && !m_optimizedLock &&
         (m_desc.Usage&D3DUSAGE_DYNAMIC) && (m_desc.Usage&D3DUSAGE_WRITEONLY) &&
         m_desc.Pool==D3DPOOL_DEFAULT && !(flags&D3DLOCK_READONLY) &&
         ((flags&0x3000u)==0x1000u || (flags&0x3000u)==0x2000u) &&
         ((size>=4096 && !(offset%16)) || (size && size<4096 && DeviceBridge::mode111()==2)) && size<=m_desc.Size-offset && typed106(this->m_pDevice)){
        const auto& id=ldb_m105_client_lifecycle::runtime().identity;
        if(auto* dest=DeviceBridge::direct110(m_loan110,size,id.sessionNonce,id.deviceEpoch))
          *ppbData=dest;
      }
#endif
"""+anchor)
    anchor='        if (m_bUseSharedHeap || m_optimizedLock) {'

    return swap(s,anchor,HOOK+'''        if(typed106(this->m_pDevice)) {
          if(m_optimizedLock || m_bUseSharedHeap ||
             !ldb_m105_client_lifecycle::hot106::upload<DeviceBridge>(
               bIsVertexBuffer,uint32_t(getId()),offset,ptr,uint32_t(size),lockInfo.flags,
               m_loan110.span.active?&m_loan110:nullptr)) {
            ldb_m105_client_lifecycle::poison();
            return D3DERR_DEVICELOST;
          }
        } else
#endif
'''+anchor)


def reserve(s):
    abort='      reportFault("command-aborted", static_cast<uint32_t>(m_command), m_handle);'
    s=swap(s,abort,"""#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
      if(m_locked && s_pWriterChannel && s_pWriterChannel->commands)try {
        Logger::err("M106_COMMAND_ABORT command="+std::to_string(uint32_t(m_command))+
          " handle="+std::to_string(m_handle)+" original_uid="+std::to_string(s_cmdUID)+
          " healthy="+std::to_string(uint32_t(healthy()))+
          " writer_ok="+std::to_string(uint32_t(s_pWriterChannel->commands->healthy()))+
          " open_blob="+std::to_string(uint32_t(s_pWriterChannel->commands->blobOpen())));
      } catch (...) {}
#endif
"""+abort)
    anchor="      s_cmdCounter+=count;\n    } catch (...) {\n      if(span.active) {"
    begin=s.index("  static Result m105SubmitOriginalTyped(")
    end=s.index("    firstUidOut=first;",begin)
    s=s[:begin]+swap(s[begin:end],anchor,anchor.replace("    } catch",inc("stats")+"    } catch"))+s[end:]
    return swap(s,'      const uint32_t blockCapacity=singleIndexed?indexedBytes:ldb_m100::MaxBlockBytes;', '''      uint32_t blockCapacity=singleIndexed?indexedBytes:ldb_m100::MaxBlockBytes;
      if(count==1 && !singleIndexed) {
        // Largest base type is 16 float4s plus a four-byte range.
        const uint32_t payload=calls[0].kind==ldb_m101_callsite::CallKind::Extended106?
          calls[0].bytes106:ldb_m101_callsite::MaxFloatPayload;
        blockCapacity=uint32_t(sizeof(ldb_m100::BlockHeader)+sizeof(ldb_m100::RecordHeader))+payload;
      }''')


def queue(s):
    s=swap(s,'#include "m105_pscs_original_uid_receipt.h"',
           '#include "m105_pscs_original_uid_receipt.h"\n#include "log/log.h"')
    anchor='    const uint32_t committed=prefix+declared.blockBytes;'
    s=swap(s,anchor,anchor+'''
    if(committed%4) {
      bridge_util::Logger::err("M106_UNALIGNED_PUBLISH bytes="+std::to_string(committed));
      return false;
    }''')
    anchor='      return m_header;\n    } catch (...) {\n      fault();'
    return swap(s,anchor,'''      return m_header;
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
    } catch (const std::exception& ex) {
      try {
        bridge_util::Logger::err(std::string("M106_QUEUE_READ_FAILURE reason=")+ex.what()+
          " sequence="+std::to_string(m_sequence)+" bytes="+std::to_string(m_readBytes)+
          " opcode="+std::to_string(uint16_t(m_header.command)));
      } catch (...) {}
      fault();
      result=bridge_util::Result::Failure;
      return {};
#endif
    } catch (...) {
      fault();''')


def stage(root):
    import m113_stage, m114_stage
    prefix='util/ipc_full/'
    patches={prefix+'m102_registry.cpp':m113_stage.registry,
             prefix+'m102_m105_verified_adapter.h':m114_stage.binding,
             prefix+'message_queue.h':queue,'util/util_bridgecommand.h':reserve,'server/main.cpp':server,prefix+'m105_host_dxvk_v2_adapter.h':lambda s:m114_stage.host(host(s)),
             prefix+'m100_contract.h':wire,prefix+'m101_direct_writer.h':writer,
             prefix+'m101_d3d9_typed_mapper.h':mapper,prefix+'m105_dxvk_uid_v2.h':fingerprint,
             prefix+'m105_original_client_resource_callsites.h':client,
             'client/d3d9_device.cpp':device,'client/lockable_buffer.h':buffer}
    changes={root/name:patch((root/name).read_text('utf8')).encode() for name,patch in patches.items()}
    return m108_stage.bridge(root,changes)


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
        changes[probe.parent/'m100_contract.h']=changes[root/'m100_contract.h']
        writer_path=probe.parent/'m101_direct_writer.h'
        changes[writer_path]=writer(writer_path.read_text('utf8')).encode()
        test=Path('ldb/tests/ipc-3.0/direct-span/m105_m102_m103_real_dxvk.cpp')
        source=swap(test.read_text('utf8'),'#include "m105_dxvk_uid_v2.h"',
                    '#include "m105_dxvk_uid_v2.h"\n#include "m101_direct_writer.h"')
        anchor='    require(colored>500,"M103 baseline no real textured triangle");'
        changes[test]=swap(source,anchor,anchor+'\n'+inc('pixel')).encode()
        import m107_native
        m107_native.stage(root,changes,test)
    else:
        raise SystemExit('expected bridge or receiver')
    for path,data in changes.items():
        path.write_bytes(data)
        print('M106',path,sha256(data).hexdigest())

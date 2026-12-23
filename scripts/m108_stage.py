# SPDX-License-Identifier: MIT
from pathlib import Path
from m105_stage_resource_capacity import swap

def source(name):
    return Path(__file__).with_name('m108_'+name).read_text('utf8')


def wire(s):
    s=swap(s,'constexpr uint32_t MaxRecords=', 'constexpr uint32_t Compact108=0x3830314du, Lite108=0x4c383031u, NoFnv108=0x4e383031u;\nconstexpr uint32_t MaxRecords=')
    s=swap(s,'constexpr uint32_t MaxRecords=', """constexpr uint32_t Tag109=0x4d313930u;
constexpr uint32_t Tag111=0x4d313131u;
constexpr uint32_t Range112=0x4d313201u, Fast112=Range112+1, Lite112=Range112+2, Direct113=Range112+3, BatchTag114=Range112+4;
inline thread_local bool direct113=false;
inline thread_local int64_t* probe113=nullptr;
constexpr bool is112(uint32_t tag){return tag>=Range112 && tag<=BatchTag114;}
constexpr uint32_t Tag110=0x4d313100u;
constexpr uint32_t features109(uint32_t tag){
  return (tag==Tag111 || is112(tag))?71u:tag==(Tag110|63u)?63u:tag==(Tag110|15u)?15u:tag==(Tag110|31u)?31u:(tag&~7u)==Tag109?(tag&7u):0u;
}
constexpr uint32_t MaxRecords=""")
    s=swap(s,'inline Delivery decodeOnce(',Path(__file__).with_name('m110_wire.inc').read_text()+'inline Delivery decodeOnce(')
    s=swap(s,'      case Opcode::DrawIndexed: {',"""      case Opcode::Packet110:
        ok=(features109(header.reserved)&8u) && valid110(body,rec.payloadBytes,payload);
        break;
      case Opcode::DrawIndexed: {""")
    s=swap(s,'f.registerCount<=16','f.registerCount<=((features109(header.reserved)&2u)?256u:16u)')
    s=swap(s,'h.reserved!=0||','(h.reserved!=0 && h.reserved!=Compact108 && h.reserved!=Lite108 && h.reserved!=NoFnv108 && !features109(h.reserved)) || h.reserved!=expected.reserved||')
    s=swap(s,'h.payloadBytes< h.recordCount*sizeof(RecordHeader)',
           'h.payloadBytes<h.recordCount*(h.reserved?4:sizeof(RecordHeader))')
    s=swap(s,'header.reserved!=0 ||','(header.reserved!=0 && header.reserved!=Compact108 && header.reserved!=Lite108 && header.reserved!=NoFnv108 && !features109(header.reserved)) || header.reserved!=trusted.reserved ||')
    s=swap(s,'for(size_t j=pos;j<end;++j)','if(checkHash)for(size_t j=pos;j<end;++j)')
    s=swap(s,'hash!=header.fnv1aPayload','(checkHash?hash!=header.fnv1aPayload:header.fnv1aPayload!=0)')
    a=s.index('  for(uint32_t i=0;i<header.recordCount;++i){')
    b=s.index('    bool ok=false;',a)
    s=s[:a]+source('decode.inc')+s[b:]
    s=swap(s,'ok=header.recordCount==1 && valid106(Opcode(rec.opcode),body,rec.payloadBytes,header.deviceEpoch);','''if(render){
          uint16_t state;std::memcpy(&state,payload+pos+2,2);ok=state && state<=209;
        }else ok=(header.recordCount==1 || (compact && (Opcode(rec.opcode)!=Opcode::Update106 || (features109(header.reserved)&4u)))) &&
          valid106(Opcode(rec.opcode),body,rec.payloadBytes,header.deviceEpoch);''')
    s=swap(s,'const size_t end=pos+sizeof(rec)+rec.payloadBytes;', 'const size_t end=pos+head+rec.payloadBytes;')
    return swap(s,'rec.uid,body,rec.payloadBytes};','rec.uid,render?payload+pos:body,render?8u:rec.payloadBytes};')


def proof(s):
    # Private matched Client/Host only. Legacy diagnostic fixtures retain their
    # sparse UID lists. A new version prevents old readers interpreting ranges.
    s=swap(s,'Version=1;', 'Version=108;')
    s=swap(s,'sizeof(Envelope)+4u*n','sizeof(Envelope)+4u')
    s=swap(s,'inline bool writePrefix(', 'inline bool writeRange108(')
    s=swap(s,'const Envelope& e,const uint32_t* originalUids)', 'const Envelope& e,uint32_t first)')
    s=swap(s,'!originalUids || capacity<pre','capacity<pre')
    a=s.index('  for(uint32_t i=0;i<e.uidCount;++i)')
    b=s.index('// x64 Host',a)
    s=s[:a]+'''  std::memcpy(finalSpan+sizeof(e),&first,4);
  return true;
}
inline bool writePrefix(uint8_t* dest,uint32_t capacity,const Envelope& e,const uint32_t* ids){
  if(!ids || !e.uidCount || e.uidCount>MaxUidEntries)return false;
  for(uint32_t i=1;i<e.uidCount;i++)if(ids[i]!=ids[0]+i)return false;
  return writeRange108(dest,capacity,e,ids[0]);
}
'''+s[b:]
    s=swap(s,'b.originalUidBytes+index*4','b.originalUidBytes')
    return swap(s,'return trusted==uid;', 'return uint32_t(trusted+index)==uid;')


def client(s):
    a=s.index('  uint8_t chunk[sizeof(Update106)+Chunk106];')
    b=s.index('    if(!send<Bridge>(&call,1))',a)
    segment=s[a:b].replace('  uint8_t chunk[sizeof(Update106)+Chunk106];','  uint8_t chunk[sizeof(Update106)];')
    segment=segment[:segment.index('    std::memcpy(chunk+sizeof(u)')]+'''    call.bytes106=updateBytes106(len);
    call.upload108=static_cast<const uint8_t*>(src)+i;
'''
    s=s[:a]+segment+s[b:]
    s=swap(s,'const void* src,uint32_t n,uint32_t flags) {','const void* src,uint32_t n,uint32_t flags,void* loan=nullptr) {')
    s=swap(s,'  call.originalResourceId=id;call.payload106=chunk;','  call.loan110=loan;call.originalResourceId=id;call.payload106=chunk;')
    return swap(s,'  Call list[16]{};',"""  if(Bridge::m109Features()&2u){
    Call span{};span.kind=kind;span.startRegister=start;
    span.registerCount=n;span.vectors=data;span.span109=true;
    return send<Bridge>(&span,1);
  }
  Call list[16]{};""")


def mapper(s):
    s=swap(s,'  uint8_t* payload106=nullptr;','  uint8_t* payload106=nullptr;\n  const uint8_t* upload108=nullptr;')
    s=swap(s,'        std::memcpy(call.payload106,&token,sizeof(token));','''        std::memcpy(call.payload106,&token,sizeof(token));
        if(call.upload108){
          ldb_m100::Update106 u;std::memcpy(&u,call.payload106,sizeof(u));
          if(!u.length || u.length>ldb_m100::Chunk106 ||
             ldb_m100::updateBytes106(u.length)!=call.bytes106 ||
             u.offset>UINT32_MAX-u.length || (u.flags&~0xb800u) ||
             (u.flags&0x3000u)==0x3000u)return Result::LegacyBeforePublish;
          out.opcode=call.op106;out.bytes=call.bytes106;
          return Result::FastEligible;
        }''')
    s=swap(s,'std::array<uint8_t,MaxFloatPayload> body{};', 'std::array<uint8_t,MaxFloatPayload> body;')
    s=swap(s,'if constexpr(Materialize)out={};\n  else out.bytes=0;', 'out.bytes=0;')
    s=swap(s,'struct Call {','struct Call {\n  bool span109=false; void* loan110=nullptr;')
    s=swap(s,'call.registerCount>16','call.registerCount>(call.span109?256u:16u)')
    s=swap(s,'        std::memcpy(out.body.data()+sizeof(range),call.vectors,',
             '        if(!call.span109)std::memcpy(out.body.data()+sizeof(range),call.vectors,')
    return swap(s,'    if(originalUids[i]==UINT32_MAX ||','    if(calls[i].upload108 || calls[i].span109 || originalUids[i]==UINT32_MAX ||')


def control197(s):
    # Present resets the ordinal. Compare serials only within a bounded
    # forward window, never accept duplicates or the ambiguous half turn.
    for name in ('h.originalUid', 'originalUid', 'nextOriginalUid'):
        s=swap(s, name+'==UINT32_MAX ||', '')
    a=s.index('       // Original LDB Present()')
    b=s.index('                  h.originalOrdinal!=lastOrdinal_',a)
    return s[:a]+'''       // The original FIFO owns this UID. Ordinals restart at Present.
       (uint32_t(h.originalUid-lastUid_)>=0x80000000u ||
        (h.originalUid==lastUid_ && (seen_ ||
'''+s[b:]


def reset197(s):
    # State, ownership and exact next UID already distinguish an unset offer.
    for expr in ('nextOriginalUid>=UINT32_MAX-1 || ', 'offerUid==UINT32_MAX || ',
                 'backendUid!=UINT32_MAX && '):
        s=swap(s,expr,'')
    return swap(s,'resetOfferUid_<UINT32_MAX-1 &&','',2)


def bridge(root,changes):
    util=root/'util'
    ipc=util/'ipc_full'
    def patch(path,fn):
        data=changes[path] if path in changes else path.read_bytes()
        changes[path]=fn(data.decode().replace('\r\n','\n')).encode()
    patch(ipc/'m101_d3d9_typed_mapper.h',mapper)
    patch(ipc/'m105_original_client_resource_callsites.h',client)
    patch(ipc/'m105_pscs_original_uid_receipt.h',proof)
    patch(ipc/'m105_original_control_uid_witness.h',control197)
    patch(ipc/'m105_original_reset_source_barrier.h',reset197)
    patch(ipc/'m105_original_reset_drain_protocol.h',lambda s: swap(s,'ownedOriginalUid!=UINT32_MAX &&',''))
    patch(ipc/'m105_host_ordered_v2_runtime.h',lambda s:swap(s,'borrowed.origin.uidCount==1','borrowed.origin.uidCount>=1'))
    changes[ipc/'m108_stream.h']=source('stream.h').encode()
    patch(util/'util_bridgecommand.h',commands)
    anchor='  std::lock_guard<std::mutex> lock(s_pWriterChannel->m_mutex);'
    patch(util/'util_bridgecommand.cpp',lambda s:swap(s,anchor,anchor+'''
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  if(!m108FlushLocked())return false;
#endif'''))
    import m115_stage
    m115_stage.install(util,changes,patch)
    import m116_stage
    m116_stage.install(util,changes,patch)
    import m117_stage
    m117_stage.install(util,changes,patch)
    import m118_stage
    m118_stage.install(util,patch)
    import m119_stage
    m119_stage.install(util,changes,patch)
    import m120_stage
    m120_stage.install(util,changes,patch)
    import m121_stage
    m121_stage.install(util,patch)
    import m122_stage
    m122_stage.install(util,changes,patch)
    import m123_stage
    m123_stage.install(util,changes,patch)
    import m125_stage
    m125_stage.install(util,patch,changes)
    return changes


def commands(s):
    anchor='#include "ipc_full/m101_d3d9_typed_mapper.h"'
    s=swap(s,anchor,anchor+'\n#include "ipc_full/m108_stream.h"\n#include <chrono>')
    anchor='  static Result m105SubmitOriginalTyped('
    s=swap(s,anchor,source('bridge.inc')+anchor)
    a=s.index('#if defined(LDB_M105_RESET_WRITER_GATE_STAGED)',s.index(anchor))
    b=s.index('#endif',a)+6
    s=s[:a]+'''    if(!m105OriginalResetWriterBarrier().admitTypedPublicationUnderWriterLock())
      return Result::Failure;'''+s[b:]
    a=s.index('    if(ldb_m101_callsite::preflightBatch(',s.index(anchor))
    b=s.index('      if(legacySafeNoPublishOut)',a)
    s=s[:a]+"""    ldb_m101_callsite::Prepared prepared109;
    const bool single109=count==1 && m109Features()!=0;
    if((single109?ldb_m101_callsite::prepare<true>(*calls,identity,authority,prepared109):
        ldb_m101_callsite::preflightBatch(calls,count,identity,authority))!=ldb_m101_callsite::Result::FastEligible) {
"""+s[b:]
    a=s.index('    s_commandOwned=true;',s.index(anchor))+len('    s_commandOwned=true;')
    b=s.index('\n  }\n#endif',a)
    s=s[:a]+'\n'+source('append.inc')+s[b:]
    lock='    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);'
    at=s.index(lock,s.index(anchor))
    s=s[:at]+source('sample.inc')+s[at:]
    at=s.index(lock,at)+len(lock)
    s=s[:at]+'\n    if(sample111)locked111=Clock111::now();'+s[at:]
    for name in ('SnapshotOriginalNextCursor','CommitSourceArmAtOriginalWriterFence',
                 'ApplyOriginalLifecycleReply','FenceOriginalRetire',
                 'SealOriginalWriterForReset','SubmitOriginalDirect'):
        a=s.index(lock,s.index(' m105'+name+'('))+len(lock)
        ret={'FenceOriginalRetire':'-1','SubmitOriginalDirect':'Result::Failure'}.get(name,'false')
        s=s[:a]+'\n    if(!m108FlushLocked())return '+ret+';'+s[a:]
    anchor='    return m105OriginalResetWriterBarrier().admitOriginalCommand('
    s=swap(s,anchor,'    if(!m108FlushLocked())return false;\n'+anchor)
    a=s.index('    if(!m105OriginalResetWriterBarrier()',s.index('  static Result submitNativeScalar('))
    return s[:a]+'    if(!m108FlushLocked())return Result::Failure;\n'+s[a:]

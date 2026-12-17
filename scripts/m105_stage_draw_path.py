# SPDX-License-Identifier: MIT
"""Stage after the pinned C53 imports. Preserve UID, admission and no-replay rules."""
from hashlib import sha256
from m105_stage_resource_capacity import swap


def client(s):
    s = swap(s, '  std::atomic<uint32_t> oneShotDrawClaimed{0};',
             '''  std::atomic<uint32_t> oneShotDrawClaimed{0};
  std::atomic<uint32_t> reportedRoutes{0};''')
    s = swap(s, '  s.drawMode.store(mode,std::memory_order_release);',
             '''  s.reportedRoutes.store(0,std::memory_order_relaxed);
  s.drawMode.store(mode,std::memory_order_release);''')
    s = swap(s, '    bool ordinaryResponseRequired) {',
             '    bool ordinaryResponseRequired,uint32_t* publishedUid=nullptr) {')
    s = swap(s, '  if(mode==1 &&\n     s.oneShotDrawClaimed.exchange(1,std::memory_order_acq_rel)!=0)',
             '''  // Same pure geometry filter as the mapper. Do not spend the epoch's
  // single attempt or enter the writer for an unsupported topology.
  if((mode==1 || mode==2) && (primitive!=4u || !vertices || !count))
    return IndexedDrawRoute::LegacyBeforePublish;
  if(mode==1 && (s.oneShotDrawClaimed.load(std::memory_order_relaxed)!=0 ||
     s.oneShotDrawClaimed.exchange(1,std::memory_order_acq_rel)!=0))''')
    return swap(s, '''  if(result==bridge_util::Result::Success)
    return IndexedDrawRoute::OriginalTypedPublished;''',
                '''  if(result==bridge_util::Result::Success) {
    if(publishedUid)*publishedUid=firstOriginalUid;
    return IndexedDrawRoute::OriginalTypedPublished;
  }''')


def device(s):
    anchor='  const auto m105Draw=ldb_m105_client_lifecycle::originalIndexedDraw<DeviceBridge>('
    s=swap(s,anchor,'  uint32_t m105PublishedUid=0;\n'+anchor)
    s=swap(s,'''      GlobalOptions::getSendAllServerResponses());
  if(ldb_m105_client_lifecycle::armedForDevice(uint64_t(getId()))) {
    static std::atomic<uint32_t> m105RouteBits{0};''',
           '''      GlobalOptions::getSendAllServerResponses(),&m105PublishedUid);
  if(ldb_m105_client_lifecycle::armedForDevice(uint64_t(getId()))) {
    auto& m105RouteBits=ldb_m105_client_lifecycle::runtime().reportedRoutes;''')
    s=swap(s,'    if(!(m105RouteBits.fetch_or(m105RouteBit,std::memory_order_relaxed)&m105RouteBit))',
           '''    if(!(m105RouteBits.load(std::memory_order_relaxed)&m105RouteBit) &&
       !(m105RouteBits.fetch_or(m105RouteBit,std::memory_order_relaxed)&m105RouteBit)) try {''')
    return swap(s,'          " replies="+std::to_string(uint32_t(GlobalOptions::getSendAllServerResponses())));',
      '''          " replies="+std::to_string(uint32_t(GlobalOptions::getSendAllServerResponses()))+
          " epoch="+std::to_string(ldb_m105_client_lifecycle::runtime().identity.deviceEpoch)+
          " published_uid="+std::to_string(m105PublishedUid));
    } catch (...) { /* diagnostics cannot change a published Draw */ }''')


GRANT = '''      const bool singleIndexed=count==1 &&
          calls[0].kind==ldb_m101_callsite::CallKind::DrawIndexed;
      constexpr uint32_t indexedBytes=uint32_t(sizeof(ldb_m100::BlockHeader)+
          sizeof(ldb_m100::RecordHeader)+sizeof(ldb_m100::DrawIndexed));
      const uint32_t blockCapacity=singleIndexed?indexedBytes:ldb_m100::MaxBlockBytes;
      const uint32_t totalReserve=prefix+blockCapacity;'''


# The preflight and append run under the same writer lock. Writer::append
# checks topology and counts. Keep identity and UID checks at final append.
DIRECT = '''ldb_m101_callsite::trusted(identity) && uid!=UINT32_MAX &&
            writer.active() && writer.recordCount()==0 &&
            writer.append(ldb_m100::Opcode::DrawIndexed,uid,
                          &calls[0].indexed,sizeof(ldb_m100::DrawIndexed)) &&
            writer.recordCount()==1'''


def writer(source):
    start=source.index('  static Result m105SubmitOriginalTyped(')
    end=source.index('    firstUidOut=first;',start)
    s=source[start:end]
    s=swap(s,'      const uint32_t totalReserve=prefix+ldb_m100::MaxBlockBytes;',GRANT)
    s=swap(s,'''      std::array<uint32_t,ldb_m100::MaxRecords> originalUids{};
      for(uint32_t i=0;i<count;++i)originalUids[i]=uint32_t(uidStart+i);''',
           '''      // Only the initialized prefix is passed to writePrefix.
      std::array<uint32_t,ldb_m100::MaxRecords> originalUids;
      if(singleIndexed) {
        const uint32_t uid=uint32_t(uidStart);
        originalUids[0]=uid;
        if(!('''+DIRECT+'''))
          throw std::runtime_error("M105 indexed final append rejected");
      } else {
      for(uint32_t i=0;i<count;++i)originalUids[i]=uint32_t(uidStart+i);''')
    batch=s.index('      for(uint32_t i=0;i<count;++i)originalUids')
    seal=s.index('      uint32_t blockBytes=0;',batch)
    s=s[:batch]+''.join('  '+line for line in s[batch:seal].splitlines(True))+'      }\n'+s[seal:]
    return source[:start]+swap(s,'g.capacity=ldb_m100::MaxBlockBytes;', 'g.capacity=blockCapacity;')+source[end:]


def endpoint(s):
    s=swap(s,'  uint64_t rejected=0;', '''  uint64_t rejected=0;
  uint32_t firstAcceptedUid=0;''')
    return swap(s,'        ++e->accepted;', '''        if(++e->accepted==1 && borrowed.origin.uidCount==1)
          std::memcpy(&e->firstAcceptedUid,borrowed.originalUidBytes,sizeof(uint32_t));''')


def server(s):
    return swap(s,'''        if(m105Proof->accepted==1)
          Logger::info("M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED");''',
      '''        if(m105Proof->accepted==1 || m105Proof->accepted==64 ||
           m105Proof->accepted==4096 || (m105Proof->accepted&0xfffffu)==0) try {
          if(m105Proof->accepted==1)
            Logger::info("M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED");
          Logger::info("M105_HOST_V2_PROGRESS epoch="+std::to_string(m105Proof->trusted.deviceEpoch)+
             " first_uid="+std::to_string(m105Proof->firstAcceptedUid)+
             " accepted_blocks="+std::to_string(m105Proof->accepted));
        } catch (...) { /* no effect on delivery */ }''')


def stage(root):
    changes={}
    for name,patch in [('client/d3d9_device.cpp',device),
                       ('util/ipc_full/m105_original_client_resource_callsites.h',client),
                       ('util/util_bridgecommand.h',writer),
                       ('util/ipc_full/m105_host_ordered_v2_runtime.h',endpoint),
                       ('util/ipc_full/m105_host_dxvk_v2_adapter.h',host_adapter),
                       ('server/main.cpp',server)]:
        p=root/name
        changes[p]=patch(p.read_text('utf8')).encode('utf8')
    for p,data in changes.items():
        p.write_bytes(data)
    return {str(p.relative_to(root)):sha256(data).hexdigest() for p,data in changes.items()}


def host_adapter(s):
    # One record can request at most one pin. Receiver still checks capacity
    # against decoded count before UID callbacks or device side effects.
    s=swap(s,'  struct Scope {','  template<uint32_t Slots> struct PinScope {')
    s=swap(s,'static_cast<Scope*>','static_cast<PinScope*>',3)
    s=swap(s,'~Scope()', '~PinScope()')
    s=swap(s,'Entry,ldb_m100::MaxRecords>', 'Entry,Slots>')
    s=swap(s,'RecordResult,ldb_m100::MaxRecords>', 'RecordResult,Slots>')
    sig=s[s.index('  static ldb_m100::Delivery consume('):s.index('    auto* host=static_cast<HostDxvkV2*>')]
    return swap(s,sig,sig+'''    if(trusted.recordCount==1)
      return consumeBounded<1>(context,key,shared,bytes,trusted,source);
    return consumeBounded<ldb_m100::MaxRecords>(context,key,shared,bytes,trusted,source);
  }
  template<uint32_t Slots>
'''+sig.replace(' consume(', ' consumeBounded(')+'''    using Scope=PinScope<Slots>;
''')


def receiver(s):
    # Keep the pinned decoder, negotiated envelope and ordered UID authority.
    # Only the single DrawIndexed case has no token or inter-record ordering.
    anchor='  ScopedPins pins(provider);'
    draw=s[s.index('        DrawIndexed d{};'):s.index(';break;',s.index('        DrawIndexed d{};'))+1]
    finish=s[s.index('    results[i].uid=r.uid;'):s.index('    *executed=i+1;')]
    return swap(s,anchor,'''  if(requireOriginalUid && decoded.count==1 &&
     decoded.records[0].opcode==Opcode::DrawIndexed) {
    const auto& r=decoded.records[0];
    HRESULT hr=E_INVALIDARG;
'''+draw+ '\n'+finish.replace('results[i]', 'results[0]')+'''    *executed=1;
    return Delivery::Accepted;
  }
'''+anchor)

// SPDX-License-Identifier: MIT
// Injected INSIDE the original Bridge<BridgeId::Device> specialization,
// only with LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1. No game caller is enabled.
// These are true source s_cmdUID allocations under the existing writer mutex.
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  struct M105OriginalCall {
    ldb_m100::Opcode opcode;
    const void* payload;
    uint32_t bytes;
  };
  static Result m105SubmitOriginalDirect(
      uint64_t authenticatedSession,uint32_t authenticatedStream,
      uint32_t authenticatedEpoch,const M105OriginalCall* calls,
      uint32_t count,uint32_t& firstUidOut) {
    firstUidOut=0;
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !authenticatedSession || !authenticatedStream || !authenticatedEpoch ||
       !calls || !count || count>ldb_m100::MaxRecords ||
       !s_pWriterChannel || s_commandOwned)
      return Result::Failure;
    auto& q=s_pWriterChannel->commands;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(!healthy() || !q || s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->exchange(true,std::memory_order_relaxed))
      return Result::Failure;
    s_commandOwned=true;
    using OriginalSpan=typename ldb_full::MessageQueue::M105OriginalSpan;
    OriginalSpan span{};
    bool committed=false;
    bool published=false;
    uint32_t nextUid=0;
    try {
      // No pending generic/native/leased command may be overtaken.
      if(!q->flush())throw std::runtime_error("M105 original ordered flush");
      const uint64_t uidStart=static_cast<uint64_t>(s_cmdUID);
      const uint64_t ordinalStart=static_cast<uint64_t>(s_cmdCounter);
      if(uidStart>UINT32_MAX-count || ordinalStart>UINT64_MAX-count)
        throw std::runtime_error("M105 original UID/ordinal wrap");
      const uint64_t originalBlock=q->m105WriterQueueSequence();
      if(!originalBlock || originalBlock==UINT64_MAX)
        throw std::runtime_error("M105 original queue initial/reseed barrier");
      const uint32_t prefix=ldb_m105_provenance::prefixBytes(count);
      const uint32_t totalReserve=prefix+ldb_m100::MaxBlockBytes;
      if(!prefix || !q->m105ReserveOriginal(totalReserve,span))
        throw std::runtime_error("M105 original UploadPool credit");
      ldb_m101::Grant g{};
      g.mappedBytes=span.bytes+prefix;g.capacity=ldb_m100::MaxBlockBytes;
      g.sessionNonce=authenticatedSession;g.streamId=authenticatedStream;
      g.deviceEpoch=authenticatedEpoch;g.blockSequence=originalBlock;
      g.leaseId=ldb_m105_provenance::originalLeaseId(
        span.upload.slot,span.upload.generation);
      g.firstSequence=ordinalStart;
      g.capabilities=ldb_m100::SupportedCapabilities;
      ldb_m101::Writer writer{};
      if(!writer.begin(g))throw std::runtime_error("M105 original writer begin");
      std::array<uint32_t,ldb_m100::MaxRecords> originalUids{};
      for(uint32_t i=0;i<count;++i) {
        originalUids[i]=uint32_t(uidStart+i);
        if(!writer.append(calls[i].opcode,originalUids[i],
                           calls[i].payload,calls[i].bytes))
          throw std::runtime_error("M105 original typed record reject");
      }
      uint32_t blockBytes=0;
      if(!writer.seal(&blockBytes))
        throw std::runtime_error("M105 original final span seal");
      ldb_m105_provenance::Envelope proof{};
      proof.sessionNonce=g.sessionNonce;proof.streamId=g.streamId;
      proof.deviceEpoch=g.deviceEpoch;proof.leaseId=g.leaseId;
      proof.blockSequence=g.blockSequence;proof.firstSequence=g.firstSequence;
      proof.uidCount=count;proof.blockBytes=blockBytes;
      if(!ldb_m105_provenance::writePrefix(
            span.bytes,span.reserved,proof,originalUids.data()))
        throw std::runtime_error("M105 original UID source receipt reject");
      if(!writer.publish([&](const ldb_m101::Grant&,
                            uint32_t completedBytes) {
            return completedBytes==proof.blockBytes &&
                   q->m105PublishOriginal(span,proof);
          },blockBytes))
        throw std::runtime_error("M105 original FIFO publication failed");
      published=true;
      nextUid=uint32_t(uidStart);
      committed=true;
      s_cmdUID+=count;
      s_cmdCounter+=count;
    } catch (...) {
      // Pre-publication failures return original allocator credit. Once the
      // pool is Published, the existing MessageQueue faults, no scalar replay.
      if(span.active) {
        try {q->m105CancelOriginal(span);} catch (...) { /* channel faults */ }
      }
    }
    s_pWriterChannel->pbCmdInProgress->store(false,std::memory_order_relaxed);
    s_commandOwned=false;
    if(!committed || !published) {
      reportFault("m105-original-submit",0,0);
      return Result::Failure;
    }
    firstUidOut=nextUid;
    return Result::Success;
  }
#endif

// The original x64 DeviceBridge reader remains the only legal queue owner.
// Called after original waitForCommand() has installed read ownership.
// The callback is synchronous. It may call official DXVK V2 once after the
// authentic per-record UID receipt is verified; never retain shared pointers.
#if !defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  template<class OriginalReceiver>
  static Result m105ReadOriginalDirect(
      uint64_t authenticatedSession,uint32_t authenticatedStream,
      uint32_t authenticatedEpoch,OriginalReceiver&& receive) {
    auto& q=getReaderChannel().commands;
    if(!q || !q->m105Ready())return Result::Failure;
    if(!s_readActive.load(std::memory_order_acquire)) {
      reportFault("m105-original-host-ownership",0,0);
      return Result::Failure;
    }
    s_readActive.store(false,std::memory_order_release);
    const uint64_t originalLease=q->m105ReaderLeaseId();
    const uint64_t originalBlock=q->m105ReaderQueueSequence();
    ldb_m105_provenance::Borrowed borrowed{};
    try {
      if(!originalLease || originalBlock==UINT64_MAX ||
         !q->m105BorrowOriginal(authenticatedSession,authenticatedStream,
            authenticatedEpoch,originalLease,originalBlock,borrowed) ||
         !receive(borrowed)) {
        q->m105RejectOriginal();
        reportFault("m105-original-borrow-reject",0,0);
        return Result::Failure;
      }
      q->m105FinishOriginal();
      return Result::Success;
    } catch (...) {
      q->m105RejectOriginal();
      reportFault("m105-original-host-fault",0,0);
      return Result::Failure;
    }
  }
#endif

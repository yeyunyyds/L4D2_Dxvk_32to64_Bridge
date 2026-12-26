// SPDX-License-Identifier: MIT
// Staged INSIDE real Bridge<BridgeId::Device>, Client x86 ONLY and only
// under LDB_M105_EXPERIMENTAL_QUEUE_HOOK. Source D3D9 -> typed M100 records,
// authoritative S2 preflight/append, genuine original s_cmdUID, original
// StreamWriter FIFO + UploadPool. No gameplay callsite installed here.
// The resource authority MUST be protected by THIS ORIGINAL writer mutex,
// and its tokens MUST originate in the ordered Host lifecycle/ACK path.
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  static Result m105SubmitOriginalTyped(
      uint64_t authenticatedSession,uint32_t authenticatedStream,
      uint32_t authenticatedEpoch,
      const ldb_m101_callsite::Call* calls,uint32_t count,
      const ldb_m101_callsite::TrustedIdentity& identity,
      const ldb_m101_callsite::ResourceAuthority& authority,
      uint32_t& firstUidOut,
      bool* legacySafeNoPublishOut=nullptr) {
    // Separate a *proved never-published* miss from ANY error after original
    // UploadPool/UID reservation or attempted FIFO publication. The caller
    // must NEVER infer retry safety from Bridge::healthy(): reportFault()
    // may record a diagnostic without synchronously poisoning the queue.
    firstUidOut=0;
    if(legacySafeNoPublishOut)*legacySafeNoPublishOut=false;
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !authenticatedSession || !authenticatedStream || !authenticatedEpoch ||
       identity.sessionNonce!=authenticatedSession ||
       identity.streamId!=authenticatedStream ||
       identity.deviceEpoch!=authenticatedEpoch ||
       !identity.sourceDeviceIdentity || !identity.negotiatedFullV1 ||
       !authority.resolveExisting || !calls || !count ||
       count>ldb_m100::MaxRecords || !s_pWriterChannel || s_commandOwned)
      return Result::Failure;
    auto& q=s_pWriterChannel->commands;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(!healthy() || !q || s_commandOwned)return Result::Failure;
#if defined(LDB_M105_RESET_WRITER_GATE_STAGED)
    // A direct PSCS writer does NOT pass through the ordinary Command ctor.
    // Honor the same original Writer mutex Reset stop before any UID/lease
    // reservation. Not a legacy-safe miss after the reset barrier sealed.
    if(!m105OriginalResetWriterBarrier()
           .admitTypedPublicationUnderWriterLock())
      return Result::Failure;
#endif
    // This is the ONLY source fastpath rejection that can authorize legacy
    // retry: same original writer mutex, before s_cmdUID allocation,
    // original pool lease, or any command byte publication.
    if(ldb_m101_callsite::preflightBatch(
         calls,count,identity,authority)!=ldb_m101_callsite::Result::FastEligible) {
      if(legacySafeNoPublishOut)*legacySafeNoPublishOut=true;
      return Result::Failure;
    }
    bool expectedNotBusy=false;
    if(!s_pWriterChannel->pbCmdInProgress->compare_exchange_strong(
         expectedNotBusy,true,std::memory_order_acq_rel))
      return Result::Failure;
    s_commandOwned=true;
    using OriginalSpan=typename ldb_full::MessageQueue::M105OriginalSpan;
    OriginalSpan span{};
    bool committed=false;
    bool published=false;
    uint32_t first=0;
    try {
      if(!q->flush())throw std::runtime_error("M105 typed original flush");
      const uint64_t uidStart=static_cast<uint64_t>(s_cmdUID);
      const uint64_t ordinalStart=static_cast<uint64_t>(s_cmdCounter);
      if(uidStart>UINT32_MAX-count || ordinalStart>UINT64_MAX-count)
        throw std::runtime_error("M105 typed original UID overflow");
      const uint64_t originalBlock=q->m105WriterQueueSequence();
      if(originalBlock==UINT64_MAX)
        throw std::runtime_error("M105 typed original queue reseed");
      const uint32_t prefix=ldb_m105_provenance::prefixBytes(count);
      const uint32_t totalReserve=prefix+ldb_m100::MaxBlockBytes;
      if(!prefix || !q->m105ReserveOriginal(totalReserve,span))
        throw std::runtime_error("M105 typed original UploadPool credit");
      ldb_m101::Grant g{};
      g.mappedBytes=span.bytes+prefix;g.capacity=ldb_m100::MaxBlockBytes;
      g.sessionNonce=authenticatedSession;g.streamId=authenticatedStream;
      g.deviceEpoch=authenticatedEpoch;g.blockSequence=originalBlock;
      g.leaseId=ldb_m105_provenance::originalLeaseId(
        span.upload.slot,span.upload.generation);
      g.firstSequence=ordinalStart;
      g.capabilities=ldb_m100::SupportedCapabilities;
      ldb_m101::Writer writer{};
      if(!writer.begin(g))
        throw std::runtime_error("M105 typed original writer begin");
      std::array<uint32_t,ldb_m100::MaxRecords> originalUids{};
      for(uint32_t i=0;i<count;++i)originalUids[i]=uint32_t(uidStart+i);
      // The same original mutex protects the source receipts during BOTH
      // metadata-only preflight and the final one-record-at-a-time encode.
      // No separate UID counter, no new queue, no full assembled packet.
      if(!ldb_m101_callsite::appendBatchAuthorized(
           writer,calls,count,identity,authority,originalUids.data()))
        throw std::runtime_error("M105 typed token or final append rejected");
      uint32_t blockBytes=0;
      if(!writer.seal(&blockBytes))
        throw std::runtime_error("M105 typed final-span seal");
      ldb_m105_provenance::Envelope proof{};
      proof.sessionNonce=g.sessionNonce;proof.streamId=g.streamId;
      proof.deviceEpoch=g.deviceEpoch;proof.leaseId=g.leaseId;
      proof.blockSequence=g.blockSequence;proof.firstSequence=g.firstSequence;
      proof.uidCount=count;proof.blockBytes=blockBytes;
      if(!ldb_m105_provenance::writePrefix(
           span.bytes,span.reserved,proof,originalUids.data()))
        throw std::runtime_error("M105 typed UID provenance");
      if(!writer.publish([&](const ldb_m101::Grant&,
                              uint32_t completedBytes) {
            return completedBytes==proof.blockBytes &&
                   q->m105PublishOriginal(span,proof);
          },blockBytes))
        throw std::runtime_error("M105 typed FIFO publish");
      published=true;
      first=uint32_t(uidStart);
      committed=true;
      s_cmdUID+=count;
      s_cmdCounter+=count;
    } catch (...) {
      if(span.active) {
        try {q->m105CancelOriginal(span);} catch (...) { /* faulted */ }
      }
    }
    s_pWriterChannel->pbCmdInProgress->store(false,std::memory_order_relaxed);
    s_commandOwned=false;
    if(!committed || !published) {
      reportFault("m105-typed-submit",0,0);
      return Result::Failure;
    }
    firstUidOut=first;
    return Result::Success;
  }
#endif

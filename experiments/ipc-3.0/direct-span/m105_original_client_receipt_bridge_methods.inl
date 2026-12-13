// SPDX-License-Identifier: MIT
// Actual Client32 source-cache operations protected by the ORIGINAL
// DeviceBridge writer mutex. Called only AFTER original response loan is
// copied and released; NEVER wait for the Host while holding this mutex.
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
#define LDB_M105_RESET_WRITER_GATE_STAGED 1
  // The real original x86 DeviceBridge allocator, not a derived UID
  // estimate. M must take this snapshot at a QUIESCENT original control
  // barrier, keep publication fenced, and authenticate the exact values
  // with Host before arming either side's experimental resource transport.
  static bool m105SnapshotOriginalNextCursor(
      uint32_t& nextOriginalUid,uint64_t& nextOriginalOrdinal) {
    nextOriginalUid=0;nextOriginalOrdinal=0;
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !s_pWriterChannel || s_commandOwned)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    auto& q=s_pWriterChannel->commands;
    if(!q || !healthy() || s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
      return false;
    // A pending original Native writer block must enter the SAME FIFO
    // before the new handshake can claim an original source frontier.
    if(q->pending()&&!q->flush()) {
      reportFault("m105-source-cursor-flush",0,0);return false;
    }
    if(uint64_t(s_cmdUID)>=UINT32_MAX)
      return false;
    nextOriginalUid=uint32_t(s_cmdUID);
    nextOriginalOrdinal=uint64_t(s_cmdCounter);
    return true;
  }
  // Commit the one real M105 Client Source arm atomically with reading
  // the genuine original Writer's NEXT UID/ordinal. This is not a new
  // queue or UID generator. No Host wait takes place under the mutex.
  // A second original Command after Offer and before this barrier would
  // have transmitted unextended legacy bytes into an installed M105 Host;
  // refuse activation instead of asserting an imagined Host frontier.
  template<class Commit>
  static bool m105CommitSourceArmAtOriginalWriterFence(
      uint32_t alreadyConsumedOfferUid,uint32_t& nextOriginalUid,
      uint64_t& nextOriginalOrdinal,Commit&& commit) {
    nextOriginalUid=UINT32_MAX;nextOriginalOrdinal=UINT64_MAX;
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !s_pWriterChannel || s_commandOwned ||
       alreadyConsumedOfferUid>=UINT32_MAX-1)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    auto& q=s_pWriterChannel->commands;
    if(!q || !healthy() || s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
      return false;
    if(q->pending() && !q->flush()){
      reportFault("m105-original-arm-fence-flush",0,0);return false;
    }
    if(uint64_t(s_cmdUID)!=uint64_t(alreadyConsumedOfferUid)+1 ||
       uint64_t(s_cmdCounter)==UINT64_MAX)return false;
    nextOriginalUid=uint32_t(s_cmdUID);
    nextOriginalOrdinal=uint64_t(s_cmdCounter);
    // The callback may ONLY register M's existing Source Receipts/Runtime.
    // No blocking Host command or nested Writer lock is allowed here.
    return commit(nextOriginalUid,nextOriginalOrdinal);
  }
  static bool m105ApplyOriginalLifecycleReply(
      ldb_m105_source::Receipts<4096>& source,
      const ldb_m101_callsite::TrustedIdentity& trust,
      const ldb_m105_lifecycle_wire::Wire& wire,
      uint32_t expectedUid,uint64_t expectedOrdinal) {
    if(!s_pWriterChannel || !s_pWriterChannel->commands ||
       !s_pWriterChannel->commands->healthy() ||
       !s_pWriterChannel->data)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire) ||
       m105OriginalResetWriterBarrier().isBlocked())
      return false;
    return ldb_m105_lifecycle_wire::applyAuthenticated(
       source,trust,&wire,sizeof(wire),expectedUid,expectedOrdinal,true);
  }
  static int m105FenceOriginalRetire(
      ldb_m105_source::Receipts<4096>& source,
      const ldb_m101_callsite::TrustedIdentity& trust,
      uint32_t sourceId,ldb_m100::Kind kind,
      ldb_m100::ResourceToken* token) {
    if(token)*token={};
    if(!token || !s_pWriterChannel || !sourceId)return -1;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire) ||
       m105OriginalResetWriterBarrier().isBlocked())
      return -1;
    if(!source.lookup(trust,sourceId,kind,token))
      return 0; // legacy-only untracked resource, not a fast-path token
    return source.beginRetire(trust,sourceId,*token)?1:-1;
  }
  // The original writer constructor and typed-PSCS publication share this
  // one state machine. Per-device source identity is captured at the fenced
  // transition, but ALL original DeviceBridge commands are blocked until
  // the authenticated Reset ACK: resource commands use independent handles.
  static ldb_m105_reset::OriginalSourceWriterBarrier&
  m105OriginalResetWriterBarrier() noexcept {
    static ldb_m105_reset::OriginalSourceWriterBarrier barrier{};
    return barrier;
  }
  template<class SourceQuiescence>
  static bool m105SealOriginalWriterForReset(
      uint64_t exactOriginalDevice,uint32_t& nextUid,
      uint64_t& priorOrdinal,SourceQuiescence&& sourceIsQuiescent) {
    nextUid=UINT32_MAX;priorOrdinal=UINT64_MAX;
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !exactOriginalDevice || !s_pWriterChannel || s_commandOwned)
      return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    auto& q=s_pWriterChannel->commands;
    if(!q || !healthy() || s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire) ||
       m105OriginalResetWriterBarrier().isBlocked())
      return false;
    if(q->pending() && !q->flush()) {
      reportFault("m105-reset-writer-pending-flush",0,0);return false;
    }
    if(uint64_t(s_cmdUID)>=UINT32_MAX ||
       uint64_t(s_cmdCounter)==UINT64_MAX ||
       !sourceIsQuiescent()) {
      // Source may already have frozen its registrations. A failed seal
      // must not leave old Native commands publishing with live tokens.
      m105OriginalResetWriterBarrier().poison();return false;
    }
    nextUid=uint32_t(s_cmdUID);
    priorOrdinal=uint64_t(s_cmdCounter);
    // This source callback executed with the real Writer mutex held and
    // original pending queue flushed. It either proved zero live tokens
    // or atomically froze S2 source registration authority.
    if(!m105OriginalResetWriterBarrier().seal(
         exactOriginalDevice,nextUid,priorOrdinal,true,true,true)) {
      m105OriginalResetWriterBarrier().poison();return false;
    }
    return true;
  }
  // Must execute only AFTER the true original DeviceBridge writer mutex
  // is acquired by Bridge<BridgeId::Device>::Command's constructor.
  static bool m105AdmitOriginalCommandUnderWriterLock(
       Commands::D3D9Command command,uintptr_t commandHandle) noexcept {
    if(!std::is_same<BridgeId,::BridgeId::Device>::value)return true;
    return m105OriginalResetWriterBarrier().admitOriginalCommand(
        uint16_t(command),uint32_t(s_cmdUID),true,
        uint64_t(commandHandle),
        uint16_t(Commands::IDirect3DDevice9Ex_Reset),
        uint16_t(Commands::IDirect3DDevice9Ex_ResetEx));
  }
  static bool m105OriginalResetWriterSealedForDevice(
       uint64_t exactOriginalDevice) {
    if(!s_pWriterChannel || !exactOriginalDevice)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    return m105OriginalResetWriterBarrier().matchesSource(
        exactOriginalDevice);
  }
  // The real original 0xfffc constructor is active and owns writer mutex.
  // Publish a physical producer-cacheline stop witness BEFORE Command dtor
  // flushes its exact final FIFO block. Host validates it at owned head.
  static bool m105StampOriginalStopInsideCommand(
       uint64_t exactDevice,uint32_t originalUid,uint64_t ordinal,
       uint64_t challenge,uint64_t session,uint32_t epoch) {
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !s_pWriterChannel || !s_pWriterChannel->commands ||
       !s_commandOwned ||
       !s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire) ||
       !healthy() || !exactDevice || exactDevice>UINT32_MAX ||
       uint32_t(s_cmdUID)!=originalUid ||
       uint64_t(s_cmdCounter)!=ordinal ||
       m105OriginalResetWriterBarrier().state()!=
           ldb_m105_reset::OriginalSourceWriterBarrier::State::OfferPublished ||
       !m105OriginalResetWriterBarrier().matchesSource(exactDevice) ||
       m105OriginalResetWriterBarrier().resetOfferUid()!=originalUid)
      return false;
    return s_pWriterChannel->commands->m105StampOriginalResetStop(
        originalUid,uint32_t(exactDevice),ordinal,session,epoch,challenge);
  }
  template<class Disarm>
  static bool m105FinishOriginalResetAfterAck(
       uint64_t exactOriginalDevice,uint32_t resetOfferUid,
       bool sameOriginalUidAckAuthenticated,Disarm&& disarm) {
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !s_pWriterChannel || !exactOriginalDevice)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(!healthy() || s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
      return false;
    return m105OriginalResetWriterBarrier().completeAfterVerifiedAck(
        exactOriginalDevice,resetOfferUid,uint32_t(s_cmdUID),
        sameOriginalUidAckAuthenticated,true,
        [&]() {return disarm();});
  }
  // Only the real original backend Reset UID/HRESULT may reopen Writer.
  // Finalize S2's quarantined token cache under this exact same mutex.
  template<class FinishSource>
  static bool m105CompleteOriginalBackendResetAfterReply(
       uint64_t originalDevice,uint32_t backendUid,bool returnedSOK,
       FinishSource&& sourceFinish) {
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !s_pWriterChannel || !originalDevice)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(!healthy() || s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire)) {
      m105OriginalResetWriterBarrier().poison();return false;
    }
    auto& gate=m105OriginalResetWriterBarrier();
    // Read-only UID/phase check MUST precede all irreversible source
    // token cleanup. Failure leaves both Producer STOP and gate sealed.
    if(!gate.canCompleteAfterVerifiedBackendReset(
           originalDevice,backendUid,uint32_t(s_cmdUID),returnedSOK,true) ||
       !sourceFinish() || !s_pWriterChannel->commands ||
       !s_pWriterChannel->commands->m105ClearOriginalResetStop(
            backendUid-1,uint32_t(originalDevice))) {
      gate.poison();return false;
    }
    return gate.completeAfterVerifiedBackendReset(
        originalDevice,backendUid,uint32_t(s_cmdUID),true,true);
  }

#endif

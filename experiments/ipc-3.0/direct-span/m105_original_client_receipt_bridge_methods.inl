// SPDX-License-Identifier: MIT
// Actual Client32 source-cache operations protected by the ORIGINAL
// DeviceBridge writer mutex. Called only AFTER original response loan is
// copied and released; NEVER wait for the Host while holding this mutex.
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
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
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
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
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
      return -1;
    if(!source.lookup(trust,sourceId,kind,token))
      // An issued-but-unconfirmed Create or an already fenced Retire
      // CANNOT be replayed as an old unextended legacy Destroy.
      return source.issuedOrOwned(trust,sourceId,kind) ? -1 : 0;
    return source.beginRetire(trust,sourceId,*token)?1:-1;
  }
  // Called AFTER the old Create command destructor has published the
  // original UID+Hint, but BEFORE waiting for Host Bridge_Response.
  // This is the same M-owned source Receipts table, not a parallel table.
  static bool m105TrackOriginalUnconfirmedCreate(
      ldb_m105_source::Receipts<4096>& source,
      const ldb_m101_callsite::TrustedIdentity& trust,
      uint32_t sourceId,ldb_m100::Kind kind) {
    if(!s_pWriterChannel || !s_pWriterChannel->commands ||
       !sourceId)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
      return false;
    return source.beginUnconfirmedCreate(trust,sourceId,kind);
  }
  // Only the already-matched negative old HRESULT proves no Host resource.
  // Failure to find the exact pending entry is fatal, not legacy success.
  static bool m105ConfirmOriginalNoHostCreate(
      ldb_m105_source::Receipts<4096>& source,
      const ldb_m101_callsite::TrustedIdentity& trust,
      uint32_t sourceId,ldb_m100::Kind kind) {
    if(!s_pWriterChannel || !s_pWriterChannel->commands ||
       !sourceId)return false;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
      return false;
    return source.confirmedNoHostCreate(trust,sourceId,kind,true);
  }
  // Negative only when original source ownership CANNOT safely be
  // resolved. 0=legacy, 1=owned by poisoned/active source session.
  // A poisoned Runtime must NOT turn its cached token into an unextended
  // legacy Destroy just because Runtime::ready() is now false.
  static int m105OriginalSourceIssueOrOwner(
      const ldb_m105_source::Receipts<4096>& source,
      const ldb_m101_callsite::TrustedIdentity& trust,
      uint32_t sourceId,ldb_m100::Kind kind) {
    if(!s_pWriterChannel || !s_pWriterChannel->commands ||
       !sourceId)return -1;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    if(s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))
      return -1;
    return source.issuedOrOwned(trust,sourceId,kind)?1:0;
  }
#endif

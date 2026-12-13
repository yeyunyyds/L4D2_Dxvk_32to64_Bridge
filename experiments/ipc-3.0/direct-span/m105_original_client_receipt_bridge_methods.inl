// SPDX-License-Identifier: MIT
// Actual Client32 source-cache operations protected by the ORIGINAL
// DeviceBridge writer mutex. Called only AFTER original response loan is
// copied and released; NEVER wait for the Host while holding this mutex.
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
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
      return 0; // legacy-only untracked resource, not a fast-path token
    return source.beginRetire(trust,sourceId,*token)?1:-1;
  }
#endif

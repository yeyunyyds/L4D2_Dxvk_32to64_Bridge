// SPDX-License-Identifier: MIT
// Drop-in methods for the ACTUAL original Client DeviceBridge class body.
// M must stage this inside Bridge<BridgeId::Device>, after including
// m105_s2_original_reset_writer_fence.h at namespace/file scope.
// These functions DO NOT install the mandatory low-level Command and
// StateMessage constructor pre-publication admissions by themselves.
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  static ldb_m105_s2_reset_writer::OriginalWriterFence&
  m105S2OriginalResetFence()noexcept {
    static ldb_m105_s2_reset_writer::OriginalWriterFence gate{};
    return gate;
  }
  static bool m105S2RealWriterHealthyLocked(void*) {
    // Called only while this SAME s_pWriterChannel->m_mutex is owned.
    return s_pWriterChannel && s_pWriterChannel->commands &&
           s_pWriterChannel->commands->healthy() && healthy();
  }
  static bool m105S2RealCommandBusyLocked(void*) {
    return !s_pWriterChannel || !s_pWriterChannel->pbCmdInProgress ||
           s_commandOwned ||
           s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire);
  }
  static bool m105S2RealCloseAndFlushLocked(void*) {
    if(!s_pWriterChannel || !s_pWriterChannel->commands ||
       m105S2RealCommandBusyLocked(nullptr))return false;
    // This is the original open StatePacket, NOT a new ordered queue.
    // A pending packet must be fully closed BEFORE the UID frontier
    // is read. This function is called with the existing writer lock.
    closeStatePacketLocked();
    auto& q=s_pWriterChannel->commands;
    return !q->pending() || q->flush();
  }
  static uint64_t m105S2RealNextUidLocked(void*)noexcept {
    return uint64_t(s_cmdUID);
  }
  static uint64_t m105S2RealFrameCounterLocked(void*)noexcept {
    return uint64_t(s_cmdCounter);
  }
  static ldb_m105_s2_reset_writer::OriginalWriterBinding
  m105S2ActualWriterBinding()noexcept {
    ldb_m105_s2_reset_writer::OriginalWriterBinding b{};
    if(!s_pWriterChannel)return b;
    b.actualWriterMutex=&s_pWriterChannel->m_mutex;
    b.actualBridgeContext=s_pWriterChannel;
    b.healthyLocked=&m105S2RealWriterHealthyLocked;
    b.commandInProgressLocked=&m105S2RealCommandBusyLocked;
    b.closeStateAndFlushLocked=&m105S2RealCloseAndFlushLocked;
    b.actualNextUidLocked=&m105S2RealNextUidLocked;
    b.actualCounterLocked=&m105S2RealFrameCounterLocked;
    return b;
  }
  template<size_t N>
  static bool m105S2StartResetSourceStop(
      const ldb_m105::DeviceKey& verifiedCurrentHost,
      const ldb_m101_callsite::TrustedIdentity& verifiedOriginalSource,
      uint32_t originalSourceDevice,
      const ldb_m105_source::Receipts<N>& existingMSourceReceipts,
      uint64_t freshCryptographicNonce) {
    if(s_commandOwned || !s_pWriterChannel ||
       !s_pWriterChannel->commands || !healthy())
      return false;
    // requestStop() takes the genuine existing m_mutex itself. Never
    // call while original Command/StateMessage still holds that mutex.
    return m105S2OriginalResetFence().requestStop(
      m105S2ActualWriterBinding(),
      verifiedCurrentHost,verifiedOriginalSource,originalSourceDevice,
      existingMSourceReceipts,freshCryptographicNonce);
  }

  // M MUST invoke this under the already acquired ORIGINAL Writer mutex
  // from BOTH original Command::Command and StateMessage::StateMessage,
  // BEFORE UID reservation, closeStatePacketLocked, begin_batch or push.
  // false means the caller must fail DEVICELOST with ZERO additional
  // DataQueue/Command queue mutations; silently dropping bytes is wrong.
  static bool m105S2BeforeOriginalConstructorLocked(
      ldb_m105_s2_reset_writer::CommandKind realCommandKind,
      uint32_t actualOriginalDeviceHandle)noexcept {
    if(!s_pWriterChannel ||
       uint64_t(s_cmdUID)>=UINT32_MAX ||
       uint64_t(s_cmdCounter)>=UINT64_MAX)return false;
    return m105S2OriginalResetFence().admitOriginalWriterCommandLocked(
        realCommandKind,actualOriginalDeviceHandle,
        uint32_t(s_cmdUID),uint64_t(s_cmdCounter));
  }

  // Call from actual original 0xfffc Command destructor while SAME
  // m_mutex is still held, AFTER its original enqueue and s_cmdUID++.
  // Does NOT wait on the Host.
  static bool m105S2OriginalResetOfferCommittedLocked(
       uint32_t actualSentUid,uint64_t actualSentOrdinal,
       bool theRealOriginalQueueHeaderCommitted)noexcept {
    return m105S2OriginalResetFence().noteActualResetOfferPublishedLocked(
       actualSentUid,actualSentOrdinal,uint64_t(s_cmdUID),
       theRealOriginalQueueHeaderCommitted);
  }

  // Call under the original Writer mutex after a normal backend Reset/
  // ResetEx Command destructor has advanced the genuine old UID.
  static bool m105S2OriginalBackendResetCommittedLocked(
       uint32_t actualSentUid,uint64_t actualSentOrdinal,
       bool originalBackendHeaderCommitted)noexcept {
    return m105S2OriginalResetFence().noteActualBackendResetPublishedLocked(
       actualSentUid,actualSentOrdinal,uint64_t(s_cmdUID),
       originalBackendHeaderCommitted);
  }
#endif

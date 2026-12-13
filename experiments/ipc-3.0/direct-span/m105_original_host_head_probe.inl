// SPDX-License-Identifier: MIT
// Opt-in original x64 Host DeviceBridge queue-head discriminator.
// The marker is the original UploadPool+StreamWriter FIFO record 0xfffe,
// never a new queue. The ordinary native/generic parser MUST NOT touch it.
#if !defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  // Opt-in diagnostics for the real original queue only. Never peeks at
  // packet data, moves the consumer cursor or takes a second lease.
  // 1=reader present 2=Bridge read ownership 4=M105 current head
  // 8=original PSCS queue healthy.
  static uint32_t m105OriginalHeadState() {
    auto& q=getReaderChannel().commands;
    return (q?1u:0u) |
        (s_readActive.load(std::memory_order_acquire)?2u:0u) |
        (q && q->m105Ready()?4u:0u) |
        (q && q->healthy()?8u:0u);
  }
  static uint16_t m105OriginalHeadOpcode() {
    auto& q=getReaderChannel().commands;
    return q?q->m105CurrentOriginalOpcode():0xffffu;
  }
  static bool m105OriginalHeadReady() {
    auto& q=getReaderChannel().commands;
    return q && s_readActive.load(std::memory_order_acquire) &&
           q->m105Ready();
  }
#endif

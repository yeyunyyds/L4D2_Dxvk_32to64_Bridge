// SPDX-License-Identifier: MIT
// Opt-in original x64 Host DeviceBridge queue-head discriminator.
// The marker is the original UploadPool+StreamWriter FIFO record 0xfffe,
// never a new queue. The ordinary native/generic parser MUST NOT touch it.
#if !defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  static bool m105OriginalHeadReady() {
    auto& q=getReaderChannel().commands;
    return q && s_readActive.load(std::memory_order_acquire) &&
           q->m105Ready();
  }
#endif

// SPDX-License-Identifier: MIT
// Real Host x64 original DeviceBridge::Command reply publisher.
// Publishes success HRESULT followed by exact 64-byte S3 resource receipt
// using the EXISTING Host->Client Bridge_Response FIFO and ORIGINAL UID.
// This is a non-blocking enqueue: the x86 client independently waits for
// the exact response UID and validates session/epoch/ordinal/token before
// enabling the dependent source resource. Never block Host awaiting x86 ACK.
#pragma once
#include "m105_original_lifecycle_reply_wire.h"
#include <cstdint>
namespace ldb_m105_host_reply {
template<class OriginalBridge>
bool publishOriginal(void*,const ldb_m105_host_lifecycle::Receipt& receipt) {
  ldb_m105_lifecycle_wire::Wire wire{};
  if(!ldb_m105_lifecycle_wire::encode(receipt,&wire) ||
     !OriginalBridge::healthy())return false;
  {
    typename OriginalBridge::Command command(
        Commands::Bridge_Response,receipt.originalUid);
    command.send_data(uint32_t(0)); // success HRESULT, existing first word
    command.send_data(uint32_t(sizeof(wire)),&wire); // original data blob
  }
  return OriginalBridge::healthy(); // command destructor published or faulted
}
template<class OriginalBridge>
ldb_m105_host_lifecycle::ReplyLane originalLane() {
  return {nullptr,&publishOriginal<OriginalBridge>};
}
} // namespace ldb_m105_host_reply

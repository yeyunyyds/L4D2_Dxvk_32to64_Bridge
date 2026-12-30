// SPDX-License-Identifier: MIT
#pragma once
#include "hev2.h"
#include <cstdint>
namespace ldb_host {
constexpr uint32_t Version=LDB_ABI_V2;
enum Kind:uint32_t {
  DeviceCreated=LDB_DEVICE_CREATED,DeviceDestroy=LDB_DEVICE_DESTROY,
  BeforePresent=LDB_BEFORE_PRESENT,AfterPresent=LDB_AFTER_PRESENT,
  BeforeReset=LDB_BEFORE_RESET,AfterReset=LDB_AFTER_RESET,
  BeforeDraw=LDB_BEFORE_FIFO_DRAW,AfterDraw=LDB_AFTER_FIFO_DRAW
};
enum Flags:uint32_t { SwapChain=LDB_SWAP_CHAIN,ResetEx=LDB_RESET_EX };
using Event=LDBEventV2;
using Message=LDBMessageV2;
using Api=LDBPluginV2;
using Query=LDBQueryV2;
#ifdef _WIN64
static_assert(sizeof(Event)==72 && sizeof(Message)==64 && sizeof(Api)==72 && sizeof(LDBHostV2)==24,"Host V2 ABI x64");
#endif
}

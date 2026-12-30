// SPDX-License-Identifier: MIT
#include "m129_host.h"
using namespace ldb_host;
#ifdef BUILD_PLUGIN
#ifndef _WIN64
#pragma comment(linker,"/EXPORT:LDBHostExtensionGetApiV1=_LDBHostExtensionGetApiV1@8")
#pragma comment(linker,"/EXPORT:LDBHostExtensionOnMessageV1=_LDBHostExtensionOnMessageV1@4")
#endif
static bool eventSeen;
static void WINAPI observe(const Event* event) {
  eventSeen = event->kind == BeforePresent && event->deviceId == 7;
}
extern "C" __declspec(dllexport) BOOL WINAPI LDBHostExtensionGetApiV1(uint32_t v, Api* out) {
  if (v != Version || !out || out->size != sizeof(Api)) return FALSE;
  out->onEvent = observe;
  return TRUE;
}
extern "C" __declspec(dllexport) void WINAPI LDBHostExtensionOnMessageV1(const Message* m) {
  if (eventSeen && m->channel == 3 && m->bytes == 1 && *static_cast<const char*>(m->data) == 'Z')
    SetLastError(12345);
}
#else
int main() {
  initialize(false, nullptr);
  if (active() || initialized) return 1;
  initialize(true, nullptr);
  if (!messagesActive()) return 2;
  auto device = reinterpret_cast<IDirect3DDevice9*>(static_cast<uintptr_t>(1));
  dispatch(BeforePresent, 7, device, 10);
  SetLastError(0);
  dispatchMessage(7, device, 11, 3, 4, "Z", 1);
  return GetLastError() == 12345 ? 0 : 3;
}
#endif

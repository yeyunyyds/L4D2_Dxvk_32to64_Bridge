// SPDX-License-Identifier: MIT
// x64 loader smoke test: install DLL next to test exe as HostPlugins/Probe.dll,
// with a one-line HostPlugins/plugins.txt containing "Probe.dll 3".
#ifdef BUILD_PLUGIN
#define LDB_BUILD_PLUGIN
#include "host_extension_api.h"
using namespace ldb_host;
static uint64_t frame;
static void WINAPI observe(const Event* e) {
  if (e->kind==DeviceCreated && e->deviceId==7) frame=e->renderFrameId;
}
static void WINAPI receive(const Message* m) {
  if (frame && m->renderFrameId==frame && m->channel==3 && m->bytes==1 &&
      *static_cast<const char*>(m->data)=='Z') SetLastError(12345);
}
extern "C" __declspec(dllexport) BOOL WINAPI LDBHostExtensionGetApiV2(uint32_t v,Api* out) {
  if (v!=Version || !out || out->size<sizeof(Api)) return FALSE;
  *out={sizeof(Api),Version,0xabc123,LDB_CAP_ORDERED,0,LDB_EVENT_BIT(DeviceCreated),
        nullptr,observe,receive,nullptr};
  return TRUE;
}
#else
#include "m129_host.h"
using namespace ldb_host;
int main() {
  initialize(false,nullptr);
  if (initialized || active()) return 1;
  initialize(true,nullptr);
  if (!messagesActive()) return 2;
  auto device=reinterpret_cast<IDirect3DDevice9*>(uintptr_t(1));
  dispatch(DeviceCreated,7,device,10);
  SetLastError(0);
  dispatchMessage(7,device,11,3,4,"Z",1);
  return GetLastError()==12345 ? 0 : 3;
}
#endif

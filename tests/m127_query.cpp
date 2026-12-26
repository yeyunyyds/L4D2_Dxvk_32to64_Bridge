// SPDX-License-Identifier: MIT
#define NOMINMAX
#include <windows.h>
#include "m105_dxvk_uid_v2.h"
#include <cstdio>
int main(){
  using namespace ldb_m105uid;
  static_assert(sizeof(void*)==4 && sizeof(RegistryV2)==52 && sizeof(ReceiverV2)==28);
  auto lib=LoadLibraryW(L".\\d3d9vk_x86.dll");
  if(!lib){printf("LoadLibrary %lu\n",GetLastError());return 1;}
  auto query=reinterpret_cast<QueryV2>(GetProcAddress(lib,"LdbDxvkM105QueryDirectSpanReceiverV2"));
  if(!query || !GetProcAddress(lib,"Direct3DCreate9"))return 2;
  if(!compatible(query(NativeAbi,Fingerprint)))return 3;
  if(query(0,Fingerprint)||query(NativeAbi,0))return 4;
  puts("M127 Win32 receiver V2 query passed");
}

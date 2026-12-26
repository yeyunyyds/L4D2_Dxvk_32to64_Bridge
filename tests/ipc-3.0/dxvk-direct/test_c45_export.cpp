// SPDX-License-Identifier: MIT
// Windows x64 isolated DLL load test; this is NOT an in-game Host driver.
#include <windows.h>
#include <cstdio>
#include "c45_bridge_receiver.h"
using namespace ldb_c45;
static int fail(const char* why) {std::fprintf(stderr,"C45 DLL FAIL: %s\n",why);return 1;}
int wmain(int argc, wchar_t** argv) {
  if(argc!=2) return fail("expected absolute DLL path");
  HMODULE lib=LoadLibraryExW(argv[1],nullptr,
    LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if(!lib){std::fprintf(stderr,"C45 DXVK load error: %lu\n",GetLastError());return 2;}
  auto query=reinterpret_cast<QueryV1>(GetProcAddress(lib,"LdbDxvkQueryBatchV1"));
  if(!query) return fail("missing exported C45 batch query");
  if(query(Abi+1,ProtocolFingerprint)!=nullptr) return fail("must reject wrong ABI");
  if(query(Abi,ProtocolFingerprint^1)!=nullptr) return fail("must reject wire mismatch");
  auto receiver=query(Abi,ProtocolFingerprint);
  if(!compatible(receiver)) return fail("receiver handshake mismatch");
  PerRecordResult result{};
  uint32_t executed=99;
  if(receiver->submit(nullptr,42,nullptr,0,0,&result,1,&executed)!=Status::BadInput ||
     executed!=0)
    return fail("invalid submit not rejected");
  std::puts("C45_LOADED_REAL_DXVK_DLL_EXPORT_PASS");
  FreeLibrary(lib);
  return 0;
}

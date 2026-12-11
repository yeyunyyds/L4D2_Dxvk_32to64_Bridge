// SPDX-License-Identifier: MIT
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <stdexcept>
#include "c62_upload_receiver.h"
int wmain(int argc,wchar_t** argv) {
  try {
    if(argc!=2)throw std::runtime_error("C62 DLL path missing");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!dll)throw std::runtime_error("C62 DXVK DLL did not LoadLibrary");
    auto q3=reinterpret_cast<ldb_c51::QueryV3>(
       GetProcAddress(dll,"LdbDxvkQueryResourceDrawBatchV3"));
    auto q5=reinterpret_cast<ldb_c62::Query>(
       GetProcAddress(dll,"LdbDxvkQueryBufferUploadsV5"));
    if(!q3||!q5||!ldb_c51::compatible(
       q3(ldb_c51::Abi,ldb_c51::Fingerprint))||
       !ldb_c62::compatible(q5(ldb_c62::Abi,ldb_c62::Fingerprint))||
       q3(ldb_c62::Abi,ldb_c62::Fingerprint)!=nullptr||
       q5(ldb_c51::Abi,ldb_c51::Fingerprint)!=nullptr)
      throw std::runtime_error("C62 v3 and v5 export ABI isolation failure");
    std::puts("C62_REAL_DXVK_V3_AND_V5_SEPARATE_EXPORT_ABI_PASS");
    FreeLibrary(dll);return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"C62_EXPORT_FAIL %s\n",e.what());
    return 1;
  }
}

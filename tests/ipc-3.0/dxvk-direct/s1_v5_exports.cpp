// SPDX-License-Identifier: MIT
// S1 actual x64 DXVK capability negotiation: independently retain v3/v4 and add v5.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <stdexcept>
#include "s1_v5_shader_receiver.h"

int wmain(int argc,wchar_t** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
  try {
    if(argc!=2)throw std::runtime_error("C61 exact DLL path required");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!dll) {
      std::fprintf(stderr,"C61_LOAD_ERROR win32=%lu\n",GetLastError());
      throw std::runtime_error("C61 patched DXVK cannot LoadLibrary");
    }
    auto q3=reinterpret_cast<ldb_c51::QueryV3>(
        GetProcAddress(dll,"LdbDxvkQueryResourceDrawBatchV3"));
    auto q4=reinterpret_cast<ldb_c61::QueryV4>(
        GetProcAddress(dll,"LdbDxvkQueryTextureDrawBatchV4"));
    auto q5=reinterpret_cast<ldb_s1v5::QueryV5>(
        GetProcAddress(dll,"LdbDxvkQueryShaderTextureDrawBatchV5"));
    if(!q3 || !q4 || !q5)
      throw std::runtime_error("S1 missing independent v3/v4/v5 DXVK exports");
    if(!ldb_c51::compatible(q3(ldb_c51::Abi,ldb_c51::Fingerprint)))
      throw std::runtime_error("C61 existing v3 ABI damaged");
    if(!ldb_c61::compatible(q4(ldb_c61::Abi,ldb_c61::Fingerprint)))
      throw std::runtime_error("C61 new DXVK texture v4 capability mismatch");
    if(!ldb_s1v5::compatible(q5(ldb_s1v5::Abi,ldb_s1v5::Fingerprint)))
      throw std::runtime_error("S1 v5 shader constants receiver incompatible");
    if(q5(ldb_c51::Abi,ldb_c51::Fingerprint)!=nullptr ||
       q5(ldb_c61::Abi,ldb_c61::Fingerprint)!=nullptr ||
       q5(ldb_s1v5::Abi,ldb_c61::Fingerprint)!=nullptr ||
       q4(ldb_s1v5::Abi,ldb_s1v5::Fingerprint)!=nullptr ||
       q3(ldb_s1v5::Abi,ldb_s1v5::Fingerprint)!=nullptr)
      throw std::runtime_error("S1 v3/v4/v5 ABI capability cross-acceptance");
    std::puts("S1_REAL_DXVK_V3_V4_V5_SEPARATE_EXPORT_ABI_PASS");
    FreeLibrary(dll);
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"C61_EXPORT_TEST_FAILED %s\n",e.what());
    return 1;
  }
}

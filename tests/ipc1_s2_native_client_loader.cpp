// SPDX-License-Identifier: MIT
// Real x86 process loads the actual S2 compiled IPC1 Client32 DLL.
// No D3D9 device creation or game injection is performed.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <cstdlib>

int wmain(int argc, wchar_t** argv) {
  if (argc != 2) {
    std::fprintf(stderr, "IPC1_S2_REAL_X86_CLIENT_DLL_FAIL reason=args\n");
    return 2;
  }
  HMODULE dll = LoadLibraryExW(argv[1], nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if (!dll) {
    std::fprintf(stderr, "IPC1_S2_REAL_X86_CLIENT_DLL_FAIL reason=load winerror=%lu\n",
        static_cast<unsigned long>(GetLastError()));
    return 3;
  }
  FARPROC d3d9 = GetProcAddress(dll, "Direct3DCreate9");
  FARPROC d3d9ex = GetProcAddress(dll, "Direct3DCreate9Ex");
  if (!d3d9 || !d3d9ex) {
    std::fprintf(stderr,
        "IPC1_S2_REAL_X86_CLIENT_DLL_FAIL reason=missing_exports create9=%u create9ex=%u\n",
        d3d9 != nullptr, d3d9ex != nullptr);
    FreeLibrary(dll);
    return 4;
  }
  if (!FreeLibrary(dll)) {
    std::fprintf(stderr, "IPC1_S2_REAL_X86_CLIENT_DLL_FAIL reason=unload winerror=%lu\n",
        static_cast<unsigned long>(GetLastError()));
    return 5;
  }
  std::puts("IPC1_S2_REAL_X86_CLIENT_DLL_LOAD_PASS pe32_loader=1 actual_d3d9_dll=1 "
            "exports_2=1 free_library=1 create_device=0 original_bridge_handshake=0 game_pixels=0");
  return 0;
}

// SPDX-License-Identifier: MIT
// Genuine x86 Client32 D3D9 entry probe: no CreateDevice, no game.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <cstdio>

int wmain(int argc, wchar_t** argv) {
  if (argc != 2 || !argv[1] || !argv[1][0]) return 2;
  HMODULE dll = LoadLibraryExW(argv[1], nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if (!dll) {
    std::fprintf(stderr, "IPC1_S2_ENTRY_FAIL reason=load code=%lu\n",
                 static_cast<unsigned long>(GetLastError()));
    return 3;
  }
  using Create9 = IDirect3D9* (WINAPI*)(UINT);
  const auto create9 = reinterpret_cast<Create9>(GetProcAddress(dll, "Direct3DCreate9"));
  if (!create9) { FreeLibrary(dll); return 4; }
  // Genuine original implementation invokes RemixAttach / InitServer:
  // original Bridge_Syn -> Bridge_Ack -> Bridge_Continue.
  // A non-null pointer alone is NOT proof of a live handshake.
  IDirect3D9* d3d = create9(D3D_SDK_VERSION);
  if (!d3d) { FreeLibrary(dll); return 5; }
  const ULONG refs = d3d->Release();
  if (!FreeLibrary(dll)) return 6;
  std::printf("IPC1_S2_REAL_ENTRY_CALLED real_client32=1 create9_nonnull=1 "
              "release_refs=%lu actual_handshake_proven=0 game_device=0 game=0\n",
              static_cast<unsigned long>(refs));
  return 0;
}

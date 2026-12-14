// SPDX-License-Identifier: MIT
// Real ORIGINAL x86 Client32 DLL -> ORIGINAL x64 Host64 D3D9 resource probe.
// No game, no native shortcut, no IPC reimplementation, no performance claim.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#pragma comment(lib, "user32.lib")
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>

static LRESULT CALLBACK windowProc(HWND h, UINT m, WPARAM w, LPARAM l) {
  return DefWindowProcW(h, m, w, l);
}
static int fail(const char* step, HRESULT hr, int code) {
  std::fprintf(stderr, "IPC1_S2_REAL_D3D9_FAIL stage=%s hr=0x%08lx\n",
               step, static_cast<unsigned long>(hr));
  return code;
}
static void fillBytes(void* dst, unsigned size, uint8_t seed) {
  auto* p = static_cast<uint8_t*>(dst);
  for (unsigned i=0; i<size; ++i)
    p[i] = static_cast<uint8_t>(seed + i*17u);
}

int wmain(int argc, wchar_t** argv) {
  const bool stress = argc==3 && std::wcscmp(argv[2], L"--stress")==0;
  const bool stallBurst = argc==3 && std::wcscmp(argv[2], L"--stall-burst")==0;
  const bool defaultRing = argc==3 && std::wcscmp(argv[2], L"--default-ring")==0;
  const bool defaultUnpaced = argc==3 && std::wcscmp(argv[2], L"--default-unpaced")==0;
  if ((argc != 2 && !(stress || stallBurst || defaultRing || defaultUnpaced)) || !argv[1] || !argv[1][0]) return 2;
  HMODULE dll = LoadLibraryExW(argv[1], nullptr,
      LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
  if (!dll) return fail("LoadLibrary", HRESULT_FROM_WIN32(GetLastError()), 3);
  using Create9 = IDirect3D9* (WINAPI*)(UINT);
  auto create9 = reinterpret_cast<Create9>(GetProcAddress(dll, "Direct3DCreate9"));
  if (!create9) return fail("GetProcAddress", E_FAIL, 4);
  IDirect3D9* d3d = create9(D3D_SDK_VERSION);
  if (!d3d) return fail("Direct3DCreate9", D3DERR_NOTAVAILABLE, 5);
  std::puts("IPC1_S2_REAL_D3D9_BOOTSTRAP_PASS original_x86_entry=1");
  std::fflush(stdout);

  HINSTANCE app = GetModuleHandleW(nullptr);
  WNDCLASSW klass = {};
  klass.lpfnWndProc = windowProc;
  klass.hInstance = app;
  klass.lpszClassName = L"LDB_IPC1_S2_Original_D3D9_Probe";
  if (!RegisterClassW(&klass) && GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)
    return fail("RegisterClassW", HRESULT_FROM_WIN32(GetLastError()), 6);
  HWND wnd = CreateWindowExW(0, klass.lpszClassName,
      L"IPC1 S2 Native Fixture", WS_OVERLAPPEDWINDOW, 0,0,128,128,
      nullptr,nullptr,app,nullptr);
  if (!wnd) return fail("CreateWindowExW", HRESULT_FROM_WIN32(GetLastError()), 7);
  ShowWindow(wnd, SW_SHOWNA);
  D3DPRESENT_PARAMETERS pp = {};
  pp.Windowed = TRUE;
  pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
  pp.BackBufferWidth = 64;
  pp.BackBufferHeight = 64;
  pp.BackBufferFormat = D3DFMT_UNKNOWN;
  pp.hDeviceWindow = wnd;
  pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
  IDirect3DDevice9* dev = nullptr;
  HRESULT hr = d3d->CreateDevice(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, wnd,
          D3DCREATE_SOFTWARE_VERTEXPROCESSING | D3DCREATE_FPU_PRESERVE,
          &pp,&dev);
  if (FAILED(hr) || !dev) return fail("CreateDevice", hr, 8);
  std::puts("IPC1_S2_REAL_D3D9_CREATEDEVICE_PASS real_client32=1 actual_host_device_ack=1");
  std::fflush(stdout);

  IDirect3DVertexBuffer9* vb=nullptr;
  hr=dev->CreateVertexBuffer(48, 0, D3DFVF_XYZ, D3DPOOL_MANAGED, &vb, nullptr);
  if (FAILED(hr) || !vb) return fail("CreateVertexBuffer",hr,9);
  void* ptr=nullptr;
  hr=vb->Lock(0,48,&ptr,0);
  if (FAILED(hr) || !ptr) return fail("VertexBuffer.Lock",hr,10);
  fillBytes(ptr,48,0x21);
  hr=vb->Unlock();
  if (FAILED(hr)) return fail("VertexBuffer.Unlock",hr,11);

  IDirect3DIndexBuffer9* ib=nullptr;
  hr=dev->CreateIndexBuffer(6,0,D3DFMT_INDEX16,D3DPOOL_MANAGED,&ib,nullptr);
  if (FAILED(hr) || !ib) return fail("CreateIndexBuffer",hr,12);
  ptr=nullptr;
  hr=ib->Lock(0,6,&ptr,0);
  if (FAILED(hr) || !ptr) return fail("IndexBuffer.Lock",hr,13);
  fillBytes(ptr,6,0x52);
  hr=ib->Unlock();
  if (FAILED(hr)) return fail("IndexBuffer.Unlock",hr,14);

  IDirect3DTexture9* tex=nullptr;
  hr=dev->CreateTexture(4,4,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&tex,nullptr);
  if (FAILED(hr) || !tex) return fail("CreateTexture",hr,15);
  D3DLOCKED_RECT lr={};
  hr=tex->LockRect(0,&lr,nullptr,0);
  if (FAILED(hr) || !lr.pBits || lr.Pitch < 16)
    return fail("Texture.LockRect",hr,16);
  for(unsigned y=0; y<4; ++y)
    fillBytes(static_cast<uint8_t*>(lr.pBits)+y*lr.Pitch,16,static_cast<uint8_t>(0x31+y));
  hr=tex->UnlockRect(0);
  if (FAILED(hr)) return fail("Texture.UnlockRect",hr,17);

  hr=dev->SetStreamSource(0,vb,0,12);
  if (FAILED(hr)) return fail("SetStreamSource",hr,18);
  hr=dev->SetIndices(ib);
  if (FAILED(hr)) return fail("SetIndices",hr,19);
  hr=dev->SetTexture(0,tex);
  if (FAILED(hr)) return fail("SetTexture",hr,20);
  // A final synchronous Create* reply orders preceding asynchronous
  // Lock/Unlock/Set calls in the SAME original FIFO. It is not a Host
  // byte readback: do not claim independent backend payload equivalence.
  IDirect3DVertexBuffer9* fence=nullptr;
  hr=dev->CreateVertexBuffer(16,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&fence,nullptr);
  if (FAILED(hr) || !fence) return fail("CreateVertexBuffer_FIFOFence",hr,21);
  std::puts("IPC1_S2_REAL_D3D9_RESOURCES_ACK_PASS "
            "real_client32=1 host_create_replies=1 vb_lock_unlock=1 "
            "ib_lock_unlock=1 texture_lockrect_unlockrect=1 "
            "stream_indices_texture=1 original_fifo_create_fence=1 "
            "host_payload_byte_equivalence=0 game_pixels=0 player_ready=0");
  std::fflush(stdout);

  if (stress) {
    // 12 x 256 KiB writes into a 1 MiB laboratory data ring. Each genuine
    // CreateVertexBuffer RPC waits for its original Host HRESULT, so no
    // unchecked back-to-back overwrite is reinterpreted as correct.
    constexpr UINT size = 256u * 1024u;
    constexpr unsigned repeats = 12;
    IDirect3DVertexBuffer9* upload = nullptr;
    hr = dev->CreateVertexBuffer(size,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&upload,nullptr);
    if (FAILED(hr) || !upload) return fail("Stress.CreateVertexBuffer",hr,22);
    for (unsigned run=0;run<repeats;++run) {
      void* bytes = nullptr;
      hr = upload->Lock(0,size,&bytes,0);
      if (FAILED(hr) || !bytes) return fail("Stress.VertexBuffer.Lock",hr,23);
      fillBytes(bytes,size,static_cast<uint8_t>(0x60+run));
      hr = upload->Unlock();
      if (FAILED(hr)) return fail("Stress.VertexBuffer.Unlock",hr,24);
      IDirect3DVertexBuffer9* ordered = nullptr;
      hr = dev->CreateVertexBuffer(16,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&ordered,nullptr);
      if (FAILED(hr) || !ordered) return fail("Stress.HostCreateAckFence",hr,25);
      ordered->Release();
    }
    upload->Release();
    std::puts("IPC1_S2_REAL_D3D9_STRESS_WRITES_PASS "
              "rounds=12 buffer_bytes=262144 true_host_create_fences=12 "
              "host_cursor_wrap_not_yet_proven_by_client=1 game=0");
    std::fflush(stdout);
  }

  if (stallBurst) {
    // LAB negative: deliberately omit sequential Create replies, so the
    // original producer really runs into a stopped Host reader.
    // No special IPC calls: only original x86 D3D9 COM Lock/Unlock.
    constexpr UINT size = 256u * 1024u;
    constexpr unsigned attempts = 12;
    IDirect3DVertexBuffer9* upload = nullptr;
    hr=dev->CreateVertexBuffer(size,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&upload,nullptr);
    if (FAILED(hr) || !upload) return fail("Burst.CreateVB",hr,26);
    std::puts("IPC1_S2_LAB_CLIENT_BURST_BEGIN rounds=12 bytes_each=262144");
    std::fflush(stdout);
    for (unsigned run=0;run<attempts;++run) {
      void* ptr=nullptr;
      hr=upload->Lock(0,size,&ptr,0);
      if (FAILED(hr) || !ptr) return fail("Burst.Lock",hr,27);
      fillBytes(ptr,size,static_cast<uint8_t>(0x60+run));
      hr=upload->Unlock();
      if (FAILED(hr)) return fail("Burst.Unlock",hr,28);
      std::printf("IPC1_S2_LAB_CLIENT_BURST_UNLCK index=%u\n",run);
      std::fflush(stdout);
    }
    // This final Create response is deliberately NOT assumed to succeed.
    // The external Python watchdog classifies a timeout separately.
    IDirect3DVertexBuffer9* fence=nullptr;
    hr=dev->CreateVertexBuffer(16,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&fence,nullptr);
    if (FAILED(hr) || !fence) return fail("Burst.FinalHostReply",hr,29);
    fence->Release();
    upload->Release();
    std::puts("IPC1_S2_LAB_CLIENT_BURST_FINAL_ACK_RECEIVED");
    std::fflush(stdout);
  }

  if (defaultRing) {
    // NVIDIA original default 96MiB Client channel (minus queue overhead):
    // 27 * 8MiB sequential original D3D9 VB uploads exceed two full
    // default channel spans, and every upload has an actual Host HRESULT
    // response fence. No altered ring size, retry count, or timeout.
    constexpr UINT size = 8u * 1024u * 1024u;
    constexpr unsigned repeats = 27;
    IDirect3DVertexBuffer9* upload = nullptr;
    hr=dev->CreateVertexBuffer(size,0,D3DFVF_XYZ,D3DPOOL_MANAGED,
                               &upload,nullptr);
    if (FAILED(hr) || !upload) return fail("DefaultRing.CreateVB",hr,30);
    for (unsigned run=0;run<repeats;++run) {
      void* bytes = nullptr;
      hr=upload->Lock(0,size,&bytes,0);
      if (FAILED(hr) || !bytes) return fail("DefaultRing.Lock",hr,31);
      fillBytes(bytes,size,static_cast<uint8_t>(0x80+run));
      hr=upload->Unlock();
      if (FAILED(hr)) return fail("DefaultRing.Unlock",hr,32);
      IDirect3DVertexBuffer9* ordered = nullptr;
      hr=dev->CreateVertexBuffer(16,0,D3DFVF_XYZ,D3DPOOL_MANAGED,
                                 &ordered,nullptr);
      if (FAILED(hr) || !ordered) return fail("DefaultRing.HostFence",hr,33);
      ordered->Release();
    }
    upload->Release();
    std::puts("IPC1_S2_REAL_D3D9_DEFAULT_RING_WRITES_PASS "
              "original_default_channel=1 rounds=27 bytes_each=8388608 "
              "real_original_host_create_replies=27 game=0 fps=0");
    std::fflush(stdout);
  }

  if (defaultUnpaced) {
    // Test the ORIGINAL 96MiB client queue under deliberately UNPACED
    // consecutive original D3D9 Upload command publication. Do NOT add a
    // Host ACK inside this loop: it would conceal the original wrap credit
    // circular wait observed in S3's source-exact minimal oracle.
    // The only Host Create/UID reply comes AFTER all 27 Unlock calls.
    constexpr UINT size = 8u * 1024u * 1024u;
    constexpr unsigned rounds = 27;
    IDirect3DVertexBuffer9* upload = nullptr;
    hr = dev->CreateVertexBuffer(size,0,D3DFVF_XYZ,D3DPOOL_MANAGED,
                                 &upload,nullptr);
    if (FAILED(hr) || !upload) return fail("DefaultUnpaced.CreateVB",hr,34);
    std::puts("IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_BEGIN "
              "rounds=27 bytes_each=8388608 no_internal_host_ack_fence=1");
    std::fflush(stdout);
    for(unsigned run=0;run<rounds;++run) {
      void* bytes = nullptr;
      hr=upload->Lock(0,size,&bytes,0);
      if (FAILED(hr) || !bytes) return fail("DefaultUnpaced.Lock",hr,35);
      fillBytes(bytes,size,static_cast<uint8_t>(0x80+run));
      std::printf("IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_UNLOCK_BEGIN index=%u tick_ms=%llu\n",
                  run,static_cast<unsigned long long>(GetTickCount64()));
      std::fflush(stdout);
      hr=upload->Unlock();
      if (FAILED(hr)) return fail("DefaultUnpaced.Unlock",hr,36);
      std::printf("IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_UNLOCK index=%u tick_ms=%llu\n",
                  run,static_cast<unsigned long long>(GetTickCount64()));
      std::fflush(stdout);
    }
    IDirect3DVertexBuffer9* finalAck = nullptr;
    hr=dev->CreateVertexBuffer(16,0,D3DFVF_XYZ,D3DPOOL_MANAGED,
                               &finalAck,nullptr);
    if (FAILED(hr) || !finalAck)
      return fail("DefaultUnpaced.OnlyFinalHostReply",hr,37);
    finalAck->Release();
    upload->Release();
    std::puts("IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_END "
              "rounds=27 only_final_host_create_reply=1 "
              "client_upload_success_not_host_byte_parity=1 game=0");
    std::fflush(stdout);
  }

  // Release in reverse order; avoid asserting Host COM credit on client-only
  // HRESULTs. The matching Host queue trace remains separately required.
  fence->Release();
  tex->Release();
  ib->Release();
  vb->Release();
  dev->Release();
  d3d->Release();
  DestroyWindow(wnd);
  FreeLibrary(dll);
  std::puts("IPC1_S2_REAL_D3D9_CLIENT_RELEASE_PASS no_game=1 no_fps=1");
  return 0;
}

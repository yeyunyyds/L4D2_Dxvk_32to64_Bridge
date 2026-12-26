// SPDX-License-Identifier: MIT
// C47: live DXVK x64 D3D9 device equivalence, on a software Vulkan ICD.
// No L4D2 engine, no Host IPC process, no frame-rate predictions.
// ABI v1 ONLY, same DLL+device for COM and batched states.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include "c45_bridge_receiver.h"
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#include <chrono>
#include <cwchar>
#include <utility>
#include <stdexcept>

using namespace ldb_c45;
using Clock=std::chrono::steady_clock;

static LONG WINAPI c47ExceptionObserver(PEXCEPTION_POINTERS p) {
  if (!p || !p->ExceptionRecord || p->ExceptionRecord->ExceptionCode != EXCEPTION_ACCESS_VIOLATION)
    return EXCEPTION_CONTINUE_SEARCH;
  static volatile LONG once=0;
  if (InterlockedExchange(&once,1))
    return EXCEPTION_CONTINUE_SEARCH;
  const auto* ex=p->ExceptionRecord;
  const auto address=reinterpret_cast<uintptr_t>(ex->ExceptionAddress);
  HMODULE module=nullptr;
  char path[1024]{"<unknown>"};
  if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                         GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                         reinterpret_cast<LPCSTR>(ex->ExceptionAddress),&module))
    GetModuleFileNameA(module,path,sizeof(path));
  const auto base=reinterpret_cast<uintptr_t>(module);
  const auto operation=ex->NumberParameters>=1?ex->ExceptionInformation[0]:static_cast<ULONG_PTR>(-1);
  const auto target=ex->NumberParameters>=2?ex->ExceptionInformation[1]:0;
  std::printf("C47_VEH_FIRST_CHANCE_AV module=%s code=0x%08lX offset=0x%llX access=%llu target=0x%llX\n",
    path,static_cast<unsigned long>(ex->ExceptionCode),
    static_cast<unsigned long long>(module?address-base:address),
    static_cast<unsigned long long>(operation),
    static_cast<unsigned long long>(target));
  // RIP=0 (execute-through-null) has no owner module; the first saved
  // return address on the faulting thread's stack identifies its caller.
#if defined(_M_X64) || defined(__x86_64__)
  if (p->ContextRecord) {
    const uintptr_t sp=static_cast<uintptr_t>(p->ContextRecord->Rsp);
    MEMORY_BASIC_INFORMATION memory{};
    if (sp && VirtualQuery(reinterpret_cast<LPCVOID>(sp),&memory,sizeof(memory))==sizeof(memory)
        && memory.State==MEM_COMMIT
        && !(memory.Protect & (PAGE_NOACCESS|PAGE_GUARD))) {
      for (unsigned index=0;index<4;++index) {
        const uintptr_t where=sp+index*sizeof(uintptr_t);
        const uintptr_t regionEnd=reinterpret_cast<uintptr_t>(memory.BaseAddress)+memory.RegionSize;
        if (where>regionEnd || regionEnd-where<sizeof(uintptr_t))break;
        uintptr_t addr=0;
        std::memcpy(&addr,reinterpret_cast<const void*>(where),sizeof(addr));
        HMODULE caller=nullptr;
        char owner[1024]{"<unknown>"};
        if(GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                              GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                              reinterpret_cast<LPCSTR>(addr),&caller))
          GetModuleFileNameA(caller,owner,sizeof(owner));
        std::printf("C47_AV_CALLER_STACK_SLOT=%u module=%s offset=0x%llX return=0x%llX\n",
          index,owner,static_cast<unsigned long long>(
            caller?addr-reinterpret_cast<uintptr_t>(caller):addr),
          static_cast<unsigned long long>(addr));
      }
    }
  }
#endif
  std::fflush(stdout);
  return EXCEPTION_CONTINUE_SEARCH; // diagnostic only: do not mask any fault
}

static void check(bool ok,const char* what) {
  if(!ok)throw std::runtime_error(what);
}
static void expect(HRESULT hr,const char* what) {
  if(FAILED(hr)) {
    std::fprintf(stderr,"C47 failed HRESULT at %s: 0x%08lx\n",what,
                 static_cast<unsigned long>(hr));
    throw std::runtime_error(what);
  }
}
static void add(std::vector<uint8_t>& bytes,uint16_t opcode,uint32_t uid,
                uint32_t object,std::initializer_list<uint32_t> data) {
  Record h{opcode,NativeLane,uid,object,static_cast<uint32_t>(data.size()*4)};
  const auto* p=reinterpret_cast<const uint8_t*>(&h);
  bytes.insert(bytes.end(),p,p+sizeof(h));
  for(uint32_t word:data) {
    p=reinterpret_cast<const uint8_t*>(&word);
    bytes.insert(bytes.end(),p,p+4);
  }
}
struct State {
  DWORD zwrite=0,blend=0,addressU=0,addressV=0;
  bool operator==(const State& o)const {
    return zwrite==o.zwrite && blend==o.blend &&
           addressU==o.addressU && addressV==o.addressV;
  }
};
static State read(IDirect3DDevice9* d) {
  State s;
  expect(d->GetRenderState(D3DRS_ZWRITEENABLE,&s.zwrite),"Get ZWrite");
  expect(d->GetRenderState(D3DRS_ALPHABLENDENABLE,&s.blend),"Get Blend");
  expect(d->GetSamplerState(0,D3DSAMP_ADDRESSU,&s.addressU),"Get AddressU");
  expect(d->GetSamplerState(0,D3DSAMP_ADDRESSV,&s.addressV),"Get AddressV");
  return s;
}
static void set(IDirect3DDevice9* d,const State& s) {
  expect(d->SetRenderState(D3DRS_ZWRITEENABLE,s.zwrite),"Set ZWrite");
  expect(d->SetRenderState(D3DRS_ALPHABLENDENABLE,s.blend),"Set Blend");
  expect(d->SetSamplerState(0,D3DSAMP_ADDRESSU,s.addressU),"Set AddressU");
  expect(d->SetSamplerState(0,D3DSAMP_ADDRESSV,s.addressV),"Set AddressV");
}
static void execute(const ReceiverV1* r,IDirect3DDevice9* d,
                    const std::vector<uint8_t>& raw,
                    uint32_t deviceId,uint32_t count) {
  std::array<PerRecordResult,8> result{};
  uint32_t complete=UINT32_MAX;
  const auto status=r->submit(d,deviceId,raw.data(),
    static_cast<uint32_t>(raw.size()),count,
    result.data(),static_cast<uint32_t>(result.size()),&complete);
  if(status!=Status::Ok||complete!=count) {
    std::fprintf(stderr,"C47 receiver status=%u complete=%u expected=%u\n",
                 static_cast<uint32_t>(status),complete,count);
    throw std::runtime_error("real DXVK batch not accepted");
  }
  const std::array<uint32_t,4> uids{UINT32_MAX-1u,UINT32_MAX,0u,1u};
  for(uint32_t i=0;i<count;++i) {
    check(result[i].uid==uids[i],"UID zero/wrap and submission order");
    expect(static_cast<HRESULT>(result[i].hresult),"batch per-record HRESULT");
  }
}
static void exercise(HMODULE dll,bool multithreaded) {
  std::printf("C47_DEVICE_MODE multithreaded=%u\n",multithreaded?1u:0u);
  std::puts("C47_STAGE_ABI_BEGIN");
  auto query=reinterpret_cast<QueryV1>(GetProcAddress(dll,"LdbDxvkQueryBatchV1"));
  check(query!=nullptr,"DXVK C45 v1 export");
  check(query(Abi+1,ProtocolFingerprint)==nullptr,"bad ABI rejected");
  check(query(Abi,ProtocolFingerprint^1)==nullptr,"bad fingerprint rejected");
  const auto* r=query(Abi,ProtocolFingerprint);
  check(compatible(r),"receiver ABI v1 exact contract");
  std::puts("C47_STAGE_ABI_PASS");
  auto create=reinterpret_cast<IDirect3D9* (WINAPI*)(UINT)>(
    GetProcAddress(dll,"Direct3DCreate9"));
  check(create!=nullptr,"DXVK Direct3DCreate9 export");

  // Window is local to this runner process; no system D3D9 DLL is loaded.
  HWND window=CreateWindowExW(0,L"STATIC",L"C47 DXVK software ICD",
        WS_OVERLAPPEDWINDOW,0,0,128,128,nullptr,nullptr,
        GetModuleHandleW(nullptr),nullptr);
  check(window!=nullptr,"Win32 test window creation");
  std::puts("C47_STAGE_WINDOW_PASS");
  IDirect3D9* d3d=create(D3D_SDK_VERSION);
  check(d3d!=nullptr,"DXVK D3D9 frontend initialized on software ICD");
  std::puts("C47_STAGE_D3D9_FRONTEND_PASS");
  D3DPRESENT_PARAMETERS pp{};
  pp.Windowed=TRUE;
  pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
  pp.BackBufferFormat=D3DFMT_A8R8G8B8;
  pp.BackBufferWidth=128;
  pp.BackBufferHeight=128;
  pp.hDeviceWindow=window;
  pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
  IDirect3DDevice9* d=nullptr;
  HRESULT createHr=d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,
        window,D3DCREATE_SOFTWARE_VERTEXPROCESSING |
          (multithreaded?D3DCREATE_MULTITHREADED:0),&pp,&d);
  if(FAILED(createHr)) {
    std::fprintf(stderr,"C47 CreateDevice failure hr=0x%08lx\n",
             static_cast<unsigned long>(createHr));
    throw std::runtime_error("software Vulkan DXVK D3D9 device unavailable");
  }
  std::puts("C47_REAL_DXVK_DEVICE_CREATED");
  const State initial=read(d);
  State expected=initial;
  expected.zwrite=initial.zwrite?FALSE:TRUE;
  expected.blend=initial.blend?FALSE:TRUE;
  expected.addressU=initial.addressU==D3DTADDRESS_CLAMP?
       D3DTADDRESS_WRAP:D3DTADDRESS_CLAMP;
  expected.addressV=initial.addressV==D3DTADDRESS_CLAMP?
       D3DTADDRESS_WRAP:D3DTADDRESS_CLAMP;
  set(d,expected);
  const State control=read(d);
  check(control==expected,"baseline COM setters readback");
  set(d,initial);
  check(read(d)==initial,"baseline restore");

  constexpr uint32_t DeviceId=42;
  std::vector<uint8_t> bytes;
  add(bytes,SetRenderState,UINT32_MAX-1u,DeviceId,
      {static_cast<uint32_t>(D3DRS_ZWRITEENABLE),expected.zwrite});
  add(bytes,SetRenderState,UINT32_MAX,DeviceId,
      {static_cast<uint32_t>(D3DRS_ALPHABLENDENABLE),expected.blend});
  add(bytes,SetSamplerState,0u,DeviceId,
      {0u,static_cast<uint32_t>(D3DSAMP_ADDRESSU),expected.addressU});
  add(bytes,SetSamplerState,1u,DeviceId,
      {0u,static_cast<uint32_t>(D3DSAMP_ADDRESSV),expected.addressV});

  std::puts("C47_STAGE_NEGATIVE_PREFLIGHT_BEGIN");
  // Zero-side-effect preflight: a malformed suffix must not modify prefix.
  auto invalid=bytes;
  add(invalid,130,3u,DeviceId,{4,0,0,0,0,0});
  std::array<PerRecordResult,8> results{};
  uint32_t completed=UINT32_MAX;
  auto status=r->submit(d,DeviceId,invalid.data(),
       static_cast<uint32_t>(invalid.size()),5,
       results.data(),static_cast<uint32_t>(results.size()),&completed);
  check(status==Status::Unsupported && completed==0,
        "unsupported Draw suffix rejected before any mutation");
  check(read(d)==initial,"invalid suffix state unchanged");

  invalid=bytes;
  invalid.pop_back();
  completed=UINT32_MAX;
  status=r->submit(d,DeviceId,invalid.data(),
       static_cast<uint32_t>(invalid.size()),4,
       results.data(),static_cast<uint32_t>(results.size()),&completed);
  check(status==Status::Unsupported && completed==0,
        "truncated payload rejected before mutation");
  check(read(d)==initial,"truncation state unchanged");

  invalid=bytes;
  Record wrong{};
  std::memcpy(&wrong,invalid.data()+sizeof(Record)+8,sizeof(wrong));
  wrong.object=DeviceId+1;
  std::memcpy(invalid.data()+sizeof(Record)+8,&wrong,sizeof(wrong));
  completed=UINT32_MAX;
  status=r->submit(d,DeviceId,invalid.data(),
       static_cast<uint32_t>(invalid.size()),4,
       results.data(),static_cast<uint32_t>(results.size()),&completed);
  check(status==Status::Unsupported && completed==0,
        "foreign object id rejected before mutation");
  check(read(d)==initial,"foreign object state unchanged");

  std::puts("C47_STAGE_NATIVE_BATCH_BEGIN");
  execute(r,d,bytes,DeviceId,4);
  check(read(d)==control,"real DXVK COM vs raw batch state equivalence");
  std::puts("C47_REAL_DEVICE_STATE_PARITY_PASS uids=MAX-1,MAX,0,1 records=4");
  set(d,initial);

  // A CPU-only microbenchmark, NOT frame time or a prediction for LDB:
  // same state changes and same DXVK DLL in both arms, repeated in one process.
  constexpr int Groups=1600;
  for(int i=0;i<40;i++) {set(d,expected);execute(r,d,bytes,DeviceId,4);}
  auto start=Clock::now();
  for(int i=0;i<Groups;i++) set(d,expected);
  const auto mid=Clock::now();
  for(int i=0;i<Groups;i++) execute(r,d,bytes,DeviceId,4);
  const auto end=Clock::now();
  auto baseline=std::chrono::duration_cast<std::chrono::microseconds>(mid-start).count();
  auto batch=std::chrono::duration_cast<std::chrono::microseconds>(end-mid).count();
  std::printf("C47_SAME_DLL_MICROBENCH_ONLY multithreaded=%u groups=%d calls=%d baseline_us=%lld batch_us=%lld\n",
              multithreaded?1u:0u,
              Groups,Groups*4,static_cast<long long>(baseline),static_cast<long long>(batch));
  d->Release();
  d3d->Release();
  DestroyWindow(window);
}
int wmain(int argc,wchar_t** argv) {
  SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
  setvbuf(stdout,nullptr,_IONBF,0);
  setvbuf(stderr,nullptr,_IONBF,0);
  AddVectoredExceptionHandler(1,&c47ExceptionObserver);
  std::puts("C47_PROCESS_ENTRY");
  try {
    check(argc==2 || (argc==3 && std::wcscmp(argv[2],L"--mt")==0),
          "usage: c47_device <full path of modified d3d9.dll> [--mt]");
    HMODULE dll=LoadLibraryExW(argv[1],nullptr,
         LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!dll) {
      std::fprintf(stderr,"C47 DLL load error=%lu\n",GetLastError());
      return 2;
    }
    std::puts("C47_DLL_LOADED");
    exercise(dll,argc==3);
    FreeLibrary(dll);
    std::puts("C47_REAL_DXVK_STATE_TEST_PASS");
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"C47_REAL_DXVK_STATE_TEST_FAIL: %s\n",e.what());
    return 1;
  }
}

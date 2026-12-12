// SPDX-License-Identifier: MIT
// Windows real TWO-PROCESS shared memory + Interlocked publish/borrow/complete.
// Process pair uses a synthetic receiver for structural proof, NOT real DXVK.
// Neither the M90 game binary nor the existing PSCS queue is modified.
#define main m100_preserved_fixture_main
#include "m100_fixture.cpp"
#undef main
#include "m105_win32_shared_state.h"
#include <Windows.h>
#include <cwchar>
#include <cstdio>
#include <cstdint>
#include <cstring>
using namespace ldb_m105;
struct Mapped {
  SlotDescriptor slot{};
  volatile LONG completedCount=0;
  uint32_t reserved=0;
  uint8_t originalPscsBytes[4096]{};
};
constexpr uint64_t Source=ldb_m105::CanonicalM100V1Fingerprint;
struct Child {
  Mapped* mapped=nullptr;
  unsigned submits=0;
};
Delivery consume(void* context,const DeviceKey& dev,const uint8_t* bytes,
                 uint32_t size,const BlockHeader& trusted,const ResourceApi&) {
  auto& c=*static_cast<Child*>(context);
  if(dev.hostDeviceId!=0xaabbccdd || bytes!=c.mapped->originalPscsBytes ||
     size!=304)return Delivery::PreflightRejectedNoEffects;
  ldb_m100::DecodedBatch result{};
  auto status=ldb_m100::decodeOnce(bytes,size,trusted,result);
  if(status!=Delivery::Accepted || result.count!=6)
    return Delivery::PreflightRejectedNoEffects;
  ++c.submits;
  return Delivery::Accepted;
}
void complete(void* context,const OriginalPscsGrant&,Delivery r) {
  auto& c=*static_cast<Child*>(context);
  if(r==Delivery::Accepted)
    InterlockedIncrement(&c.mapped->completedCount);
}
int child(const wchar_t* name) {
  HANDLE file=OpenFileMappingW(FILE_MAP_ALL_ACCESS,FALSE,name);
  if(!file)return 11;
  auto* m=static_cast<Mapped*>(MapViewOfFile(file,FILE_MAP_ALL_ACCESS,0,0,sizeof(Mapped)));
  if(!m){CloseHandle(file);return 12;}
  BlockHeader h{};std::memcpy(&h,m->originalPscsBytes,sizeof(h));
  DeviceKey device{h.sessionNonce,h.streamId,h.deviceEpoch,0xaabbccdd};
  OriginalPscsGrant grant{};
  grant.device=device;grant.slotIndex=11;grant.leaseGeneration=23;
  grant.offset=0;grant.capacity=4096;grant.leaseId=h.leaseId;
  grant.blockSequence=h.blockSequence;grant.firstSequence=h.firstSequence;
  grant.recordCount=h.recordCount;grant.committedBytes=304;
  OriginalQueueHead head{};head.device=device;head.nextSequence=h.firstSequence;
  head.nextBlockSequence=h.blockSequence;
  head.previousControlCompleted=true;head.isHeadOfOrderedQueue=true;
  Negotiated n{};n.wireAbi=ldb_m100::Abi;
  n.clientCaps=n.hostCaps=n.receiverCaps=FullV1Capabilities;
  n.sourceFingerprint=Source;
  n.clientReady=n.hostReady=n.receiverReady=true;
  Child c{m,0};Receiver receiver{&c,consume,ResourceApi{}};
  OriginalCompletion done{&c,complete};
  LONG oldAcks=InterlockedCompareExchange(&m->completedCount,0,0);
  const auto result=deliverHead(m->originalPscsBytes,4096,m->slot,grant,
      head,n,Source,receiver,done,Win32SharedSlotOps::acquire,Win32SharedSlotOps::cas);
  const bool first=oldAcks==0;
  const bool ok=first
    ? result==Delivery::Accepted && c.submits==1 &&
      Win32SharedSlotOps::acquire(m->slot)==SlotState::Completed &&
      InterlockedCompareExchange(&m->completedCount,0,0)==1
    : result==Delivery::StaleLease && c.submits==0 &&
      InterlockedCompareExchange(&m->completedCount,0,0)==1;
  UnmapViewOfFile(m);CloseHandle(file);
  return ok?0:13;
}
int invokeChild(const wchar_t* exe,const wchar_t* name) {
  wchar_t cmdLine[1100]{};
  if(swprintf_s(cmdLine,1100,L"\"%ls\" --child \"%ls\"",exe,name)<0)
    return 21;
  STARTUPINFOW si{};si.cb=sizeof(si);
  PROCESS_INFORMATION pi{};
  if(!CreateProcessW(exe,cmdLine,nullptr,nullptr,FALSE,0,nullptr,nullptr,&si,&pi))
    return 22;
  const DWORD wait=WaitForSingleObject(pi.hProcess,20000);
  DWORD code=0;GetExitCodeProcess(pi.hProcess,&code);
  CloseHandle(pi.hThread);CloseHandle(pi.hProcess);
  return wait==WAIT_OBJECT_0?int(code):23;
}
int wmain(int argc,wchar_t**argv) {
  if(argc==3 && std::wcscmp(argv[1],L"--child")==0)return child(argv[2]);
  const bool crossArchPeer=argc==3 && std::wcscmp(argv[1],L"--peer")==0;
  if(argc!=1 && !crossArchPeer)return 2;
  const auto v=make();
  wchar_t name[128]{};
  if(swprintf_s(name,128,L"Local\\LDB_M105_Lease_%lu_%lu",
       GetCurrentProcessId(),GetTickCount())<0)return 3;
  HANDLE file=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,
                  0,DWORD(sizeof(Mapped)),name);
  if(!file || GetLastError()==ERROR_ALREADY_EXISTS)return 4;
  auto* m=static_cast<Mapped*>(MapViewOfFile(file,FILE_MAP_ALL_ACCESS,0,0,sizeof(Mapped)));
  if(!m){CloseHandle(file);return 5;}
  std::memset(m,0,sizeof(Mapped));
  std::memcpy(m->originalPscsBytes,v.data(),v.size());
  m->slot.offset=0;m->slot.capacityBytes=4096;m->slot.committedBytes=304;
  m->slot.leaseGeneration=23;m->slot.ownerBlockSequence=42;
  // The parent is a stand-in for existing S2 PSCS producer. The release
  // publish and child acquire use true Windows cross-process Interlocked.
  InterlockedExchange(reinterpret_cast<volatile LONG*>(&m->slot.state),
                      LONG(uint32_t(SlotState::Published)));
  wchar_t exe[1000]{};
  if(!GetModuleFileNameW(nullptr,exe,1000)){
    UnmapViewOfFile(m);CloseHandle(file);return 6;
  }
  const wchar_t* consumerExe=crossArchPeer?argv[2]:exe;
  int first=invokeChild(consumerExe,name);
  int second=first==0?invokeChild(consumerExe,name):100;
  const LONG count=InterlockedCompareExchange(&m->completedCount,0,0);
  const bool ok=first==0 && second==0 && count==1 &&
    Win32SharedSlotOps::acquire(m->slot)==SlotState::Completed;
  UnmapViewOfFile(m);CloseHandle(file);
  if(ok)std::puts("M105_REAL_WINDOWS_TWO_PROCESS_SHARED_LEASE_PASS"
                  " publish=1 consume=1 complete=1 duplicate=0");
  else std::printf("M105_IPC_FAIL first=%d second=%d ack=%ld\n",first,second,long(count));
  return ok?0:7;
}

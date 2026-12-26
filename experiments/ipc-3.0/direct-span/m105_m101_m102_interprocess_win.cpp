// SPDX-License-Identifier: MIT
// Actual Windows x86->x64 or x64->x86 FileMapping:
// S2 Writer produces the bytes, M105 Host seam consumes them once.
// Source allocator and DXVK are MOCKS, NOT original PSCS nor real rendering.
#ifdef _MSC_VER
#pragma warning(push)
// M100 main() is valid as an entry point but warns when renamed as a helper.
#pragma warning(disable:4715)
#endif
#define main m100_preserved_main
#include "m100_fixture.cpp"
#undef main
#ifdef _MSC_VER
#pragma warning(pop)
#endif
#include "m101_m105_client_seam.h"
#include "m105_win32_shared_state.h"
#include <Windows.h>
#include <cwchar>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <array>
#if defined(_WIN64)
#include "m105_m102_registry_adapter.h"
#endif
using namespace ldb_m100;
using namespace ldb_m101;
using namespace ldb_m105;
struct Shared {
  alignas(8) SlotDescriptor slot{};
  volatile LONG completed=0;
  volatile LONG wake=0;
  volatile LONG refund=0;
  uint32_t reserved=0;
  uint8_t bytes[4096]{};
};
constexpr uint64_t N=0xa1a2a3a4a5a6a7a8ULL;
constexpr uint64_t Source=CanonicalM100V1Fingerprint;
DeviceKey dev(){return DeviceKey{N,1,2,0xaabbccddULL};}
OriginalPscsGrant original(){
  OriginalPscsGrant g{};g.device=dev();g.slotIndex=11;g.leaseGeneration=23;
  g.offset=0;g.capacity=4096;g.leaseId=0x1122334455667788ULL;
  g.blockSequence=42;g.firstSequence=1000;g.recordCount=6;return g;
}
OriginalQueueHead head(){
  OriginalQueueHead q{};q.device=dev();q.nextSequence=1000;
  q.nextBlockSequence=42;q.isHeadOfOrderedQueue=true;
  q.previousControlCompleted=true;return q;
}
Negotiated negotiated(){
  Negotiated n{};n.wireAbi=Abi;n.sourceFingerprint=Source;
  n.clientCaps=n.hostCaps=n.receiverCaps=FullV1Capabilities;
  n.clientReady=n.hostReady=n.receiverReady=true;return n;
}
struct OriginalCtx {Shared* m;bool locked=true;uint32_t uidOracleCalls=0;};
bool lockHeld(void* p){return static_cast<OriginalCtx*>(p)->locked;}
bool uidOracle(void* p,const DeviceKey& d,uint64_t ordinal,uint32_t uid){
  auto& c=*static_cast<OriginalCtx*>(p);++c.uidOracleCalls;
  return sameDevice(d,dev()) && ordinal>=1000 && ordinal<1006 &&
         uid==500+uint32_t(ordinal-1000);
}
bool cancelLease(void* p,const OriginalPscsGrant&,ExistingPscsLease& l){
  auto& c=*static_cast<OriginalCtx*>(p);
  if(!cancelReserved(l))return false;
  InterlockedIncrement(&c.m->refund);return true;
}
void wake(void* p,const OriginalPscsGrant&){
  InterlockedIncrement(&static_cast<OriginalCtx*>(p)->m->wake);
}
OriginalSourceCallbacks callbacks(OriginalCtx* c){
  OriginalSourceCallbacks cb{};
  cb.context=c;cb.originalLockHeld=lockHeld;cb.verifyOriginalUid=uidOracle;
  cb.cancelOriginal=cancelLease;cb.wakeOriginalReader=wake;return cb;
}
struct FloatOne {FloatRange range;float values[4];};
bool fillSix(ClientIngress& w) {
  const BindVB vb{{7,3,2,uint16_t(Kind::VertexBuffer),0},0,0,32};
  const BindIB ib{{8,2,2,uint16_t(Kind::IndexBuffer),0}};
  const BindTexture tx{{9,5,2,uint16_t(Kind::Texture2D),0},0};
  const FloatOne vs{{3,1},{1,2,3,4}};
  const FloatOne ps{{5,1},{0.5f,0.25f,0,1}};
  const DrawIndexed draw{4,0,0,3,0,1};
  return w.appendAuthorized(Opcode::BindVB,500,&vb,sizeof(vb)) &&
         w.appendAuthorized(Opcode::BindIB,501,&ib,sizeof(ib)) &&
         w.appendAuthorized(Opcode::BindTexture,502,&tx,sizeof(tx)) &&
         w.appendAuthorized(Opcode::SetVSFloat,503,&vs,sizeof(vs)) &&
         w.appendAuthorized(Opcode::SetPSFloat,504,&ps,sizeof(ps)) &&
         w.appendAuthorized(Opcode::DrawIndexed,505,&draw,sizeof(draw));
}
void configure(Shared& m,const OriginalPscsGrant& g){
  m.slot.state=uint32_t(SlotState::Reserved);
  m.slot.leaseGeneration=g.leaseGeneration;m.slot.offset=g.offset;
  m.slot.capacityBytes=g.capacity;m.slot.committedBytes=0;
  m.slot.ownerBlockSequence=g.blockSequence;
}
struct ReceiverCtx {Shared* mapped;uint32_t consumed=0,verifiedUids=0;
#if defined(_WIN64)
  uint32_t realRegistryPins=0;
#endif
};
#if defined(_WIN64)
struct NativeFake { volatile LONG refCount=0; uint32_t identity=0; };
void addNative(void* obj) noexcept {
  auto* o=static_cast<NativeFake*>(obj);InterlockedIncrement(&o->refCount);
}
void releaseNative(void* obj) noexcept {
  auto* o=static_cast<NativeFake*>(obj);InterlockedDecrement(&o->refCount);
}
#endif
bool verifyHostUid(void* p,const DeviceKey& d,uint64_t ordinal,uint32_t uid){
  auto& c=*static_cast<ReceiverCtx*>(p);++c.verifiedUids;
  return sameDevice(d,dev()) && ordinal>=1000 && ordinal<1006 &&
         uid==500+uint32_t(ordinal-1000);
}
Delivery consume(void* p,const DeviceKey& d,const uint8_t* bytes,uint32_t n,
                 const BlockHeader& header,const ResourceApi& api) {
  auto& c=*static_cast<ReceiverCtx*>(p);
  if(!sameDevice(d,dev()) || bytes!=c.mapped->bytes || n!=304)
    return Delivery::PreflightRejectedNoEffects;
  DecodedBatch b{};
  const auto rc=decodeOnce(bytes,n,header,b);
  if(rc!=Delivery::Accepted || b.count!=6 || !api.verifyOriginalUid)
    return Delivery::PreflightRejectedNoEffects;
  for(uint32_t i=0;i<b.count;++i)
    if(!api.verifyOriginalUid(api.context,d,header.firstSequence+i,b.records[i].uid))
      return Delivery::PreflightRejectedNoEffects;
#if defined(_WIN64)
  // Genuine S3 M102 Registry::acquire/PIN/RELEASE on the x64 Host side.
  // This deliberately does NOT claim a real D3D9/DXVK pixel Draw.
  if(!api.resolveAndPin || !api.releasePin)return Delivery::PreflightRejectedNoEffects;
  std::array<PinnedResource,3> pins{};
  uint32_t held=0;
  for(uint32_t i=0;i<3;++i) {
    ResourceToken t{};
    std::memcpy(&t,b.records[i].payload,sizeof(t));
    if(!api.resolveAndPin(api.context,d,t,&pins[held])) {
      for(uint32_t j=0;j<held;++j)api.releasePin(api.context,d,&pins[j]);
      return Delivery::PreflightRejectedNoEffects;
    }
    // Each resource matches the original token in the same S3 registry.
    auto* object=static_cast<NativeFake*>(pins[held].hostLocalObject);
    if(!object || object->identity!=uint32_t(t.slot)) {
      for(uint32_t j=0;j<=held;++j)api.releasePin(api.context,d,&pins[j]);
      return Delivery::PreflightRejectedNoEffects;
    }
    ++held;
  }
  for(uint32_t i=0;i<held;++i)api.releasePin(api.context,d,&pins[i]);
  c.realRegistryPins+=held;
#endif
  ++c.consumed;return Delivery::Accepted;
}
void completed(void* p,const OriginalPscsGrant&,Delivery d){
  auto& c=*static_cast<ReceiverCtx*>(p);
  if(d==Delivery::Accepted)InterlockedIncrement(&c.mapped->completed);
}
int child(const wchar_t* name) {
  HANDLE h=OpenFileMappingW(FILE_MAP_ALL_ACCESS,FALSE,name);
  if(!h)return 11;
  auto* m=static_cast<Shared*>(MapViewOfFile(h,FILE_MAP_ALL_ACCESS,0,0,sizeof(Shared)));
  if(!m){CloseHandle(h);return 12;}
  OriginalPscsGrant g=original();
  g.committedBytes=m->slot.committedBytes;
  OriginalQueueHead q=head();Negotiated n=negotiated();
  ReceiverCtx ctx{m,0,0};
  Receiver r{};r.context=&ctx;r.consumeBorrowed=consume;
  r.resources.context=&ctx;r.resources.verifyOriginalUid=verifyHostUid;
#if defined(_WIN64)
  // Host has one permanent registry per DeviceKey. S3 actual source registers
  // original control-lane resources, *not* per-block snapshots.
  ldb_m102::Registry registry(2,ldb_m102::Refs{addNative,releaseNative});
  std::array<NativeFake,3> objects{};
  std::array<ResourceToken,3> tokens{{
    {7,3,2,uint16_t(Kind::VertexBuffer),0},
    {8,2,2,uint16_t(Kind::IndexBuffer),0},
    {9,5,2,uint16_t(Kind::Texture2D),0}}};
  M102DeviceBinding binding{};
  binding.identity=dev();binding.original=&registry;
  binding.uidContext=&ctx;binding.originalUid=verifyHostUid;
  r.resources=m102ResourceApi(&binding);
  bool okRegistration=true;
  for(uint32_t i=0;i<3;++i) {
    objects[i].identity=tokens[i].slot;
    okRegistration &=r.resources.onRegister(r.resources.context,dev(),
                                            tokens[i],&objects[i]);
  }
  if(!okRegistration) {
    UnmapViewOfFile(m);CloseHandle(h);return 14;
  }
#endif
  OriginalCompletion done{&ctx,completed};
  LONG count=InterlockedCompareExchange(&m->completed,0,0);
  Delivery d=deliverHead(m->bytes,sizeof(m->bytes),m->slot,g,q,n,Source,
      r,done,Win32SharedSlotOps::acquire,Win32SharedSlotOps::cas);
  const bool ok=count==0 ?
      d==Delivery::Accepted && ctx.consumed==1 && ctx.verifiedUids==6 &&
      m->slot.state==uint32_t(SlotState::Completed) &&
      InterlockedCompareExchange(&m->completed,0,0)==1 :
      d==Delivery::StaleLease && ctx.consumed==0 &&
      InterlockedCompareExchange(&m->completed,0,0)==1;
#if defined(_WIN64)
  const auto counters=registry.counters();
  const bool s3ok=counters.registrations==3 && counters.outstandingPins==0 &&
    (count==0 ? counters.pins==3 && counters.releases==3 &&
                ctx.realRegistryPins==3 : counters.pins==0);
  registry.shutdown();
  for(const auto& obj:objects)if(obj.refCount!=0) {
    UnmapViewOfFile(m);CloseHandle(h);return 15;
  }
#else
  const bool s3ok=true;
#endif
  UnmapViewOfFile(m);CloseHandle(h);
  return ok&&s3ok?0:13;
}
int invoke(const wchar_t* exe,const wchar_t* name) {
  wchar_t line[1100]{};
  if(swprintf_s(line,1100,L"\"%ls\" --child \"%ls\"",exe,name)<0)return 21;
  STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION pi{};
  if(!CreateProcessW(exe,line,nullptr,nullptr,FALSE,0,nullptr,nullptr,&si,&pi))
    return 22;
  DWORD wait=WaitForSingleObject(pi.hProcess,20000),code=23;
  if(wait==WAIT_OBJECT_0)GetExitCodeProcess(pi.hProcess,&code);
  CloseHandle(pi.hThread);CloseHandle(pi.hProcess);
  return int(code);
}
int wmain(int argc,wchar_t**argv){
  if(argc==3 && wcscmp(argv[1],L"--child")==0)return child(argv[2]);
  if(argc!=3 || wcscmp(argv[1],L"--peer")!=0)return 2;
  wchar_t name[128]{};
  if(swprintf_s(name,128,L"Local\\LDB_M101_%lu_%lu",
       GetCurrentProcessId(),GetTickCount())<0)return 3;
  HANDLE h=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,
                             0,DWORD(sizeof(Shared)),name);
  if(!h || GetLastError()==ERROR_ALREADY_EXISTS)return 4;
  auto* m=static_cast<Shared*>(MapViewOfFile(h,FILE_MAP_ALL_ACCESS,0,0,sizeof(Shared)));
  if(!m){CloseHandle(h);return 5;}
  std::memset(m,0,sizeof(Shared));
  OriginalPscsGrant g=original();
  OriginalQueueHead q=head();Negotiated n=negotiated();
  configure(*m,g);OriginalCtx ctx{m,true,0};
  ClientIngress writer;
  // Original allocator/queue failure gates MUST reject before writing/publishing.
  auto badCaps=n;badCaps.receiverCaps=3;
  bool capability=!writer.begin(m->bytes,sizeof(m->bytes),m->slot,g,q,
      badCaps,LogicalCallClass::KnownAsyncStateOrDraw,callbacks(&ctx));
  auto badGeneration=g;badGeneration.leaseGeneration=24;
  bool generation=!writer.begin(m->bytes,sizeof(m->bytes),m->slot,
      badGeneration,q,n,LogicalCallClass::KnownAsyncStateOrDraw,callbacks(&ctx));
  auto outOfBounds=g;outOfBounds.offset=4090;
  bool bounds=!writer.begin(m->bytes,sizeof(m->bytes),m->slot,
      outOfBounds,q,n,LogicalCallClass::KnownAsyncStateOrDraw,callbacks(&ctx));
  auto overflow=g;overflow.firstSequence=UINT64_MAX-2;
  bool wrap=!writer.begin(m->bytes,sizeof(m->bytes),m->slot,
      overflow,q,n,LogicalCallClass::KnownAsyncStateOrDraw,callbacks(&ctx));
  ctx.locked=false;
  bool noLock=!writer.begin(m->bytes,sizeof(m->bytes),m->slot,g,q,n,
      LogicalCallClass::KnownAsyncStateOrDraw,callbacks(&ctx));
  ctx.locked=true;
  // No-new-format while original previous control/reply is incomplete.
  q.previousControlCompleted=false;
  bool blocked=!writer.begin(m->bytes,sizeof(m->bytes),m->slot,g,q,n,
      LogicalCallClass::KnownAsyncStateOrDraw,callbacks(&ctx));
  q.previousControlCompleted=true;
  bool barrier=!writer.begin(m->bytes,sizeof(m->bytes),m->slot,g,q,n,
      LogicalCallClass::Reset,callbacks(&ctx));
  bool started=writer.begin(m->bytes,sizeof(m->bytes),m->slot,g,q,n,
      LogicalCallClass::KnownAsyncStateOrDraw,callbacks(&ctx));
  // Authoritative source UID oracle rejects a fabricated original UID.
  const BindVB wrongUidVB{{7,3,2,uint16_t(Kind::VertexBuffer),0},0,0,32};
  bool unauthorizedUid=started &&
    !writer.appendAuthorized(Opcode::BindVB,999,&wrongUidVB,sizeof(wrongUidVB)) &&
    writer.recordCount()==0;
  bool premature=started && !writer.publish();
  bool filled=started && fillSix(writer);
  auto golden=make();
  bool committed=filled && writer.publish();
  bool same=committed && std::memcmp(m->bytes,golden.data(),304)==0 &&
    m->slot.committedBytes==304 && g.committedBytes==304 &&
    InterlockedCompareExchange(&m->wake,0,0)==1 &&
    writer.counters().payloadWritten==224 &&
    writer.counters().payloadRescanBytes==0 &&
    writer.counters().fnvInputBytes==224 &&
    ctx.uidOracleCalls==7;
  int first=same?invoke(argv[2],name):30;
  int second=first==0?invoke(argv[2],name):31;
  bool pass=capability && generation && bounds && wrap && noLock &&
    blocked && barrier && unauthorizedUid && premature && same &&
    first==0 && second==0 &&
    InterlockedCompareExchange(&m->completed,0,0)==1 &&
    m->slot.state==uint32_t(SlotState::Completed) &&
    InterlockedCompareExchange(&m->wake,0,0)==1;
  UnmapViewOfFile(m);CloseHandle(h);
  if(pass)std::puts("M105_REAL_M101_X86_TO_M102_X64_REGISTRY_PASS "
                    "bytes=304 UID=6 publish=1 consume=1 complete=1 replay=0");
  else std::printf("M101_FAILED blocked=%d barrier=%d same=%d first=%d "
                   "second=%d\n",int(blocked),int(barrier),int(same),first,second);
  return pass?0:7;
}

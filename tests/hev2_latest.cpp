// SPDX-License-Identifier: MIT
#ifdef NDEBUG
#undef NDEBUG
#endif
#include "../plugins/host/hev2_latest.h"
#include <cassert>
#include <thread>
#include <cstdio>
#ifndef _WIN32
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#endif
using namespace ldb_extension::latest;

[[maybe_unused]] static void stress() {
  Page p{};
  Snapshot s{};
  assert(!p.read(s));
  assert(!p.publish(&s,0,1) && !p.publish(nullptr,1,1));
  assert(!p.publish(&s,Capacity+1,1) && !p.publish(&s,1,0));
  p.guard=1;
  assert(!p.read(s) && !p.publish(&s,1,1));
  p.guard=2;
  p.words[0]=Capacity+1;
  assert(!p.read(s));
  p.guard=0;
  constexpr uint32_t count=200000;
  std::atomic<unsigned> ready{0};
  auto reader=[&]{
    Snapshot v{};
    ++ready;
    while (v.sequence<count) {
      auto before=v.sequence;
      if (!p.read(v)) { assert(v.sequence==before); continue; }
      assert(v.sequence>=before && v.sequence<=count);
      assert(v.qpc==((uint64_t(1)<<41)+v.sequence));
      assert(v.bytes==1+(v.sequence-1)%Capacity);
      for (uint32_t i=0;i<v.bytes;i++)
        assert(v.payload[i]==static_cast<unsigned char>(v.sequence+i));
    }
  };
  std::thread a(reader), b(reader), c(reader);
  while (ready.load()!=3) std::this_thread::yield();
  for (uint32_t i=1;i<=count;i++) {
    unsigned char data[Capacity];
    uint32_t n=1+(i-1)%Capacity;
    for (uint32_t j=0;j<n;j++) data[j]=static_cast<unsigned char>(i+j);
    assert(p.publish(data,n,(uint64_t(1)<<41)+i));
  }
  a.join(); b.join(); c.join();
}

#ifndef _WIN32
int main() {
  stress();
  void* view=mmap(nullptr,sizeof(Page),PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
  assert(view!=MAP_FAILED);
  auto p=::new(view) Page{};
  auto child=fork();
  assert(child>=0);
  if (!child) {
    Snapshot s{};
    while (s.sequence<100000) {
      if (!p->read(s)) continue;
      uint64_t value;
      std::memcpy(&value,s.payload,sizeof(value));
      assert(s.bytes==sizeof(value) && value==s.sequence && value==s.qpc);
    }
    _exit(0);
  }
  for (uint64_t i=1;i<=100000;i++) assert(p->publish(&i,sizeof(i),i));
  int status=0;
  assert(waitpid(child,&status,0)==child && WIFEXITED(status) && WEXITSTATUS(status)==0);
  assert(munmap(view,sizeof(Page))==0);
  std::puts("Latest: 200000 threaded and 100000 cross-process publications passed");
}
#else
// Compile twice. Pass path of x64 reader as argv[1] to the x86 writer.
struct Stream final : ldb_extension::IStream {
  Endpoint e{};
  HRESULT STDMETHODCALLTYPE QueryInterface(REFIID,void**) override { return E_NOINTERFACE; }
  ULONG STDMETHODCALLTYPE AddRef() override { return 1; }
  ULONG STDMETHODCALLTYPE Release() override { return 1; }
  HRESULT STDMETHODCALLTYPE Activate(uint32_t) override { return S_OK; }
  HRESULT STDMETHODCALLTYPE Submit(uint32_t ch,uint32_t t,const void* d,uint32_t n) override {
    assert(ch==42 && t==7 && n==sizeof(e) && !e.magic);
    std::memcpy(&e,d,n);
    return S_OK;
  }
};
int main(int argc,char** argv) {
  assert(argc==2);
#ifdef _WIN64
  Endpoint e{};
  static_assert(sizeof(e)==32);
  assert(std::strlen(argv[1])==2*sizeof(e));
  for (size_t i=0;i<sizeof(e);i++) {
    unsigned value=0;
    assert(std::sscanf(argv[1]+2*i,"%2x",&value)==1);
    reinterpret_cast<unsigned char*>(&e)[i]=static_cast<unsigned char>(value);
  }
  Reader r;
  assert(!r.open(42,7,9,&e,sizeof(e)));
  if (!r.open(42,7,1,&e,sizeof(e))) {
    std::fprintf(stderr,"Open Latest mapping failed: %lu\n",GetLastError());
    return 2;
  }
  Snapshot s{};
  assert(r.read(s) && s.sequence==1 && s.bytes==4 && s.qpc && !std::memcmp(s.payload,"LDB2",4));
#else
  stress();
  Stream stream;
  Publisher w;
  assert(w.create(42,7,1) && w.announce(stream)==S_OK);
  assert(w.publish("LDB2",4));
  char args[128]="reader ";
  for (size_t i=0;i<sizeof(stream.e);i++)
    std::snprintf(args+7+2*i,3,"%02x",unsigned(reinterpret_cast<unsigned char*>(&stream.e)[i]));
  STARTUPINFOA si{};
  si.cb=sizeof(si);
  PROCESS_INFORMATION pi{};
  assert(CreateProcessA(argv[1],args,nullptr,nullptr,FALSE,0,nullptr,nullptr,&si,&pi));
  assert(WaitForSingleObject(pi.hProcess,30000)==WAIT_OBJECT_0);
  DWORD code=1;
  assert(GetExitCodeProcess(pi.hProcess,&code) && !code);
  CloseHandle(pi.hThread);
  CloseHandle(pi.hProcess);
  Reader late;
  assert(late.open(42,7,1,&stream.e,sizeof(stream.e)));
  w.close();
  Snapshot copy{};
  assert(late.read(copy) && copy.sequence==1 && copy.bytes==4);
  late.close();
  assert(!late.open(42,7,1,&stream.e,sizeof(stream.e)));
#endif
}
#endif

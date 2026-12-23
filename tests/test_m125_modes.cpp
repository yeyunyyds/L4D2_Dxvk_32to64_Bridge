// SPDX-License-Identifier: MIT
#include "m125_writer.h"
#include <cassert>
#include <cstdio>
static int notices=0;
static void notify(){++notices;}
template<class Emit> bool guarded(LdbLease120& lease,int mode,std::mutex& normal,Emit emit){
  LdbLease120::Guard guard;
  return guard.enter(lease,mode,normal) && emit();
}
int main(){
  using Gate=LdbLease120;
  assert(Gate::normalize(-1)==1 && Gate::normalize(3)==1);
  std::mutex normal;
  Gate raw,locked,adaptive;
  raw.authorize(2,true,notify);
  assert(Gate::span125==&raw);
  raw.revoke();
  assert(!Gate::span125);
  int n=0;
  auto append=[&]{++n;return true;};
  locked.authorize(0,false,notify);
  auto repeat=[&]{for(int i=0;i<10000;++i)assert(guarded(locked,0,normal,append));};
  std::thread t(repeat);repeat();t.join();
  assert(n==20000);
  locked.revoke();
  assert(!guarded(locked,0,normal,append));
  adaptive.authorize(1,true,notify);
  assert(!Gate::span125 && guarded(adaptive,1,normal,append));
  adaptive.revoke();
  assert(!guarded(adaptive,1,normal,append) && notices==0);
  adaptive.authorize(1,false,notify);
  std::atomic<bool> started{false};
  std::thread revoke;
  assert(guarded(adaptive,1,normal,[&]{
    revoke=std::thread([&]{
      assert(!guarded(adaptive,1,normal,append));
      std::lock_guard<std::mutex> lk(normal);
      started=true;
      adaptive.revoke();
      assert(n==20002);
      adaptive.authorize(1,false,notify);
    });
    while(!started.load())std::this_thread::yield();
    return append();
  }));
  revoke.join();
  assert(notices==1 && guarded(adaptive,1,normal,append));
  std::thread next([&]{assert(guarded(adaptive,1,normal,append));});
  next.join();
  adaptive.revoke();
  assert(n==20004 && notices==1 && !guarded(adaptive,1,normal,append));
  Gate reset;
  reset.authorize(1,false,notify);
  assert(guarded(reset,1,normal,append));
  std::puts("M125_WRITER_MODES_PASS");
}

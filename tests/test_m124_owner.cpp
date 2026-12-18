// SPDX-License-Identifier: MIT
#include "m124_owner.h"
#include <cassert>
#include <cstdio>
int main(){
  LdbOwner124 owner;
  {LdbOwner124::Use cold(owner);assert(!cold.held);}
  for(int i=0;i<50000;i++){
    owner.arm();
    {LdbOwner124::Use a(owner);assert(a.held);
     LdbOwner124::Use nested(owner);assert(!nested.held);}
    owner.close();
    {LdbOwner124::Use closed(owner);assert(!closed.held);}
  }
  owner.arm();
  std::atomic<bool> go{false},started{false};
  int work=0;
  std::thread other([&]{
    {LdbOwner124::Use denied(owner);assert(!denied.held);}
    while(!go.load())std::this_thread::yield();
    started=true;
    owner.close();
    assert(work==17);
    work=19;
  });
  {
    LdbOwner124::Use inFlight(owner);
    assert(inFlight.held);
    go=true;
    while(!started.load())std::this_thread::yield();
    for(unsigned i=0;i<1000;++i)std::this_thread::yield();
    work=17;
  }
  other.join();assert(work==19 && owner.retired);
  owner.arm();
  {LdbOwner124::Use after(owner);assert(!after.held);}
  for(unsigned i=0;i<128;++i){
    LdbOwner124 channel;
    channel.arm();
    std::atomic<bool> begin{false};
    int count=0;
    std::thread reader([&]{
      while(!begin.load())std::this_thread::yield();
      channel.close();
      count=-1;
    });
    begin=true;
    for(unsigned k=0;k<40000;k++){
      LdbOwner124::Use use(channel);
      if(!use.held)break;
      assert(count>=0);++count;
    }
    reader.join();assert(count==-1 && channel.retired);
  }
  std::puts("M124_OWNER_HANDOFF_PASS");
}

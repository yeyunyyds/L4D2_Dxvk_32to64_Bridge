// SPDX-License-Identifier: MIT
#include "../../experiments/ipc-3.0/direct-span/s1_m105_dxvk_epoch_return_window.h"
#include <cassert>
#include <cstdio>
using namespace s1_m105_dxvk_epoch;
using ldb_s1_m105_draw_return::ThreadCounter;
static ThreadCounter counter;
static unsigned reads=0;
#if defined(_WIN32)
static bool __cdecl reader(uint32_t a,uint32_t f,Snapshot* s,uint32_t n)
#else
static bool reader(uint32_t a,uint32_t f,Snapshot* s,uint32_t n)
#endif
{ ++reads;return counter.read(a,f,s,n); }
struct F {
  Window w;
  Context c{{7,2,1,100,200},123,9,&reader};
  HostCounts h{};
  Evidence e{};
  F(){counter={};reads=0;}
  void begin(){assert(w.begin(c,10,h)==Result::Ready);}
  void draw(uint32_t uid=11,uint32_t hr=0){
    counter.onRegistryAdmittedV2Submit();
    counter.onVerifiedDrawReturned(1,uid,hr,0,0x88760868u);
    ++h.deliveredBlocks;++h.decodedRecords;
  }
  Result capture(bool drained=true){return w.capture(c,20,h,drained);}
  Result seal(bool drained=true){return w.seal(c.key,20,drained,e);}
};
int main(){
  {F f;f.begin();f.draw();f.draw(12);assert(reads==1);
   assert(f.capture()==Result::Captured);assert(!f.e.terminal);
   assert(f.seal()==Result::Terminal);assert(f.e.terminal && f.e.drawReturns==2 &&
     f.e.drawD3DOk==2 && f.e.lastDrawUid==12 && reads==2);}
  {F f;f.begin();assert(f.capture()==Result::Captured);
   assert(f.seal()==Result::Terminal && f.e.drawReturns==0);}
  {F f;f.begin();f.draw();assert(f.capture()==Result::Captured);
   assert(f.seal()==Result::Terminal);
   f.c.key={7,2,2,101,201};f.h={};
   assert(f.w.begin(f.c,30,f.h)==Result::Ready);
   f.draw(31);assert(f.w.capture(f.c,40,f.h,true)==Result::Captured);
   assert(f.w.seal(f.c.key,40,true,f.e)==Result::Terminal);
   assert(f.e.key.epoch==2 && f.e.drawReturns==1 && f.e.lastDrawUid==31);}
  {F f;f.c.reader=nullptr;assert(f.w.begin(f.c,10,f.h)==Result::Missing);}
  {F f;f.begin();++f.c.ownerThread;assert(f.capture()==Result::ScopeMismatch && reads==1);}
  {F f;f.begin();++f.c.module;assert(f.capture()==Result::ScopeMismatch);}
  {F f;f.begin();++f.c.key.sessionNonce;assert(f.capture()==Result::ScopeMismatch);}
  {F f;f.begin();f.draw(10);assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();f.draw(20);assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();f.draw(11,1);assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();f.draw(11,0x88760868u);assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();f.draw();++f.h.decodedRecords;assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();f.draw();++f.h.preflightRejects;assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();f.draw();++f.h.noReplayStops;assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();counter.onRegistryAdmittedV2Submit();assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();counter.value.overflow=1;assert(f.capture()==Result::BadSnapshot);}
  {F f;f.draw();f.begin();counter={};assert(f.capture()==Result::AmbiguousCounts);}
  {F f;f.begin();assert(f.capture(false)==Result::NotDrained && reads==1);
   assert(f.capture()==Result::Captured);assert(f.seal(false)==Result::NotDrained && !f.e.terminal);}
  {F f;f.begin();assert(f.capture()==Result::Captured);
   assert(f.w.seal(f.c.key,21,true,f.e)==Result::NotDrained && !f.e.terminal);}
  {F f;f.begin();assert(f.capture()==Result::Captured);++f.c.key.epoch;
   assert(f.seal()==Result::NotDrained && !f.e.terminal);}
  std::puts("S1_M105_DXVK_EPOCH_WINDOW_NATIVE_PASS cases=20 real_dxvk=0 game=0 gpu=0");
}

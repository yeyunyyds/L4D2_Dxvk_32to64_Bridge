// SPDX-License-Identifier: MIT
#include "hev2_submit.h"
#include <cassert>
#include <thread>
using namespace dxvk::hev2submit;
int main() {
  int device=0;
  LdbSubmitEvent events[192]{};
  uint32_t n=0;
  uint64_t missed=0;
  auto read=[&](unsigned owner,unsigned limit=192){
    assert(readEvents(owner,&device,events,limit,&n,&missed));
  };
  assert(!watch(0,&device,1) && watch(1,&device,1) && !watch(1,&device,2));
  auto first=begin(&device,8);
  assert(watch(2,&device,2));
  report(first,LDB_Q_RESULT,0,8,1,2);
  read(1);
  assert(n==2 && events[1].phase==LDB_Q_RESULT);
  assert(stop(1,&device) && watch(1,&device,3));
  report(first,LDB_Q_FINISH,0,8,1,2);
  read(1); assert(!n);
  read(2); assert(!n);
  auto failure=begin(&device,9);
  report(failure,LDB_Q_RESULT,-4,9,0,0);
  auto lost=begin(&device,10);
  report(lost,LDB_Q_RESULT,0,10,3,4);
  std::thread worker([&]{report(lost,LDB_Q_FINISH,-4,10,3,4);});
  worker.join();
  for (unsigned i=1;i<=2;++i) {
    read(i);
    assert(n==5 && !missed && events[1].result==-4 && events[4].result==-4);
    assert(events[4].phase==LDB_Q_FINISH && events[4].epoch==(i==1 ? 3u : 2u));
  }
  Ticket tickets[65];
  for (auto& t:tickets) t=begin(&device,0);
  read(1,1); assert(n==1 && missed==1);
  for (auto t:tickets) {
    report(t,LDB_Q_RESULT,0,0,11,2);
    report(t,LDB_Q_FINISH,0,0,11,2);
  }
  read(1); assert(n==191 && missed==1 && events[190].token==tickets[63].token);
  read(2); assert(n==192 && missed==1 && events[191].phase==LDB_Q_FINISH);
  DrawLog log;
  for (unsigned i=0;i<DrawLog::limit+2;++i) log.record(i+1);
  auto recorded=begin(&device,44,&log);
  LdbDrawLink links[3]{};
  assert(readLinks(1,&device,links,3,&n,&missed) && n==3 && missed==2);
  assert(links[0].operation==1 && links[2].token==recorded.token && links[2].epoch==3);
  log.reset();
  assert(!log.count && !log.missed);
  log.record(12345);
  begin(&device,45,&log);
  assert(readLinks(2,&device,links,3,&n,&missed) && n==3 && missed==3);
  assert(stop(1,&device) && watch(1,&device,4));
  assert(readLinks(1,&device,links,3,&n,&missed) && !n && !missed);
  assert(stop(1,&device) && stop(2,&device) && !active.load());
}

// SPDX-License-Identifier: MIT
#include "m105_s2_draw_route_counters.h"
#include <cassert>
#include <thread>
#include <vector>
using namespace ldb_m105_s2;
int main(){
  RouteCounters c;
  c.note(Outcome::LegacyMode0);
  c.note(Outcome::LegacyIneligible);
  auto s=c.snapshotAtQuiescence();
  assert(s.total()==2 && s.published==0 && s.eligible()==0 && s.cleanPartition());
  c.clearAtQuiescence();
  c.note(Outcome::Published);
  c.note(Outcome::LegacyOneShotUsed);
  c.note(Outcome::FallbackBeforePublish);
  s=c.snapshotAtQuiescence();
  assert(s.total()==3 && s.attempted()==2 && s.eligible()==3 && s.legacyRoutes()==2);
  c.note(Outcome::StopBeforeAttempt);
  c.note(Outcome::StopAfterAttempt);
  s=c.snapshotAtQuiescence();
  assert(s.total()==5 && s.stopped()==2 && !s.cleanPartition());
  assert(s.total()==s.legacyRoutes()+s.published+s.stopped());
  c.clearAtQuiescence();
  std::vector<std::thread> threads;
  for(int t=0;t<4;++t) threads.emplace_back([&](){
    for(int i=0;i<100000;++i) {
      c.note(Outcome::Published);
      c.note(Outcome::FallbackBeforePublish);
    }
  });
  for(auto& t:threads)t.join();
  s=c.snapshotAtQuiescence();
  assert(s.published==400000 && s.fallback==400000 && s.total()==800000);
  assert(s.attempted()==800000 && s.cleanPartition());
  c.clearAtQuiescence();
  assert(c.snapshotAtQuiescence().total()==0);
}

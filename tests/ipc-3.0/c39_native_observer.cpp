// SPDX-License-Identifier: MIT
#include "../../experiments/ipc-3.0/core/c39_native_observer.h"
#include <stdexcept>
#include <cstdint>
#include <cstdio>
using namespace pscs_experiment;
static void check(bool ok) { if (!ok) throw std::runtime_error("C39 observer contract failed"); }
static void S(C39NativeObserver& o, uint32_t uid, uint32_t device,
              uint32_t key, uint32_t val, bool ok=true) {
  o.note(uid,device,C39NativeAction::RenderState,key,val,ok);
}
static void B(C39NativeObserver& o, uint32_t uid, uint32_t device,
              C39NativeAction kind=C39NativeAction::Draw, bool ok=true) {
  o.note(uid,device,kind,0,0,ok);
}
int main() {
  C39NativeObserver o;
  S(o,1,4,7,10);
  S(o,2,4,9,11);
  S(o,3,4,7,10);
  S(o,4,4,7,12);
  check(o.counters().adjacent_same_value==1);
  check(o.counters().adjacent_changed_value==1);
  B(o,5,4);
  S(o,6,4,7,10);
  check(o.counters().adjacent_changed_value==1);
  S(o,8,4,7,12);
  check(o.counters().uid_gaps==1);
  check(o.counters().adjacent_changed_value==1);
  S(o,9,4,7,15,false);
  S(o,10,4,7,12);
  check(o.counters().failed==1 && o.counters().adjacent_changed_value==1);
  S(o,11,5,7,13);
  check(o.counters().device_changes==1);
  S(o,12,5,7,14);
  check(o.counters().adjacent_changed_value==2);
  B(o,13,5,C39NativeAction::Other);
  S(o,14,5,7,15);
  check(o.counters().adjacent_changed_value==2);
  for (uint32_t i=0;i<150;++i) S(o,15+i,5,100+i,1);
  check(o.pending()<=64 && o.counters().capacity_flushes>=2);
  C39NativeObserver wrap;
  S(wrap,UINT32_MAX,1,8,1);
  S(wrap,0,1,8,2);
  check(wrap.counters().uid_gaps==1);
  check(wrap.counters().adjacent_changed_value==0);
  std::puts("C39_NATIVE_OBSERVER_PASS readonly=1 bounded=1");
}

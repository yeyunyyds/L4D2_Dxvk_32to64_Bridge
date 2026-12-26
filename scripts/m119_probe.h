// SPDX-License-Identifier: MIT
#pragma once
#include <cstdint>
#include <thread>
#include <string>

// Observational only. Every access is serialized by the ordinary Writer mutex.
// Never infer ownership from thread identity or keep a lock across API calls.
struct LdbRuns119 {
  using Id=std::thread::id;
  bool enabled=false,prevTyped=false,prevHot=false;
  Id lastGate{},lastWriter{},primary{};
  uint32_t epoch=0,run=0,longest=0,active=0;
  uint64_t gates=0,handoffs=0,calls=0,records=0,switches=0,others=0,
    breaks=0,runs=0,shortCalls=0,longCalls=0,eligible=0,reuse=0,
    rollover=0,external=0,uploads=0,commands=0,resets=0;
  void gate(Id id) noexcept {
    ++gates;
    if(lastGate!=Id{} && id!=lastGate)++handoffs;
    lastGate=id;
    prevTyped=active!=0;
    active=0;
  }
  void closeRun() noexcept {
    if(!run)return;
    ++runs;
    if(run>longest)longest=run;
    if(run<=4)shortCalls+=run;
    if(run>=32)longCalls+=run;
    run=0;
  }
  void submit(uint32_t n,uint32_t e,bool hot,bool upload) noexcept {
    ++calls;records+=n;uploads+=upload;
    if(primary==Id{})primary=lastGate;
    others+=lastGate!=primary;
    const bool changed=lastWriter!=Id{} && lastWriter!=lastGate;
    switches+=changed;
    if(!prevTyped && lastWriter!=Id{})++breaks;
    const bool next=prevTyped && !changed && epoch==e && prevHot && hot;
    if(!next)closeRun();
    if(hot){++eligible;++run;reuse+=next;}
    active=1;lastWriter=lastGate;epoch=e;prevHot=hot;
  }
  void publish(bool internal) noexcept {
    if(internal)++rollover;else ++external;
    closeRun();prevHot=false;
  }
  std::string report(){
    closeRun();
    std::string s="M119_RUN frames=120";
#define LDB119_FIELD(x) s+=" " #x "=" + std::to_string(x)
    LDB119_FIELD(gates);LDB119_FIELD(handoffs);LDB119_FIELD(calls);LDB119_FIELD(records);
    LDB119_FIELD(switches);LDB119_FIELD(others);LDB119_FIELD(breaks);LDB119_FIELD(runs);
    LDB119_FIELD(shortCalls);LDB119_FIELD(longCalls);LDB119_FIELD(longest);
    LDB119_FIELD(eligible);LDB119_FIELD(reuse);LDB119_FIELD(rollover);LDB119_FIELD(external);
    LDB119_FIELD(uploads);LDB119_FIELD(commands);LDB119_FIELD(resets);
#undef LDB119_FIELD
    return s;
  }
};

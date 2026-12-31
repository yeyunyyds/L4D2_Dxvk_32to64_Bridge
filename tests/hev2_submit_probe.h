// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_submit.h"
#include <map>

struct QueueProbe {
  LdbReadDrawLinksFn links=nullptr;
  LdbReadQueueFn read=nullptr;
  LdbStopQueueFn stop=nullptr;
  void* device=nullptr;
  void start(HMODULE module,void* d) {
    device=d;
    auto watch=reinterpret_cast<LdbWatchQueueFn>(GetProcAddress(module,"LdbHev2WatchQueueV2"));
    read=reinterpret_cast<LdbReadQueueFn>(GetProcAddress(module,"LdbHev2ReadQueueV2"));
    stop=reinterpret_cast<LdbStopQueueFn>(GetProcAddress(module,"LdbHev2StopQueueV2"));
    links=reinterpret_cast<LdbReadDrawLinksFn>(GetProcAddress(module,"LdbHev2ReadDrawLinksV2"));
    CHECK(links && watch && read && stop && watch(56,d,17));
  }
  void verify(uint64_t expected=0,uint64_t filtered=0) {
    std::map<uint64_t,bool> finished;
    uint64_t linked=0,other=0;
    std::map<uint64_t,LdbSubmitEvent> live;
    auto deadline=GetTickCount64()+5000;
    unsigned completed=0;
    do {
      LdbSubmitEvent events[32]{};
      uint32_t n=0;
      uint64_t missed=0;
      CHECK(read(56,device,events,32,&n,&missed) && !missed);
      for (unsigned i=0;i<n;++i) {
        auto e=events[i];
        auto& prev=live[e.token];
        CHECK(e.epoch==17 && e.token && e.phase==prev.phase+1 && !e.result);
        if (e.phase==LDB_Q_FINISH) {
          CHECK(e.graphics && e.graphics==prev.graphics && e.transfer==prev.transfer);
          finished[e.token]=true;
          live.erase(e.token);
          ++completed;
        } else prev=e;
      }
      LdbDrawLink batch[8]{};
      CHECK(links(56,device,batch,8,&n,&missed) && !missed);
      for (unsigned i=0;i<n;++i) {
        if (filtered && batch[i].operation==filtered) {
          CHECK(!other && batch[i].epoch==17);
          other=batch[i].token;
          continue;
        }
        CHECK(expected && batch[i].operation==expected && batch[i].epoch==17 && !linked);
        linked=batch[i].token;
      }
      if (completed && live.empty() && (!filtered || finished.count(other)) && (!expected || finished.count(linked))) break;
      Sleep(1);
    } while (GetTickCount64()<deadline);
    CHECK(completed && live.empty() && stop(56,device));
    if (filtered) CHECK(other && finished.count(other));
    if (expected) {
      CHECK(linked && finished.count(linked));
      std::printf("HEV2_DRAW_LINK_PASS operation=%llu list=%llu skipped=0 finished=1\n",expected,linked);
    }
    std::printf("HEV2_QUEUE_PASS completed=%u missed=0\n",completed);
  }
};

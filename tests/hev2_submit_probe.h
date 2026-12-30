// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_submit.h"
#include <map>

struct QueueProbe {
  LdbReadQueueFn read=nullptr;
  LdbStopQueueFn stop=nullptr;
  void* device=nullptr;
  void start(HMODULE module,void* d) {
    device=d;
    auto watch=reinterpret_cast<LdbWatchQueueFn>(GetProcAddress(module,"LdbHev2WatchQueueV2"));
    read=reinterpret_cast<LdbReadQueueFn>(GetProcAddress(module,"LdbHev2ReadQueueV2"));
    stop=reinterpret_cast<LdbStopQueueFn>(GetProcAddress(module,"LdbHev2StopQueueV2"));
    CHECK(watch && read && stop && watch(56,d,17));
  }
  void verify() {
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
          live.erase(e.token);
          ++completed;
        } else prev=e;
      }
      if (completed && live.empty()) break;
      Sleep(1);
    } while (GetTickCount64()<deadline);
    CHECK(completed && live.empty() && stop(56,device));
    std::printf("HEV2_QUEUE_PASS completed=%u missed=0\n",completed);
  }
};

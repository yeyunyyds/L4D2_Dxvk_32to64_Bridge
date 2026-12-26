// SPDX-License-Identifier: MIT
// Bounded, process-local reply ownership; the reverse stream has exactly one
// consumer. Registration occurs under the submission gate BEFORE publication.
#pragma once
#include "stream.h"
#include <array>
#include <chrono>
#include <condition_variable>
#include <mutex>
namespace pscs_core {
struct Reply {
  uint32_t bytes=0;
  std::array<uint8_t,MaxBody> data{};
};
class ReplyRouter {
  static constexpr uint32_t Slots=64;
  struct Slot{
    bool used=false,ready=false;
    uint32_t uid=0,object=0,bytes=0;
    uint16_t opcode=0;
    Reply reply;
  };
  std::array<Slot,Slots> slots{};
  std::mutex mutex;
  std::condition_variable cv;
  bool failed=false;
  Slot& slot(uint32_t uid){return slots[uid%Slots];}
  void failLocked(){failed=true;cv.notify_all();}
public:
  ReplyRouter()=default;
  ReplyRouter(const ReplyRouter&)=delete;
  // Fixed capacity, no unbounded map. Slot collisions are explicit failure
  // of admission (caller must not submit that request). No automatic UID reuse.
  bool expect(uint32_t uid,uint16_t opcode,uint32_t object,uint32_t bytes){
    std::lock_guard<std::mutex> lock(mutex);
    auto& s=slot(uid);
    if(failed||s.used||!opcode||bytes>MaxBody||(bytes&3))return false;
    s.used=true;s.ready=false;s.uid=uid;s.opcode=opcode;s.object=object;s.bytes=bytes;
    return true;
  }
  // Reverse pump copies before releasing block credit. Duplicate, unsolicited
  // or mismatched reply faults the whole session, never another waiter's UID.
  bool deliver(const Header& h,const uint8_t* data){
    std::lock_guard<std::mutex> lock(mutex);
    auto& s=slot(h.uid);
    if(failed||!s.used||s.ready||s.uid!=h.uid||s.opcode!=h.opcode||
       s.object!=h.object||h.lane!=Lane::Control||s.bytes!=h.bytes||(h.bytes&&!data)){
      failLocked();return false;
    }
    s.reply.bytes=h.bytes;
    if(h.bytes)std::memcpy(s.reply.data.data(),data,h.bytes);
    s.ready=true;cv.notify_all();return true;
  }
  Reply wait(uint32_t uid,uint32_t timeoutMs){
    std::unique_lock<std::mutex> lock(mutex);
    auto& s=slot(uid);
    require(s.used&&s.uid==uid,"reply not registered");
    if(!cv.wait_for(lock,std::chrono::milliseconds(timeoutMs),[&]{return failed||s.ready;})){
      failLocked();throw std::runtime_error("reply deadline");
    }
    require(!failed,"reply session fault");
    auto reply=s.reply;
    s.used=s.ready=false;
    return reply;
  }
  void fail(){std::lock_guard<std::mutex> lock(mutex);failLocked();}
};
}

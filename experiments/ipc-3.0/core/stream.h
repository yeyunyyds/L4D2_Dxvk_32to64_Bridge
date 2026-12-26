// SPDX-License-Identifier: MIT
// Copyright (c) 2026 yeyunyyds.
// PSCS replacement wire. Only mapping, wake and credit primitives are reused.
#pragma once
#include "ipc_v2/transport.h"
#include <cstring>
#include <stdexcept>
namespace pscs_core {
using ldb_ipc_v2::Channel;
using ldb_ipc_v2::Metrics;
using ldb_ipc_v2::Fault;
enum class Lane : uint16_t { Scalar=0, Upload=1, Control=2, Generic=3 };
constexpr uint32_t MaxBody=256;
constexpr uint32_t BuildTag=0x50534338u;
struct Header {
  uint16_t opcode;
  Lane lane;
  uint32_t uid;
  uint32_t object;
  uint32_t bytes;
};
static_assert(sizeof(Header)==16 && alignof(Header)==4,"PSCS record ABI");
inline bool valid(const Header& h) {
  return h.opcode && uint16_t(h.lane)<=uint16_t(Lane::Generic) &&
    h.bytes<=MaxBody && !(h.bytes&3u) &&
    (h.lane!=Lane::Upload||h.bytes>=16);
}
inline void require(bool ok,const char* reason){if(!ok)throw std::runtime_error(reason);}
// Single serialized owner per direction. Multiple callers must share the same
// external ownership gate; the core does not infer exclusive caller identity.
class StreamWriter {
  Channel& c;
  const uint32_t batch,spins;
  uint32_t seq=0,cached=0,used=0,records=0;
  uint64_t deadline=0;
  uint8_t* base=nullptr;
  Metrics metrics;
  void openBlock(){
    auto& s=c.shared();
    if(uint32_t(seq-cached)>=s.config.blockCount){
      cached=s.consumer.completed.load(std::memory_order_acquire);
      if(uint32_t(seq-cached)>=s.config.blockCount){
        const auto r=c.wait(true,[&]{
          cached=s.consumer.completed.load(std::memory_order_seq_cst);
          return uint32_t(seq-cached)<s.config.blockCount||
            !c.healthy(std::memory_order_seq_cst)||s.cold.consumerClosed.load(std::memory_order_seq_cst);
        },5000,spins,s.cold.consumerPid.load(std::memory_order_acquire),metrics);
        require(r==ldb_ipc_v2::Result::Success,"PSCS credit wait");
      }
    }
    require(c.healthy()&&!s.cold.consumerClosed.load(std::memory_order_acquire),"PSCS peer closed");
    base=c.data(c.block(seq));
  }
public:
  StreamWriter(Channel& channel,uint32_t gear,uint32_t spin=128)
    :c(channel),batch(gear),spins(spin){
    require(gear&&gear<=128&&c.shared().config.blockBytes>=sizeof(Header)+MaxBody,"PSCS geometry");
    uint32_t zero=0;
    require(c.shared().cold.producerPid.compare_exchange_strong(zero,ldb_ipc_v2::processId()),"PSCS duplicate writer");
    // Attach to the established sequence frontier, including counter wrap.
    seq=c.shared().producer.published.load(std::memory_order_acquire);
    cached=c.shared().consumer.completed.load(std::memory_order_acquire);
  }
  StreamWriter(const StreamWriter&)=delete;
  ~StreamWriter() noexcept {
    if(records)c.fault(Fault::Handler); // unpublished tail is not implicit success
    c.shared().cold.producerClosed.store(1,std::memory_order_seq_cst);
    c.notifyMessages();
  }
  void flush(){
    if(!records)return;
    auto& s=c.shared();
    require(c.healthy()&&!s.cold.consumerClosed.load(std::memory_order_acquire),"PSCS publish closed");
    auto& b=c.block(seq);b.bytes=used;b.records=records;b.sequence=seq;
    s.producer.published.store(++seq,std::memory_order_seq_cst);
    used=records=0;deadline=0;base=nullptr;
    require(c.notifyMessages(),"PSCS publish notify");
  }
  // Same lazy deadline policy as production: call at API entry and before any
  // control wait. Idle timer/thread is intentionally not introduced here.
  void flushDue(){
    if(deadline&&ldb_ipc_v2::milliseconds()>=deadline)flush();
  }
  void append(const Header& h,const void* body){
    require(valid(h)&&(!h.bytes||body),"PSCS record format");
    const uint32_t length=uint32_t(sizeof(Header))+h.bytes;
    if(records&&length>c.shared().config.blockBytes-used)flush();
    if(!records){
      openBlock();
      deadline=ldb_ipc_v2::milliseconds()+1;
    }
    std::memcpy(base+used,&h,sizeof(h));
    if(h.bytes)std::memcpy(base+used+sizeof(h),body,h.bytes);
    used+=length;
    ++records;
    // External payload and control/generic operations are explicit semantic
    // boundaries. No independent stream can overtake earlier scalar records.
    if(records>=batch||h.lane!=Lane::Scalar)flush();
  }
  uint32_t publications()const{return seq;}
};
class StreamReader {
  Channel& c;
  const uint32_t spins;
  uint32_t seq=0;
  Metrics metrics;
public:
  explicit StreamReader(Channel& channel,uint32_t spin=128):c(channel),spins(spin){
    uint32_t zero=0;
    require(c.shared().cold.consumerPid.compare_exchange_strong(zero,ldb_ipc_v2::processId()),"PSCS duplicate reader");
    seq=c.shared().consumer.completed.load(std::memory_order_acquire);
  }
  StreamReader(const StreamReader&)=delete;
  ~StreamReader() noexcept{
    c.shared().cold.consumerClosed.store(1,std::memory_order_seq_cst);
    c.notifyCredits();
  }
  // Handler must finish using inline bytes before return. Retained payload
  // ownership must be explicitly established in the external lease plane.
  // The consumer publishes exactly one credit after the entire block.
  template<class Handler> void consume(Handler&& handler,uint32_t remaining){
    auto& s=c.shared();
    uint32_t frontier=s.producer.published.load(std::memory_order_acquire);
    if(frontier==seq){
      auto r=c.wait(false,[&]{
        frontier=s.producer.published.load(std::memory_order_seq_cst);
        return frontier!=seq||!c.healthy(std::memory_order_seq_cst)||
          s.cold.producerClosed.load(std::memory_order_seq_cst);
      },5000,spins,s.cold.producerPid.load(std::memory_order_acquire),metrics);
      require(r==ldb_ipc_v2::Result::Success,"PSCS message wait");
      frontier=s.producer.published.load(std::memory_order_acquire);
    }
    require(c.healthy()&&frontier!=seq&&uint32_t(frontier-seq)<=s.config.blockCount,"PSCS frontier");
    const auto& b=c.block(seq);
    require(b.sequence==seq&&b.records&&b.records<=remaining&&
      b.bytes<=s.config.blockBytes&&b.records<=b.bytes/sizeof(Header),"PSCS block");
    const auto* base=c.data(c.block(seq));
    uint32_t off=0;
    for(uint32_t i=0;i<b.records;++i){
      require(off<=b.bytes&&b.bytes-off>=sizeof(Header),"PSCS header bounds");
      Header h{};std::memcpy(&h,base+off,sizeof(h));
      off+=sizeof(h);
      require(valid(h)&&h.bytes<=b.bytes-off,"PSCS body bounds");
      require(handler(h,base+off),"PSCS dispatch rejected");
      off+=h.bytes;
    }
    require(off==b.bytes,"PSCS block tail");
    s.consumer.completed.store(++seq,std::memory_order_seq_cst);
    require(c.notifyCredits(),"PSCS credit notify");
  }
};
}

// SPDX-License-Identifier: MIT
// S2 M93 real MSVC x86 encoder + x64 decoder: identical original logical bytes.
// This is an OFFLINE file-transfer test, never a claim of live Bridge IPC.
#include "s2_m93_lossless_compact.h"
#include "s2_m93_diagnostic_seam.h"
#include <algorithm>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

using namespace ldb_s2_m93;
static void check(bool v,const char* reason) {
  if(!v)throw std::runtime_error(reason);
}
static Record record(Op op,uint32_t uid,uint32_t dev,uint32_t epoch,
                     size_t size,uint8_t seed) {
  Record r{};r.op=op;r.uid=uid;r.device=dev;r.epoch=epoch;
  r.payload.resize(size);
  for(size_t i=0;i<size;i++)
    r.payload[i]=uint8_t((i*17u+uint32_t(seed)*23u)&255u);
  return r;
}
static std::vector<Record> fixture() {
  std::vector<Record> r;
  uint32_t uid=0xfffffff0u;
  auto push=[&](Op op,uint32_t epoch,size_t size,uint8_t seed,uint32_t dev=7) {
    r.emplace_back(record(op,uid++,dev,epoch,size,seed));
  };
  for(int i=0;i<8;i++)push(Op::VSF,0,64,10);
  for(int i=0;i<8;i++)push(Op::PSF,0,64,20);
  // Resource identity/slot/epoch must be included in payload by caller.
  for(int i=0;i<5;i++)push(Op::Texture,0,48,30);
  push(Op::Draw,0,4,1); // force dictionary barrier
  for(int i=0;i<4;i++)push(Op::VSF,0,64,10);
  push(Op::Get,0,4,2);
  push(Op::StateBlockCapture,0,8,3);
  push(Op::StateBlockApply,0,8,4);
  push(Op::ResourceDestroy,0,8,5);
  push(Op::ResourceRecreate,0,8,6);
  // Same texture logical handle but NEW resource generation in actual payload.
  for(int i=0;i<3;i++)push(Op::Texture,0,48,31);
  push(Op::Reply,0,4,0); // exact four HRESULT bytes
  push(Op::Reset,1,4,8);
  for(int i=0;i<3;i++)push(Op::Texture,1,48,30);
  push(Op::Unknown,1,2,9);
  push(Op::Present,1,4,12);
  for(int i=0;i<3;i++)push(Op::PSB,1,64,13);
  push(Op::DeviceLost,1,0,1);
  push(Op::Reply,1,4,11);
  return r;
}
static std::vector<uint8_t> read(const std::string& file) {
  std::ifstream f(file,std::ios::binary);
  if(!f)throw std::runtime_error("missing source file: "+file);
  return std::vector<uint8_t>(std::istreambuf_iterator<char>(f),
                              std::istreambuf_iterator<char>());
}
static void write(const std::string& file,const std::vector<uint8_t>& bytes) {
  std::ofstream f(file,std::ios::binary|std::ios::trunc);
  if(!f)throw std::runtime_error("output open failed: "+file);
  f.write(reinterpret_cast<const char*>(bytes.data()),
          static_cast<std::streamsize>(bytes.size()));
  if(!f)throw std::runtime_error("output write failure");
}
static uint64_t recordsBytes(const std::vector<Record>& records) {
  uint64_t n=0;
  for(auto& r:records)n+=HeaderBytes+r.payload.size();
  return n;
}
static void corruptFails(const std::vector<uint8_t>& valid) {
  auto reject=[](std::vector<uint8_t> data) {
    try {Decoder d;(void)d.decode(data);}
    catch(const std::exception&) {return true;}
    return false;
  };
  {
    auto data=valid;data[0]=9;
    check(reject(std::move(data)),"unknown mode did not fail closed");
  }
  {
    auto data=valid;data[1]=255;
    check(reject(std::move(data)),"unknown opcode did not fail closed");
  }
  {
    auto data=valid;data[2]^=1;
    check(reject(std::move(data)),"UID tampering did not fail checksum");
  }
  {
    auto data=valid;data[10]^=1;
    check(reject(std::move(data)),"Reset epoch tampering not detected");
  }
  {
    auto data=valid;data[14]=0xff;data[15]=0x7f;
    check(reject(std::move(data)),"oversized payload field not rejected");
  }
  {
    auto data=valid;data.resize(data.size()-1);
    check(reject(std::move(data)),"truncated final payload allowed");
  }
  // Locate an actual dictionary-ref tag by walking packet boundaries.
  size_t pos=0;bool found=false;
  while(pos<valid.size()) {
    check(valid.size()-pos>=HeaderBytes,"fixture internal header broken");
    const size_t size=read16(valid.data()+pos+14);
    if(valid[pos]==1) {
      auto data=valid;
      data[pos+HeaderBytes]=255;
      check(reject(std::move(data)),"stale dictionary slot not rejected");
      found=true;
      break;
    }
    pos+=HeaderBytes+size;
  }
  check(found,"test fixture did not create genuine payload reference");
  {
    auto data=valid;
    // Mutate first original payload byte, keep envelope intact.
    data[HeaderBytes]^=0xa5;
    check(reject(std::move(data)),"payload checksum corruption not rejected");
  }
}
static void encode(const std::string& prefix) {
  auto original=fixture();
  Encoder enc;
  std::vector<uint8_t> baseline,compact;
  for(const auto& x:original) {
    literal(baseline,x);
    enc.push(x,compact);
  }
  Decoder d;
  auto recovered=d.decode(compact);
  check(recovered.size()==original.size(),"same-binary replay count");
  for(size_t i=0;i<original.size();i++)
    check(same(original[i],recovered[i]),
          "same-binary original opcode UID epoch payload order changed");
  check(d.stats().commands==enc.stats().commands &&
        d.stats().references==enc.stats().references &&
        d.stats().compactBytes==enc.stats().compactBytes,
        "source x86 same-binary all packet receipts disagree");
  check(enc.stats().references>0 &&
        enc.stats().inputBytes==baseline.size() &&
        enc.stats().compactBytes==compact.size() &&
        compact.size()<baseline.size(),
        "lossless repeated constants failed actual byte reduction");
  corruptFails(compact);
  write(prefix+".original",baseline);
  write(prefix+".compact",compact);
  std::cout<<"S2_M93_X86_SOURCE_ENCODE_CHKSUM_PASS"
           <<" commands="<<enc.stats().commands
           <<" kept_uid_reply_reset="<<original.size()
           <<" original_serialized_bytes="<<baseline.size()
           <<" actual_candidate_bytes="<<compact.size()
           <<" literal="<<enc.stats().raw
           <<" payload_references="<<enc.stats().references
           <<" barrier_records="<<enc.stats().barrierCommands<<"\n";
}
static void decode(const std::string& prefix) {
  auto baseline=read(prefix+".original");
  auto compact=read(prefix+".compact");
  Decoder d;
  auto decoded=d.decode(compact);
  std::vector<uint8_t> generated;
  for(const auto& r:decoded)literal(generated,r);
  check(generated==baseline,"x64 Host original bytes / UID / replies not equal");
  check(d.stats().commands==fixture().size(),
        "x64 Host decoded a different number of ALL original commands");
  const auto sample=fixture();
  for(size_t i=0;i<sample.size();i++)
    check(same(sample[i],decoded[i]),
          "x64 host command semantics, UID, response or Reset altered");
  corruptFails(compact);
  std::cout<<"S2_M93_REAL_X86_ENCODE_X64_DECODE_EXACT_ORDER_UID_REPLY_BYTES_PASS"
           <<" commands="<<decoded.size()
           <<" original_bytes="<<baseline.size()
           <<" compact_bytes="<<compact.size()
           <<" payload_references="<<d.stats().references<<"\n";
}
static std::vector<Record> work(bool reuse) {
  std::vector<Record> r;
  r.reserve(40000);
  for(uint32_t i=0;i<40000;i++) {
    if(i%32==31) {
      r.push_back(record(Op::Draw,i,7,0,4,uint8_t(i)));
    }else {
      // The original command UID is never skipped, even when constants equal.
      auto x=record(i%4==0?Op::Texture:Op::VSF,
                    i,7,0,64,uint8_t(reuse?i/32:(i*19u)));
      // Add exact per-call register ranges/texture IDs to logical payload.
      if(!reuse) {
        x.payload[0]=uint8_t(i);x.payload[1]=uint8_t(i>>8);
        x.payload[2]=uint8_t(i>>16);
      }
      r.push_back(std::move(x));
    }
  }
  return r;
}
static void bench(bool reverse) {
  for(bool reused:{true,false}) {
    const auto records=work(reused);
    std::vector<uint8_t> baseline,compact;
    Encoder enc;
    uint64_t literalNs=0,compactNs=0;
    auto runLiteral=[&] {
      const auto start=std::chrono::steady_clock::now();
      for(auto& r:records)literal(baseline,r);
      literalNs=static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(
          std::chrono::steady_clock::now()-start).count());
    };
    auto runCompact=[&] {
      const auto start=std::chrono::steady_clock::now();
      for(auto& r:records)enc.push(r,compact);
      compactNs=static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(
          std::chrono::steady_clock::now()-start).count());
    };
    if(reverse){runCompact();runLiteral();}
    else{runLiteral();runCompact();}
    Decoder d;
    auto decoded=d.decode(compact);
    check(decoded.size()==records.size(),"bench decode count drift");
    for(size_t i=0;i<records.size();i++)
      check(same(decoded[i],records[i]),"bench replay differs");
    check(baseline.size()==recordsBytes(records),
          "incorrect literal byte baseline");
    std::cout<<"S2_M93_X86_REAL_CPU_SERIALIZER_SAMPLE"
             <<" mode="<<(reused?"shader_reuse":"high_churn")
             <<" order="<<(reverse?"compact_first":"literal_first")
             <<" commands="<<records.size()
             <<" literal_bytes="<<baseline.size()
             <<" compact_bytes="<<compact.size()
             <<" references="<<enc.stats().references
             <<" literal_cpu_ns="<<literalNs
             <<" compact_cpu_ns="<<compactNs<<"\n";
  }
}

static void diagnostic(const std::string& file,bool host) {
  namespace diag=ldb_s2_m93_diag;
  diag::Capture<128> collector(true);
  if(!host) {
    diag::Event e{};
    e.kind=diag::Kind::Api;e.family=diag::Family::Texture;
    e.callId=1;e.device=7;e.epoch=0;
    check(collector.push(e),"original x86 raw texture missing");
    e={};e.kind=diag::Kind::Queued;e.callId=1;e.uid=100;
    e.dispatch=diag::Dispatch::Native;e.device=7;e.epoch=0;
    e.expectsReply=true;
    check(collector.push(e),"original x86 true Native publish UID missing");
    e={};e.kind=diag::Kind::ClientResult;e.uid=100;e.hresult=0;
    check(collector.push(e),"original x86 reply missing");
    e={};e.kind=diag::Kind::Api;e.family=diag::Family::VSF;
    e.callId=2;e.device=7;e.epoch=0;
    check(collector.push(e),"x86 raw VSF missing");
    e={};e.kind=diag::Kind::Skipped;e.family=diag::Family::VSF;
    e.callId=2;e.skip=diag::SkipBranch::VSFloatEarlyA;e.hresult=0;
    check(collector.push(e),"real VSFloat existing branch missing");
    e={};e.kind=diag::Kind::Api;e.family=diag::Family::PSF;
    e.callId=3;e.device=7;e.epoch=0;
    check(collector.push(e),"x86 raw PSF missing");
    e={};e.kind=diag::Kind::Queued;e.callId=3;e.uid=101;
    e.dispatch=diag::Dispatch::Generic;e.device=7;e.epoch=0;
    e.expectsReply=false;
    check(collector.push(e),"x86 original Generic UID missing");
    e={};e.kind=diag::Kind::Api;e.family=diag::Family::VSB;
    e.callId=4;e.device=7;e.epoch=0;
    check(collector.push(e),"x86 raw VSB missing");
    e={};e.kind=diag::Kind::SourceFailed;
    e.callId=4;e.hresult=-2005530516;
    check(collector.push(e),"failed original HRESULT missing");
  }else {
    diag::Event e{};
    e.kind=diag::Kind::HostConsumed;e.uid=100;
    e.dispatch=diag::Dispatch::Native;
    e.family=diag::Family::Texture;e.device=7;e.epoch=0;
    e.hresult=0;e.success=true;
    check(collector.push(e),"x64 Host genuine native mock event missing");
    e={};e.kind=diag::Kind::HostConsumed;e.uid=101;
    e.dispatch=diag::Dispatch::Generic;e.family=diag::Family::PSF;
    e.device=7;e.epoch=0;e.hresult=0;e.success=true;
    check(collector.push(e),"x64 Host generic event missing");
  }
  collector.sealAfterQuiescence();
  const auto data=diag::writeAfterQuiescence(
    collector,host,"ldb-pscs-c53-host+533f4412f90eedb3",
    "21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86",
    "originalM93diag0001",901,902);
  std::ofstream out(file,std::ios::binary|std::ios::trunc);
  if(!out)throw std::runtime_error("diagnostic output unavailable");
  out<<data;
  if(!out)throw std::runtime_error("typed diagnostic JSONL write failure");
  // Default OFF is fully inert, and overflow makes a report incomplete.
  diag::Capture<2> off;
  diag::Event none{};
  check(!off.push(none),"default-off unexpectedly recorded source");
  off.sealAfterQuiescence();
  check(off.copyAfterSeal().empty(),"default-off source snapshot changed");
  diag::Capture<2> over(true);
  check(over.push(none)&&over.push(none)&&!over.push(none),
        "bounded source journal overflow wasn't visible");
  over.sealAfterQuiescence();
  bool rejected=false;
  try{(void)over.copyAfterSeal();}
  catch(const std::exception&){rejected=true;}
  check(rejected,"truncated source journal was mistaken for complete data");
  // Source calls may arrive on multiple threads; the event journal permits
  // concurrent producer writes without heap, formatting or source locks.
  diag::Capture<128> parallel(true);
  auto producer=[&parallel](uint32_t offset) {
    for(uint32_t k=0;k<20;k++) {
      diag::Event x{};
      x.kind=diag::Kind::Api;x.callId=offset+k;
      x.family=diag::Family::VSF;x.device=7;
      if(!parallel.push(x))throw std::runtime_error("parallel journal full");
    }
  };
  std::thread p1(producer,1),p2(producer,100);
  p1.join();p2.join();
  parallel.sealAfterQuiescence();
  const auto events=parallel.copyAfterSeal();
  check(events.size()==40&&parallel.dropped()==0,
        "concurrent original Client source journal lost event");
  for(uint32_t i=0;i<events.size();i++)
    check(events[i].seq==i+1,"cross-thread source event sequence not complete");
  std::cout<<"S2_M93_REAL_MSVC_TYPED_DIAGNOSTIC_SEAM_DEFAULT_OFF_OVERFLOW_CONCURRENT_PASS"
           <<" role="<<(host?"x64_host":"x86_client")
           <<" events="<<(host?2:9)
           <<" file="<<file<<"\n";
}

int main(int argc,char** argv) {
  try {
    if(argc==3&&std::string(argv[1])=="diag-client"){diagnostic(argv[2],false);return 0;}
    if(argc==3&&std::string(argv[1])=="diag-host"){diagnostic(argv[2],true);return 0;}
    if(argc==2&&std::string(argv[1])=="bench"){bench(false);return 0;}
    if(argc==2&&std::string(argv[1])=="bench-reverse"){bench(true);return 0;}
    if(argc!=3)throw std::runtime_error("usage: encode|decode directoryprefix");
    if(std::string(argv[1])=="encode")encode(argv[2]);
    else if(std::string(argv[1])=="decode")decode(argv[2]);
    else throw std::runtime_error("unknown fixture mode");
    return 0;
  } catch(const std::exception& e) {
    std::cerr<<"S2_M93_FAIL_CLOSED "<<e.what()<<"\n";
    return 1;
  }
}

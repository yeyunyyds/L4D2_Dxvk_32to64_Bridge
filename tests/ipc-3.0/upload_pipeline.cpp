// SPDX-License-Identifier: MIT
// Copyright (c) 2026 yeyunyyds.
// Synthetic host preparation experiment; uses the frozen production pool/core.
// No D3D9 calls, no changes to the actual production resource lifetime.
#include "ipc_full/upload_pool.h"
#include <condition_variable>
#include <cstdio>
#include <memory>
#include <thread>
#ifndef _WIN32
#include <ctime>
#endif
using namespace ldb_ipc_v2;
using namespace ldb_full;
void require(bool ok, const char* why) { if (!ok) throw std::runtime_error(why); }
uint64_t ns() {
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count());
}
uint64_t processCpuNs() {
#ifdef _WIN32
  FILETIME a{}, b{}, k{}, u{};
  require(GetProcessTimes(GetCurrentProcess(), &a, &b, &k, &u) != FALSE, "process CPU clock");
  return (((uint64_t(k.dwHighDateTime)<<32)|k.dwLowDateTime) +
    ((uint64_t(u.dwHighDateTime)<<32)|u.dwLowDateTime))*100;
#else
  timespec t{}; require(clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t)==0, "process CPU clock");
  return uint64_t(t.tv_sec)*1000000000 + uint64_t(t.tv_nsec);
#endif
}
struct Job {
  Descriptor desc{};
  const uint8_t* source = nullptr;
  uint32_t seq = 0;
  bool valid = false;
};
class Prep {
  std::vector<Job>& jobs;
  const std::vector<uint8_t>& payload;
  std::vector<uint8_t> staging;
  std::vector<std::thread> workers;
  std::mutex mutex;
  std::condition_variable ready, finished;
  std::atomic<uint32_t> next{0};
  uint32_t count = 0, pending = 0, epoch = 0;
  bool stopping = false, copy;
  void work(uint32_t i) {
    auto& j = jobs[i];
    const uint8_t* data = j.source;
    const size_t bytes = payload.size();
    if (copy) {
      auto* dest = staging.data() + size_t(i)*bytes;
      std::memcpy(dest, data, bytes);
      data = dest;
    }
    j.valid = data[0] == uint8_t(j.seq) && data[bytes-1] == uint8_t(j.seq >> 8)
      && std::memcmp(data+1,payload.data()+1,bytes-2)==0;
  }
  void worker() {
    uint32_t seen = 0;
    std::unique_lock<std::mutex> lock(mutex);
    while (true) {
      ready.wait(lock,[&]{ return stopping || epoch != seen; });
      if (stopping) return;
      seen = epoch;
      const uint32_t n = count;
      lock.unlock();
      for (;;) {
        uint32_t i = next.fetch_add(1,std::memory_order_relaxed);
        if (i >= n) break;
        work(i);
      }
      lock.lock();
      if (--pending == 0) finished.notify_one();
    }
  }
  void stop() {
    { std::lock_guard<std::mutex> lock(mutex); stopping=true; }
    ready.notify_all();
    for (auto& t:workers) if(t.joinable()) t.join();
  }
public:
  Prep(std::vector<Job>& j, const std::vector<uint8_t>& p, uint32_t window, uint32_t threads, bool doCopy)
    : jobs(j),payload(p),staging(doCopy ? size_t(window)*p.size() : 0),copy(doCopy) {
    try { for(uint32_t i=0;i<threads;++i) workers.emplace_back([this]{worker();}); }
    catch (...) { stop(); throw; }
  }
  ~Prep(){ stop(); }
  void run(uint32_t n) {
    if (workers.empty() || n == 1) {
      for(uint32_t i=0;i<n;++i) work(i);
      return;
    }
    std::unique_lock<std::mutex> lock(mutex);
    count=n; pending=static_cast<uint32_t>(workers.size()); next.store(0,std::memory_order_relaxed); ++epoch;
    ready.notify_all();
    finished.wait(lock,[&]{return pending==0;});
  }
  size_t stagingBytes() const { return staging.size(); }
};

int main(int argc,char** argv) {
  std::unique_ptr<Channel> c;
  try {
    require(argc==9,"role session mode count size poolMiB window batch");
    const std::string role=argv[1],name=std::string("pscs-upload-")+argv[2],mode=argv[3];
    const bool client=role=="client";
    require(client||role=="host","role");
    require(mode=="direct"||mode=="serial"||mode=="parallel2"||mode=="parallel4","mode");
    auto arg=[&](int i){ auto v=std::stoull(argv[i]);require(v<=UINT32_MAX,"argument range");return uint32_t(v); };
    const uint32_t count=arg(4), bytes=arg(5), mib=arg(6), window=arg(7), batch=arg(8);
    require(count && bytes>=512 && bytes<=1024*1024 && mib>=2 && mib<=32 &&
      window>=1 && window<=32 && batch>=1 && batch<=32,"limits");
    const uint32_t budget=mib*1024*1024;
    Config cfg;cfg.blockCount=64;cfg.blockBytes=4096;
    cfg.build[0]^=0x50555032u; // isolated fixture, never attach to the game
    const auto setup=milliseconds();
    while(!c) {
      try { c.reset(new Channel(name+"-cmd",cfg,client)); }
      catch(...) {
        if(client||milliseconds()-setup>5000) throw;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
      }
    }
    UploadPool pool(name+"-pool",budget,client,cfg);
    require(bytes<=pool.capacity(),"pool size");
    std::vector<uint8_t> payload(bytes);
    for(uint32_t i=0;i<bytes;++i) payload[i]=uint8_t(i*17u+91u);
    const volatile uint8_t* mapped=pool.base();
    for(uint32_t i=0;i<pool.capacity();i+=4096) (void)mapped[i];
    const volatile uint8_t* control=reinterpret_cast<const volatile uint8_t*>(&c->shared());
    for(uint32_t i=0;i<c->bytes();i+=4096) (void)control[i];
    std::vector<Job> jobs(client ? 0 : window);
    std::unique_ptr<Prep> prep;
    std::unique_ptr<Reader> reader;
    std::unique_ptr<Writer> writer;
    if(client) {
      writer.reset(new Writer(*c,5000,128));
      const uint64_t start=milliseconds();
      while(!c->shared().cold.consumerPid.load(std::memory_order_acquire)) {
        require(milliseconds()-start<5000,"host startup"); pauseCpu();
      }
    } else {
      const uint32_t threads=mode=="parallel2"?2u:mode=="parallel4"?4u:0u;
      prep.reset(new Prep(jobs,payload,window,threads,mode!="direct"));
      reader.reset(new Reader(*c,5000,128));
    }
    uint64_t allocWaitNs=0,allocWaits=0,prepNs=0,groups=0,groupItems=0;
    uint32_t seen=0,used=0,retired=0;
    const auto cpu0=processCpuNs(),start=ns();
    if(client) {
      for(uint32_t seq=0;seq<count;++seq) {
        Descriptor d{};
        if(!pool.allocate(bytes,d)) {
          require(writer->flush()==Result::Success,"flush on pool pressure");
          const auto t=ns();++allocWaits;
          Metrics metrics;bool allocated=false;
          auto result=c->wait(true,[&]{
            return !c->healthy(std::memory_order_seq_cst) ||
              c->shared().cold.consumerClosed.load(std::memory_order_seq_cst) ||
              allocated || (allocated=pool.allocate(bytes,d));
          },5000,128,c->shared().cold.consumerPid.load(),metrics);
          allocWaitNs+=ns()-t;
          require(result==Result::Success&&allocated&&c->healthy(),"upload credit");
        }
        auto* dest=pool.pointer(d);std::memcpy(dest,payload.data(),bytes);
        dest[0]=uint8_t(seq);dest[bytes-1]=uint8_t(seq>>8);d.bytes=bytes;
        auto cmd=writer->begin(5,0,seq,16);
        require(cmd.valid()&&cmd.scalar(d.slot)&&cmd.scalar(d.generation)&&
          cmd.scalar(d.offset)&&cmd.scalar(d.bytes),"descriptor encode");
        pool.publish(d);
        require(cmd.finish((seq+1)%batch==0)==Result::Success,"descriptor publish");
      }
      require(writer->flush()==Result::Success,"last flush");
    } else {
      auto drain=[&] {
        if(!used)return;
        const auto t=ns();prep->run(used);prepNs+=ns()-t;++groups;groupItems+=used;
        // The ordered owner, never a worker, validates and releases leases.
        for(uint32_t i=0;i<used;++i) {
          require(jobs[i].valid&&jobs[i].seq==retired,"ordered prepared result");
          require(pool.release(jobs[i].desc),"lease release");
          ++retired;
        }
        used=0;require(c->notifyCredits(),"upload credits notify");
      };
      while(seen<count) {
        require(reader->consume([&](Message& msg){
          Descriptor d{};
          if(msg.header.command!=5||msg.header.uid!=seen||seen>=count||
            !msg.scalar(d.slot)||!msg.scalar(d.generation)||!msg.scalar(d.offset)||
            !msg.scalar(d.bytes)||d.bytes!=bytes||!msg.complete())return false;
          if(used==window) drain();
          jobs[used++]={d,pool.acquire(d),seen,false};++seen;
          if(used==window)drain();
          return true;
        })==Result::Success,"descriptor consume");
        // Never wait for another publication while retaining a partial group:
        // a full pool may require these leases to be released first.
        if(c->shared().producer.published.load(std::memory_order_acquire)==
          c->shared().consumer.completed.load(std::memory_order_acquire))drain();
      }
      drain();require(retired==count,"all leases retired");
    }
    const uint64_t submitted=ns();
    if(client) {
      Metrics metrics;
      auto result=c->wait(true,[&]{
        return c->shared().cold.consumerClosed.load(std::memory_order_seq_cst) ||
          !c->healthy(std::memory_order_seq_cst);
      },5000,128,c->shared().cold.consumerPid.load(),metrics);
      require(result==Result::Success&&c->healthy()&&
        c->shared().producer.published.load()==c->shared().consumer.completed.load(),"host completion");
    } else reader.reset(); // closed only after all preparation and ordered release
    const uint64_t end=ns(),cpu=processCpuNs()-cpu0;
    std::printf("{\"role\":\"%s\",\"bits\":%u,\"count\":%u,\"bytes\":%u,\"wall_ns\":%llu,"
      "\"complete_ns\":%llu,\"process_cpu_ns\":%llu,\"alloc_wait_ns\":%llu,\"alloc_waits\":%llu,"
      "\"prep_ns\":%llu,\"groups\":%llu,\"group_items\":%llu,\"mapping_bytes\":%u,\"host_staging_bytes\":%llu}\n",
      role.c_str(),unsigned(sizeof(void*)*8),count,bytes,
      (unsigned long long)(submitted-start),(unsigned long long)(end-start),(unsigned long long)cpu,
      (unsigned long long)allocWaitNs,(unsigned long long)allocWaits,(unsigned long long)prepNs,
      (unsigned long long)groups,(unsigned long long)groupItems,budget+c->bytes(),
      (unsigned long long)(prep?prep->stagingBytes():0));
    return 0;
  } catch(const std::exception& e) {
    if(c)c->fault(Fault::Handler);
    std::fprintf(stderr,"PSCS_UPLOAD_FAIL %s\n",e.what());return 1;
  }
}

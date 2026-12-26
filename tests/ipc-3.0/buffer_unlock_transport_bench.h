// SPDX-License-Identifier: MIT
// Candidate 28 — real production IPC Client/Host serialization comparison.
// This is a transport fixture, NOT a D3D9 backend or full LockableBuffer test.
// Existing production buffer contract suite covers Lock/Unlock alias and bytes.
#pragma once
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

inline uint32_t bufferBenchOption(const char* key, uint32_t fallback,
                                  uint32_t low, uint32_t high) {
  const auto* value=std::getenv(key);
  if(!value)return fallback;
  char* end=nullptr;
  const auto n=std::strtoul(value,&end,10);
  require(end && *end=='\0' && n>=low && n<=high,"invalid buffer benchmark option");
  return static_cast<uint32_t>(n);
}
inline void bufferUnlockTransportBench() {
  constexpr uint32_t resource=77u;
  const auto payloadBytes=bufferBenchOption("LDB_PSCS_BUFFER_BYTES",64,16,4096);
  const auto count=bufferBenchOption("LDB_PSCS_BUFFER_COUNT",12003,100,50000);
  const auto variant=bufferBenchOption("LDB_PSCS_BUFFER_PACKED",1,0,1);
  std::vector<uint8_t> bytes(payloadBytes);
  for(uint32_t k=0;k<payloadBytes;++k)bytes[k]=static_cast<uint8_t>((k*37u+payloadBytes*13u)&0xffu);
  ULONG64 cycles0=0,cycles1=0;
  require(QueryThreadCycleTime(GetCurrentThread(),&cycles0)!=0,"cycles begin");
  const auto t0=std::chrono::steady_clock::now();
#ifdef REMIX_BRIDGE_CLIENT
  for(uint32_t i=0;i<count;++i) {
    const auto command=i&1u?Commands::IDirect3DIndexBuffer9_Unlock:
                            Commands::IDirect3DVertexBuffer9_Unlock;
    const uint32_t offset=(i%8u)*4u;
    const uint32_t flags=i%3u==0 ? D3DLOCK_DISCARD :
                         i%3u==1 ? D3DLOCK_NOOVERWRITE : 0u;
    ldb_c32::ApiEntryScope entry;
    if(variant) {
      Device::Command c(command,resource,0,
        bridge_data::payload(payloadBytes,bytes.data(),offset,payloadBytes,flags));
      require(c.finish()==Result::Success,"packed VB upload");
    } else {
      Device::Command c(command,resource);
      c.send_many(offset,payloadBytes,flags);
      c.send_data(payloadBytes,bytes.data());
      require(c.finish()==Result::Success,"incremental VB upload");
    }
  }
  require(Device::flushCommands(),"buffer benchmark final flush");
#else
  for(uint32_t i=0;i<count;++i) {
    const auto command=i&1u?Commands::IDirect3DIndexBuffer9_Unlock:
                            Commands::IDirect3DVertexBuffer9_Unlock;
    require(Device::waitForCommand(Commands::Bridge_Any,5000)==Result::Success,
            "buffer upload Host wait");
    const auto h=Device::pop_front();
    require(h.command==command&&h.pHandle==resource,"buffer upload opcode/order");
    require(Device::get_data()==i,"buffer upload UID");
    const auto packet=Device::get_packet<3>(true);
    const uint32_t offset=(i%8u)*4u;
    const uint32_t flags=i%3u==0 ? D3DLOCK_DISCARD :
                         i%3u==1 ? D3DLOCK_NOOVERWRITE : 0u;
    require(packet.fields[0]==offset&&packet.fields[1]==payloadBytes&&
      packet.fields[2]==flags&&packet.bytes==payloadBytes&&packet.data,
      "buffer upload fields/size/flags");
    require(std::memcmp(packet.data,bytes.data(),payloadBytes)==0,
      "buffer upload bytes differ from original");
    Device::end_read_data();
  }
#endif
  const auto submitNs=static_cast<uint64_t>(
    std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::steady_clock::now()-t0).count());
  require(QueryThreadCycleTime(GetCurrentThread(),&cycles1)!=0,"cycles end");
#ifdef REMIX_BRIDGE_CLIENT
  require(Device::waitForCommand(Commands::Bridge_Response,10000)==Result::Success,
          "buffer benchmark completion ack");
  // Bridge_Response has its UID in reply metadata, not in the data stream.
  // Production response fixtures read the payload directly after wait.
  require(Device::get_data()==0xB28B00Fu,"buffer benchmark response body");
  Device::pop_front();
#else
  {Device::Command response(Commands::Bridge_Response);
   response.send_data(0xB28B00Fu);
   require(response.finish()==Result::Success,"buffer benchmark Host ack");}
  require(Device::flushCommands(),"Host reply publish");
#endif
  const auto completeNs=static_cast<uint64_t>(
    std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::steady_clock::now()-t0).count());
  const uint32_t fingerprint=0xB28B00Fu^payloadBytes^count;
  std::printf("PSCS_BUFFER_BENCH {\"role\":\"%s\",\"variant\":\"%s\",\"count\":%u,"
    "\"payload_bytes\":%u,\"fingerprint\":%u,\"submit_wall_ns\":%llu,"
    "\"completion_wall_ns\":%llu,\"thread_cycles\":%llu}\n",
#ifdef REMIX_BRIDGE_CLIENT
    "client",
#else
    "host",
#endif
    variant?"packed":"incremental",count,payloadBytes,fingerprint,
    static_cast<unsigned long long>(submitNs),
    static_cast<unsigned long long>(completeNs),
    static_cast<unsigned long long>(cycles1-cycles0));
  std::fflush(stdout);
}

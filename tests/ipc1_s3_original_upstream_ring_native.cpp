// SPDX-License-Identifier: MIT
// S3 ONLY: compile and execute the UNMODIFIED NVIDIA 9aa74f original
// util_atomiccircularqueue.h and util_circularbuffer.h in a minimal
// sidecar, never inside an LDB/M105 game process.
//
// The sole test shim is bridge/src/tracy/tracy.hpp (missing from the
// pinned vendor tree, but unused by these original queue operations).
// No original IPC source is altered or replaced.
#include <windows.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <exception>
#include <new>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include <cstdio>
namespace Commands {
enum D3D9Command:uint16_t { Bridge_Invalid=0, Bridge_S3_Test=13 };
}
struct Header {
  Commands::D3D9Command command=Commands::Bridge_Invalid;
  uint16_t flags=0;
  uint32_t uid=0;
};
struct GlobalOptions {
  static DWORD getCommandTimeout() noexcept {return 150;}
};
#include "util_circularqueue.h"
#include "util_atomiccircularqueue.h"
#include "util_circularbuffer.h"

namespace bridge_util {
// The ORIGINAL DataQueue's oversize fatal path calls this, but a test must
// never open a UI message box or exit the GitHub runner. The independent
// external test adapter maps the fatal call into an isolated exception.
void Logger::errLogMessageBoxAndExit(const std::string& s) {
  throw std::runtime_error("ORIGINAL_UPSTREAM_OVERSIZE_FATAL: "+s);
}
}
namespace {
using QW=bridge_util::AtomicCircularQueue<Header,bridge_util::Accessor::Writer>;
using QR=bridge_util::AtomicCircularQueue<Header,bridge_util::Accessor::Reader>;
using bridge_util::Result;
void expect(bool success,const char* message) {
  if(!success)throw std::runtime_error(message);
}
Header command(uint32_t uid){return {Commands::Bridge_S3_Test,0,uid};}
void originalCommandAtomicFullAndWrap() {
  constexpr uint32_t capacity=8; // original SPSC has only 7 usable entries
  alignas(128) std::array<unsigned char,2048> shared{};
  const auto bytes=QW::getExtraMemoryRequirements()+capacity*sizeof(Header);
  QW writer("IPC1-S3-Command",shared.data(),bytes,capacity);
  QR reader("IPC1-S3-Command",shared.data(),bytes,capacity);
  auto* producerIndex=reinterpret_cast<std::atomic<uint32_t>*>(
      shared.data()+128);
  expect(producerIndex->is_lock_free(),"original command producer index");
  for(uint32_t uid=1;uid<capacity;++uid)
    expect(writer.push(command(uid))==Result::Success,
           "original SPSC initial capacity N-1");
  expect(writer.push(command(99))==Result::Failure,
         "original atomic queue must time out with 7/8 occupied");
  Result status=Result::Failure;
  for(uint32_t uid=1;uid<capacity;++uid) {
    Header got=reader.pull(status,200);
    expect(status==Result::Success && got.uid==uid,
           "original atomic full queue response order");
  }
  expect(reader.isEmpty(),"original atomic drained empty");
  uint32_t prev=producerIndex->load(std::memory_order_acquire);
  bool actualWrap=false;
  for(uint32_t uid=capacity;uid<2000;++uid) {
    expect(writer.push(command(uid))==Result::Success,
           "original push after credit returned");
    auto next=producerIndex->load(std::memory_order_acquire);
    actualWrap=actualWrap || next<prev;
    prev=next;
    Header got=reader.pull(status,200);
    expect(status==Result::Success && got.uid==uid,
           "original wrapped UID strict FIFO");
  }
  expect(actualWrap,"actual shared atomic producer cursor must wrap");
  expect(reader.isEmpty(),"original command empty after 2K wrap");
}
void originalCommandTwoThreadSpsc() {
  constexpr uint32_t capacity=16;
  constexpr uint32_t count=20000;
  alignas(128) std::array<unsigned char,2048> shared{};
  const auto bytes=QW::getExtraMemoryRequirements()+capacity*sizeof(Header);
  QW writer("IPC1-S3-Concurrent",shared.data(),bytes,capacity);
  QR reader("IPC1-S3-Concurrent",shared.data(),bytes,capacity);
  std::atomic<bool> failed{false};
  std::thread producer([&] {
    for(uint32_t uid=1;uid<=count;++uid) {
      if(writer.push(command(uid))!=Result::Success){
        failed.store(true,std::memory_order_release);return;
      }
    }
  });
  std::thread consumer([&] {
    for(uint32_t uid=1;uid<=count;++uid) {
      Result status=Result::Failure;
      Header got=reader.pull(status,1000);
      if(status!=Result::Success || got.uid!=uid) {
        failed.store(true,std::memory_order_release);return;
      }
    }
  });
  producer.join();consumer.join();
  expect(!failed.load() && reader.isEmpty(),
         "actual unmodified NVIDIA SPSC concurrent producer consumer order");
}
void originalDataCircularIndependentWrapAndBlob() {
  constexpr uint32_t words=128;
  alignas(uint32_t) std::array<uint32_t,words> shared{};
  bridge_util::DataQueue writer("IPC1-S3-Data",
      bridge_util::Accessor::Writer,shared.data(),sizeof(shared),0);
  bridge_util::DataQueue reader("IPC1-S3-Data",
      bridge_util::Accessor::Reader,shared.data(),sizeof(shared),0);
  constexpr std::array<uint32_t,14> sizes{
       1,3,4,5,7,13,17,31,63,8,64,33,9,97};
  bool writerWrap=false,readerWrap=false;
  size_t beforeWrite=writer.get_pos(),beforeRead=reader.get_pos();
  for(uint32_t uid=0;uid<400;++uid) {
    const size_t len=sizes[uid%sizes.size()];
    std::vector<uint8_t> data(len);
    for(size_t j=0;j<len;++j)data[j]=uint8_t((uid*31+j*17)&255);
    expect(writer.push(len,data.data())==Result::Success,
           "original NVIDIA DataQueue payload push");
    void* read=nullptr;
    auto pulled=reader.pull(&read);
    expect(pulled==len && read &&
           std::memcmp(read,data.data(),len)==0,
           "original NVIDIA DataQueue payload after wrap");
    const auto afterWrite=writer.get_pos(),afterRead=reader.get_pos();
    writerWrap=writerWrap || afterWrite<beforeWrite;
    readerWrap=readerWrap || afterRead<beforeRead;
    beforeWrite=afterWrite;beforeRead=afterRead;
  }
  expect(writerWrap && readerWrap,
         "both original data producer and reader independent cursor wraps");
  uint8_t* blob=nullptr;
  constexpr size_t len=55;
  expect(writer.begin_blob_push(len,blob)==Result::Success && blob,
         "original begin_blob_push size");
  for(size_t j=0;j<len;++j)blob[j]=uint8_t(j^0x5a);
  writer.end_blob_push();
  void* received=nullptr;
  const auto copied=reader.pull(&received);
  expect(copied==len && received,"original end blob pull");
  for(size_t j=0;j<len;++j)
    expect(static_cast<const uint8_t*>(received)[j]==uint8_t(j^0x5a),
           "original direct blob contents");
}
} // namespace

int main() {
 try {
  originalCommandAtomicFullAndWrap();
  originalCommandTwoThreadSpsc();
  originalDataCircularIndependentWrapAndBlob();
  std::puts("IPC1_S3_UNMODIFIED_NVIDIA_NATIVE_RING_PASS"
            " source_blob_lock=external original_command_capacity_n_minus_one=1"
            " original_command_full_timeout=1 original_command_wrap=1"
            " original_command_concurrent_spsc=1 original_data_write_read_wrap=1"
            " original_begin_blob_push=1 client32_host64_ipc=0"
            " original_d3d9_lock_unlock=0 game_pixels=0");
  return 0;
 } catch(const std::exception& e) {
  std::fprintf(stderr,"IPC1_S3_UNMODIFIED_NVIDIA_NATIVE_RING_FAIL %s\n",e.what());
  return 1;
 }
}

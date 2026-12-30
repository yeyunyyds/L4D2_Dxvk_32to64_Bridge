// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <cstdint>
#include <cstring>
#include <new>
#ifdef _WIN32
#include "host_extension_client_api.h"
#include <cwchar>
#endif

namespace ldb_extension { namespace latest {
// One mapping per producer and topic. Send Endpoint once via Ordered Submit.
// No pointers, handles, variable offsets, or architecture-sized fields on wire.
constexpr uint32_t Magic = 0x3254534c; // LST2
constexpr uint32_t Capacity = 1024;
struct Endpoint {
  uint32_t magic, pid, stampLo, stampHi, serial, channel, type, schema;
};
static_assert(sizeof(Endpoint)==32, "endpoint ABI");
struct Snapshot {
  uint64_t sequence, qpc;
  uint32_t bytes;
  unsigned char payload[Capacity];
};

// Only lock-free, fixed-width native atomics may appear in the mapped page.
// Sequential consistency ties all data-word accesses to both sequence reads.
// Readers never spin and never touch 'out' on failure. Writer contention drops
// the competing publication. Caller controls retries, age and duplicate policy.
struct alignas(8) Page {
  std::atomic<uint64_t> guard{0};
  std::atomic<uint32_t> words[3 + Capacity/4]{};

  bool publish(const void* data, uint32_t bytes, uint64_t qpc) noexcept {
    if (!data || !bytes || bytes>Capacity || !qpc) return false;
    auto g=guard.load();
    if ((g&1) || g==UINT64_MAX-1 || !guard.compare_exchange_strong(g,g+1))
      return false;
    words[0]=bytes;
    words[1]=uint32_t(qpc);
    words[2]=uint32_t(qpc>>32);
    auto src=static_cast<const unsigned char*>(data);
    for (uint32_t i=0;i<bytes;i+=4) {
      uint32_t chunk=0;
      std::memcpy(&chunk,src+i,bytes-i<4 ? bytes-i : 4);
      words[3+i/4]=chunk;
    }
    guard.store(g+2);
    return true;
  }

  bool read(Snapshot& out) const noexcept {
    auto g=guard.load();
    if (!g || (g&1)) return false;
    Snapshot s{};
    s.bytes=words[0];
    if (!s.bytes || s.bytes>Capacity) return false;
    s.sequence=g/2;
    s.qpc=words[1].load() | (uint64_t(words[2].load())<<32);
    for (uint32_t i=0;i<s.bytes;i+=4) {
      uint32_t chunk=words[3+i/4];
      std::memcpy(s.payload+i,&chunk,4);
    }
    if (g!=guard.load()) return false;
    out=s;
    return true;
  }
};
static_assert(std::atomic<uint32_t>::is_always_lock_free &&
              std::atomic<uint64_t>::is_always_lock_free, "native atomics required");
static_assert(sizeof(Page)==1048 && alignof(Page)==8, "shared ABI");
#ifdef _WIN32
static_assert(ldb_extension::Version==2,"Latest requires HEV2 Ordered stream");
class Mapping {
protected:
  Page* page=nullptr;
  // Keep the named section reachable for readers joining after announce().
  HANDLE section=nullptr;
  Mapping()=default;
  Mapping(const Mapping&)=delete;
  Mapping& operator=(const Mapping&)=delete;
  ~Mapping(){ close(); }
  bool bind(const Endpoint& e,bool create) noexcept {
    if (page || e.magic!=Magic || !e.pid || !e.channel || !e.type || !e.schema)
      return false;
    wchar_t name[128];
    if (std::swprintf(name,128,L"Local\\LDB.Latest2.%08x.%08x%08x.%08x.%08x.%08x.%08x",
        e.pid,e.stampHi,e.stampLo,e.serial,e.channel,e.type,e.schema)<0) return false;
    // Writable view even for subscribers: on x86 a 64-bit load may use CMPXCHG8B.
    HANDLE h=create ? CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,
        0,sizeof(Page),name) : OpenFileMappingW(FILE_MAP_WRITE,FALSE,name);
    if (!h) return false;
    if (!create || GetLastError()!=ERROR_ALREADY_EXISTS)
      page=static_cast<Page*>(MapViewOfFile(h,FILE_MAP_WRITE,0,0,sizeof(Page)));
    if (!page) { CloseHandle(h); return false; }
    section=h;
    if (page && create) ::new(page) Page{};
    return page!=nullptr;
  }
public:
  // Stop/join local users before unmapping. Views in other processes stay valid.
  void close() noexcept {
    if (page) UnmapViewOfFile(page);
    page=nullptr;
    if (section) CloseHandle(section);
    section=nullptr;
  }
};

class Publisher final : public Mapping {
  Endpoint e{};
public:
  bool create(uint32_t channel,uint32_t type,uint32_t schema) noexcept {
    LARGE_INTEGER t{};
    static std::atomic<uint32_t> serial{0};
    if (page || !QueryPerformanceCounter(&t)) return false;
    e={Magic,GetCurrentProcessId(),t.LowPart,uint32_t(t.HighPart),++serial,channel,type,schema};
    return bind(e,true);
  }
  // Once, on the render producer thread after Activate. S_OK means enqueued.
  HRESULT announce(ldb_extension::IStream& stream) const {
    return page ? stream.Submit(e.channel,e.type,&e,sizeof(e)) : E_UNEXPECTED;
  }
  // Subsequent updates from an independent input thread never enter the bridge.
  bool publish(const void* data,uint32_t bytes) noexcept {
    LARGE_INTEGER t{};
    return page && QueryPerformanceCounter(&t) &&
           page->publish(data,bytes,uint64_t(t.QuadPart));
  }
};

class Reader final : public Mapping {
public:
  bool open(uint32_t channel,uint32_t type,uint32_t schema,
            const void* data,uint32_t bytes) noexcept {
    if (!data || bytes!=sizeof(Endpoint)) return false;
    Endpoint e{};
    std::memcpy(&e,data,sizeof(e));
    return e.channel==channel && e.type==type && e.schema==schema && bind(e,false);
  }
  bool read(Snapshot& out) const noexcept { return page && page->read(out); }
};
#endif
}}

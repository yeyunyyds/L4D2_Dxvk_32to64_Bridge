// SPDX-License-Identifier: MIT
// M78: ONE x64 Host shutdown snapshot from genuine loaded modified DXVK.
// Never touches Draw, D3D9 COM state, source-size, IPC, v3/v4/v5 ABI or queues.
// S3 DXVK exports are optional/default OFF. Missing export != zero cost.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdint>
#include <sstream>
#include <string>
#include "s3_dxvk_discard_throttle_probe.h"
#include "s3_dxvk_discard_size_bins.h"

namespace ldb_m78_s3 {
using GetThrottle = uint32_t(__cdecl*)(
    ldb_s3_throttle::Snapshot*, uint32_t);
using GetBins = uint32_t(__cdecl*)(
    ldb_s3_bins::Snapshot*, uint32_t);

inline bool requested() noexcept {
  char value[4]{};
  return GetEnvironmentVariableA("LDB_S3_DXVK_DISCARD_THROTTLE",
                                 value,sizeof(value))==1 && value[0]=='1';
}
inline void quoted(std::ostringstream& o,const std::string& s) {
  o << '"';
  for (const unsigned char c : s) {
    if(c=='"' || c==char(92)) {o << char(92) << char(c);continue;}
    if(c<32) {o << "?";continue;}
    o << char(c);
  }
  o << '"';
}
template<size_t N>
inline void array(std::ostringstream& o,const uint64_t (&v)[N]) {
  o << '[';
  for(size_t i=0;i<N;++i) {if(i)o<<',';o<<v[i];}
  o << ']';
}
inline std::string json(HMODULE actualLoadedDxvk,
                        const std::string& session,
                        uint32_t hostPid,uint64_t deviceToken) {
  ldb_s3_throttle::Snapshot throttle{};
  ldb_s3_bins::Snapshot bins{};
  const auto tq=actualLoadedDxvk?reinterpret_cast<GetThrottle>(
    GetProcAddress(actualLoadedDxvk,"LdbDxvkS3ThrottleStatsV1")):nullptr;
  const auto bq=actualLoadedDxvk?reinterpret_cast<GetBins>(
    GetProcAddress(actualLoadedDxvk,"LdbDxvkS3DiscardSizeHistogramV1")):nullptr;
  const bool good=tq && bq &&
    tq(&throttle,uint32_t(sizeof(throttle)))==1 &&
    bq(&bins,uint32_t(sizeof(bins)))==1 &&
    throttle.size==sizeof(throttle) && throttle.version==1 &&
    bins.size==sizeof(bins) && bins.version==1;
  std::ostringstream o;
  o << "{\"schema\":\"ldb.m78.s3.host-dxvk.v1\","
    << "\"source\":\"actual_host_loaded_dxvk_export_at_shutdown\","
    << "\"session_id\":";
  quoted(o,session);
  o << ",\"host_pid\":"<<hostPid<<",\"device_id\":";
  quoted(o,std::to_string(deviceToken));
  o << ",\"probe_requested\":"<<(requested()?"true":"false")
    << ",\"exports_available\":"<<(good?"true":"false");
  // Explicit null when M77 uninstrumented binary or disabled observer.
  if(!good) {
    o << ",\"v5_ingress\":null,\"fence_wait_qpc\":null,"
      << "\"size_bins\":null}";
    return o.str();
  }
  o << ",\"qpc_frequency\":"<<throttle.frequency
    << ",\"v5_ingress\":"<<throttle.v5_ingress
    << ",\"discard_calls\":"<<throttle.discard_calls
    << ",\"discard_resource_bytes\":"<<throttle.discard_buffer_bytes
    << ",\"throttle_calls\":"<<throttle.throttle_calls
    << ",\"soft_flush_requests\":"<<throttle.soft_flush_requests
    << ",\"hard_execute_flush_calls\":"<<throttle.hard_execute_flush_calls
    << ",\"hard_execute_flush_qpc\":"<<throttle.hard_execute_flush_qpc
    << ",\"fence_wait_calls\":"<<throttle.fence_wait_calls
    << ",\"fence_wait_qpc\":"<<throttle.fence_wait_qpc
    << ",\"peak_allocated_including_discard_bytes\":"
    << throttle.peak_allocated_including_discard_bytes
    << ",\"size_bins\":{"
    << "\"discard_calls\":";
  array(o,bins.discard_calls);
  o << ",\"discard_resource_bytes\":";
  array(o,bins.discard_resource_bytes);
  o << ",\"attributed_fence_wait_calls\":";
  array(o,bins.attributed_fence_wait_calls);
  o << ",\"attributed_fence_wait_qpc\":";
  array(o,bins.attributed_fence_wait_qpc);
  o << ",\"max_discard_resource_size_bytes\":"
    << bins.max_discard_resource_size_bytes << "}}";
  return o.str();
}
} // namespace ldb_m78_s3

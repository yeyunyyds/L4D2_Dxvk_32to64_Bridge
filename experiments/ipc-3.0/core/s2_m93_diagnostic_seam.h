// SPDX-License-Identifier: MIT
// S2 M93 independent typed SOURCE/HOST provenance seam, default OFF.
// This is a DROP-IN header, not an injected hook or a new IPC message.
// No COM pointers, host pointers, stream format changes, UID allocation or
// native command suppression. Never format/log while holding Bridge locks.
#pragma once
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <sstream>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <vector>

namespace ldb_s2_m93_diag {
enum class Kind: uint8_t {
  Api=1,Skipped=2,Queued=3,SourceFailed=4,ClientResult=5,HostConsumed=6
};
enum class Family: uint8_t { VSF=1,VSI,VSB,PSF,PSI,PSB,Texture };
enum class Dispatch: uint8_t { Generic=1,Native=2 };
enum class SkipBranch: uint8_t { None=0,VSFloatEarlyA=1,VSFloatEarlyB=2 };
struct Event {
  uint32_t seq=0,callId=0,uid=0,device=0,epoch=0;
  int32_t hresult=0;
  Kind kind=Kind::Api;
  Family family=Family::VSF;
  Dispatch dispatch=Dispatch::Generic;
  SkipBranch skip=SkipBranch::None;
  bool expectsReply=false,success=false;
};
static_assert(std::is_trivially_copyable<Event>::value,
              "source/Host diagnostics must copy scalar values only");
template<size_t Capacity=4096>
class Capture final {
  static_assert(Capacity>=2,"source event capacity too small");
  struct Slot {
    Event event{};
    std::atomic<bool> ready{false};
  };
  std::array<Slot,Capacity> slots_{};
  std::atomic<uint32_t> index_{0}, dropped_{0};
  std::atomic<bool> sealed_{false};
  const bool enabled_;
public:
  explicit Capture(bool enabled=false) noexcept:enabled_(enabled) {}
  Capture(const Capture&)=delete;
  Capture& operator=(const Capture&)=delete;
  bool enabled() const noexcept {return enabled_;}
  // Nonblocking multi-producer event recorder. The original API thread or
  // Device writer lock must NEVER run JSON formatting or call a logger.
  // The caller owns the literal callId from original API entry and the
  // literal UID acquired on completed Generic OR Native publication.
  bool push(Event value) noexcept {
    if(!enabled_||sealed_.load(std::memory_order_acquire))return false;
    const uint32_t idx=index_.fetch_add(1,std::memory_order_acq_rel);
    if(idx>=Capacity){
      dropped_.fetch_add(1,std::memory_order_relaxed);
      return false; // overflow makes WHOLE provenance report incomplete
    }
    value.seq=idx+1; // capture order, NEVER cross-process execution order
    slots_[idx].event=value;
    slots_[idx].ready.store(true,std::memory_order_release);
    return true;
  }
  // Only seal after all original source/Host producers are QUIESCENT;
  // otherwise a late flight is incomplete and must fail closed.
  void sealAfterQuiescence() noexcept {
    sealed_.store(true,std::memory_order_release);
  }
  uint32_t dropped() const noexcept {
    return dropped_.load(std::memory_order_acquire);
  }
  std::vector<Event> copyAfterSeal() const {
    if(!enabled_)return {};
    if(!sealed_.load(std::memory_order_acquire))
      throw std::runtime_error("S2 M93 source/Host capture not sealed");
    if(dropped()!=0)
      throw std::runtime_error("S2 M93 provenance incomplete: event overflow");
    const uint32_t n=index_.load(std::memory_order_acquire);
    if(n>Capacity)
      throw std::runtime_error("S2 M93 provenance overflow");
    std::vector<Event> output;output.reserve(n);
    for(uint32_t i=0;i<n;i++) {
      if(!slots_[i].ready.load(std::memory_order_acquire))
        throw std::runtime_error("S2 M93 concurrent source event not committed");
      output.push_back(slots_[i].event);
    }
    return output;
  }
};
inline const char* family(Family f) {
  switch(f) {
    case Family::VSF:return "vsF";
    case Family::VSI:return "vsI";
    case Family::VSB:return "vsB";
    case Family::PSF:return "psF";
    case Family::PSI:return "psI";
    case Family::PSB:return "psB";
    case Family::Texture:return "tex";
  }
  throw std::runtime_error("S2 M93 unknown typed original setter");
}
inline const char* route(Dispatch d) {
  switch(d) {
    case Dispatch::Generic:return "generic";
    case Dispatch::Native:return "native";
  }
  throw std::runtime_error("S2 M93 unknown actual source route");
}
inline const char* skip(SkipBranch b) {
  switch(b) {
    case SkipBranch::VSFloatEarlyA:return "VS_FLOAT_EARLY_A";
    case SkipBranch::VSFloatEarlyB:return "VS_FLOAT_EARLY_B";
    default:break;
  }
  throw std::runtime_error("S2 M93 only two source-confirmed preexisting VSF skips");
}
inline bool safeIdentifier(const std::string& value,bool allowPlus=false) {
  if(value.size()<8||value.size()>128)return false;
  for(char c:value)
    if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||
         (c>='0'&&c<='9')||c=='_'||c=='-'||
         (allowPlus&&c=='+')))return false;
  return true;
}
// Call ONLY from an independent post-quiescence evidence exporter.
// The real source build ID, loaded DXVK SHA, and Host session GUID
// MUST be supplied from source-locked M receipts, not guessed.
inline std::string header(const std::string& role,
    const std::string& build,const std::string& sha,
    const std::string& session,uint32_t clientPid,uint32_t hostPid) {
  if((role!="client"&&role!="host")||!safeIdentifier(build,true)||
     !safeIdentifier(sha)||sha.size()!=64||!safeIdentifier(session)||
     !clientPid||!hostPid)
    throw std::runtime_error("S2 M93 incomplete/unsafe provenance identity");
  std::ostringstream o;
  o<<"{\"kind\":\"header\",\"schema\":\"ldb.s2.m93.true-provenance.v1\""
   <<",\"role\":\""<<role<<"\",\"source_build_id\":\""<<build
   <<"\",\"dxvk_sha256\":\""<<sha<<"\",\"session_id\":\""<<session
   <<"\",\"client_pid\":"<<clientPid<<",\"host_pid\":"<<hostPid<<"}\n";
  return o.str();
}
inline std::string json(const Event& e,bool actualHost) {
  std::ostringstream o;
  o<<"{\"seq\":"<<e.seq<<",\"kind\":\"";
  switch(e.kind) {
    case Kind::Api:
      if(actualHost)throw std::runtime_error("Host cannot emit Client raw API");
      o<<"api\",\"call_id\":"<<e.callId<<",\"family\":\""<<family(e.family)
       <<"\",\"device\":"<<e.device<<",\"epoch\":"<<e.epoch;break;
    case Kind::Skipped:
      if(actualHost||e.family!=Family::VSF)
        throw std::runtime_error("unproven Host/Client skip");
      o<<"skip\",\"call_id\":"<<e.callId<<",\"branch\":\""<<skip(e.skip)
       <<"\",\"hresult\":"<<e.hresult;break;
    case Kind::Queued:
      if(actualHost)throw std::runtime_error("Host cannot claim Client queued");
      o<<"queued\",\"call_id\":"<<e.callId<<",\"uid\":"<<e.uid
       <<",\"dispatch\":\""<<route(e.dispatch)
       <<"\",\"device\":"<<e.device<<",\"epoch\":"<<e.epoch
       <<",\"expects_reply\":"<<(e.expectsReply?"true":"false");break;
    case Kind::SourceFailed:
      if(actualHost)throw std::runtime_error("Host cannot claim Client failure");
      o<<"source_failed\",\"call_id\":"<<e.callId
       <<",\"hresult\":"<<e.hresult;break;
    case Kind::ClientResult:
      if(actualHost)throw std::runtime_error("Host cannot invent source reply");
      o<<"client_result\",\"uid\":"<<e.uid
       <<",\"hresult\":"<<e.hresult;break;
    case Kind::HostConsumed:
      if(!actualHost)throw std::runtime_error("Client cannot claim Host consumed");
      o<<"host_consumed\",\"uid\":"<<e.uid
       <<",\"dispatch\":\""<<route(e.dispatch)<<"\",\"family\":\""
       <<family(e.family)<<"\",\"device\":"<<e.device<<",\"epoch\":"
       <<e.epoch<<",\"hresult\":"<<e.hresult
       <<",\"success\":"<<(e.success?"true":"false");break;
    default:throw std::runtime_error("S2 M93 unknown event kind");
  }
  o<<"}\n";
  return o.str();
}
template<size_t N>
inline std::string writeAfterQuiescence(const Capture<N>& source,bool host,
      const std::string& build,const std::string& sha,
      const std::string& session,uint32_t clientPid,uint32_t hostPid) {
  // No actual log formatter exists on the game/command writer hot path.
  // Throws rather than writing partial evidence after overflow/drop.
  const auto records=source.copyAfterSeal();
  std::string out=header(host?"host":"client",build,sha,session,
                         clientPid,hostPid);
  for(const Event& e:records)out+=json(e,host);
  return out;
}
} // namespace ldb_s2_m93_diag

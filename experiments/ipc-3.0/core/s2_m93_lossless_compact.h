// SPDX-License-Identifier: MIT
// S2 M93 experimental lossless x86->x64 compact-command envelope.
// Not the Bridge ABI. Not a state command suppressor. Requires the original
// writer order and retains EVERY opcode, UID, reply payload and Reset epoch.
// Never transports a pointer across 32->64 and never changes HRESULT.
// An independently compiled x64 peer must verify the exact decoded bytes.
#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <vector>

namespace ldb_s2_m93 {
enum class Op: uint8_t {
  VSF=1,VSI=2,VSB=3,PSF=4,PSI=5,PSB=6,Texture=7,
  Draw=8,Present=9,Get=10,StateBlockCapture=11,StateBlockApply=12,
  Reset=13,ResourceDestroy=14,ResourceRecreate=15,Reply=16,
  Unknown=17,DeviceLost=18
};
struct Record {
  Op op=Op::Unknown;
  uint32_t uid=0,device=0,epoch=0;
  std::vector<uint8_t> payload;  // exact command or reply bytes, never COM*
};
struct Stats {
  uint64_t commands=0,raw=0,references=0;
  uint64_t inputBytes=0,compactBytes=0;
  uint64_t payloadBytes=0,barrierCommands=0;
};
// Wire record = mode:uint8, opcode:uint8, UID:u32, device:u32,
// epoch:u32, payload_len:u16, checksum:u32, payload:[] or ref_slot:u8.
// All integers explicitly little endian, 20 fixed header bytes.
// Checksum covers FULL original logical Record including referenced bytes.
// Original comparison envelope is mode=0 for EVERY record, and is byte for
// byte equal to a completely literal candidate (including checksum).
constexpr size_t HeaderBytes=20,Slots=16,SlotPayloadMax=512;
constexpr size_t MaxPayload=16384;
inline bool validOp(Op op) noexcept {
  return static_cast<uint8_t>(op)>=1&&static_cast<uint8_t>(op)<=18;
}
inline bool barrier(Op op) noexcept {
  switch(op) {
    case Op::Draw:case Op::Present:case Op::Get:
    case Op::StateBlockCapture:case Op::StateBlockApply:
    case Op::Reset:case Op::ResourceDestroy:case Op::ResourceRecreate:
    case Op::Reply:case Op::Unknown:case Op::DeviceLost:return true;
    default:return false;
  }
}
inline bool cacheable(Op op) noexcept {
  return static_cast<uint8_t>(op)<=7&&validOp(op);
}
inline void u16(std::vector<uint8_t>& b,uint16_t v) {
  b.push_back(uint8_t(v));b.push_back(uint8_t(v>>8));
}
inline void u32(std::vector<uint8_t>& b,uint32_t v) {
  for(unsigned i=0;i<4;i++)b.push_back(uint8_t(v>>(8*i)));
}
inline uint16_t read16(const uint8_t* p) noexcept {
  return uint16_t(p[0])|(uint16_t(p[1])<<8);
}
inline uint32_t read32(const uint8_t* p) noexcept {
  return uint32_t(p[0])|(uint32_t(p[1])<<8)|
         (uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);
}
inline uint32_t fnv(uint32_t h,uint8_t value) noexcept {
  return (h^value)*uint32_t(16777619u);
}
inline uint32_t checksum(const Record& r) noexcept {
  uint32_t h=2166136261u;
  h=fnv(h,static_cast<uint8_t>(r.op));
  for(uint32_t word: {r.uid,r.device,r.epoch,static_cast<uint32_t>(r.payload.size())})
    for(unsigned i=0;i<4;i++)h=fnv(h,uint8_t(word>>(8*i)));
  for(uint8_t b:r.payload)h=fnv(h,b);
  return h;
}
inline bool same(const Record& a,const Record& b) noexcept {
  return a.op==b.op&&a.uid==b.uid&&a.device==b.device&&
         a.epoch==b.epoch&&a.payload==b.payload;
}
struct Slot {
  bool live=false;
  uint8_t op=0;
  uint32_t device=0,epoch=0;
  uint16_t size=0;
  std::array<uint8_t,SlotPayloadMax> bytes{};
};
class Dictionary {
  std::array<Slot,Slots> slots_{};
  uint8_t next_=0;
protected:
  void resetDictionary() noexcept {
    for(auto& slot:slots_)slot.live=false;
    next_=0;
  }
  int match(const Record& r) const noexcept {
    if(!cacheable(r.op)||r.payload.size()<32||
       r.payload.size()>SlotPayloadMax)return -1;
    for(size_t i=0;i<slots_.size();i++) {
      const auto& slot=slots_[i];
      if(slot.live && slot.op==static_cast<uint8_t>(r.op) &&
         slot.device==r.device&&slot.epoch==r.epoch&&
         slot.size==r.payload.size() &&
         std::memcmp(slot.bytes.data(),r.payload.data(),slot.size)==0)
        return static_cast<int>(i);
    }
    return -1;
  }
  void insert(const Record& r) noexcept {
    if(!cacheable(r.op)||r.payload.size()<32||
       r.payload.size()>SlotPayloadMax)return;
    auto& slot=slots_[next_];
    slot.live=true;slot.op=static_cast<uint8_t>(r.op);
    slot.device=r.device;slot.epoch=r.epoch;
    slot.size=static_cast<uint16_t>(r.payload.size());
    std::memcpy(slot.bytes.data(),r.payload.data(),slot.size);
    next_=uint8_t((next_+1u)%Slots);
  }
  bool fetch(uint8_t index,const Record& r,std::vector<uint8_t>& out) const {
    if(index>=Slots)return false;
    const auto& s=slots_[index];
    if(!s.live || s.op!=static_cast<uint8_t>(r.op) ||
       s.device!=r.device||s.epoch!=r.epoch ||
       s.size!=r.payload.size())return false;
    out.assign(s.bytes.begin(),s.bytes.begin()+s.size);
    return true;
  }
};
inline void emitHeader(std::vector<uint8_t>& out,
                       const Record& r,uint8_t mode) {
  out.push_back(mode);
  out.push_back(static_cast<uint8_t>(r.op));
  u32(out,r.uid);u32(out,r.device);u32(out,r.epoch);
  u16(out,static_cast<uint16_t>(r.payload.size()));
  u32(out,checksum(r));
}
inline void verifyRecord(const Record& r) {
  if(!validOp(r.op)||r.payload.size()>MaxPayload)
    throw std::runtime_error("S2 M93 invalid opcode/payload");
  if(r.op==Op::Reply&&r.payload.size()!=4)
    throw std::runtime_error("S2 M93 reply must contain exact 4-byte HRESULT");
}
inline void literal(std::vector<uint8_t>& dst,const Record& r) {
  verifyRecord(r);
  emitHeader(dst,r,0);
  dst.insert(dst.end(),r.payload.begin(),r.payload.end());
}
class Encoder:private Dictionary {
  Stats stats_{};
public:
  Stats stats() const noexcept{return stats_;}
  void push(const Record& r,std::vector<uint8_t>& out) {
    verifyRecord(r);
    // Work exclusively in a local output packet before changing dictionary.
    // A failed allocation cannot create an unpaired dictionary mutation.
    std::vector<uint8_t> frame;
    frame.reserve(HeaderBytes+r.payload.size());
    const int slot=match(r);
    const bool ref=slot>=0;
    emitHeader(frame,r,ref?1u:0u);
    if(ref)frame.push_back(static_cast<uint8_t>(slot));
    else frame.insert(frame.end(),r.payload.begin(),r.payload.end());
    out.insert(out.end(),frame.begin(),frame.end());
    if(!ref)insert(r);
    if(barrier(r.op))resetDictionary();
    stats_.commands++;
    stats_.inputBytes+=HeaderBytes+r.payload.size();
    stats_.compactBytes+=frame.size();
    stats_.payloadBytes+=r.payload.size();
    stats_.raw+=!ref;stats_.references+=ref;stats_.barrierCommands+=barrier(r.op);
  }
};
class Decoder:private Dictionary {
  Stats stats_{};
public:
  Stats stats() const noexcept{return stats_;}
  std::vector<Record> decode(const std::vector<uint8_t>& bytes) {
    // No partial records leave this API on malformed stream; callers must
    // discard ALL decoded commands if an exception fires. Per-session
    // dictionary is single-use: start from an explicit epoch.
    resetDictionary();
    stats_={};
    std::vector<Record> records;
    size_t pos=0;
    while(pos<bytes.size()) {
      if(bytes.size()-pos<HeaderBytes)
        throw std::runtime_error("S2 M93 truncated original framing");
      const uint8_t* h=bytes.data()+pos;
      const uint8_t mode=h[0];
      Record r{};
      r.op=static_cast<Op>(h[1]);
      r.uid=read32(h+2);
      r.device=read32(h+6);
      r.epoch=read32(h+10);
      const size_t count=read16(h+14);
      const uint32_t hash=read32(h+16);
      if(mode>1||!validOp(r.op)||count>MaxPayload)
        throw std::runtime_error("S2 M93 unknown frame mode/op/payload bound");
      pos+=HeaderBytes;
      r.payload.resize(count);
      if(mode==0) {
        if(count>bytes.size()-pos)
          throw std::runtime_error("S2 M93 incomplete original payload");
        if(count)std::memcpy(r.payload.data(),bytes.data()+pos,count);
        pos+=count;
      }else{
        if(pos>=bytes.size())
          throw std::runtime_error("S2 M93 missing dictionary index");
        std::vector<uint8_t> prior;
        const uint8_t index=bytes[pos++];
        if(!fetch(index,r,prior))
          throw std::runtime_error("S2 M93 stale/cross-epoch dictionary pointer");
        r.payload.swap(prior);
      }
      verifyRecord(r);
      if(hash!=checksum(r))
        throw std::runtime_error("S2 M93 command semantic checksum mismatch");
      if(mode==0)insert(r);
      if(barrier(r.op))resetDictionary();
      stats_.commands++;stats_.raw+=mode==0;stats_.references+=mode==1;
      stats_.inputBytes+=HeaderBytes+r.payload.size();
      stats_.compactBytes+=HeaderBytes+(mode==0?count:1);
      stats_.payloadBytes+=r.payload.size();stats_.barrierCommands+=barrier(r.op);
      records.emplace_back(std::move(r));
    }
    return records;
  }
};
} // namespace ldb_s2_m93

// SPDX-License-Identifier: MIT
// S2 incremental original cursor/ordinal gate + M-owned source Receipts.
// The resource creation ACK here is SIMULATED (confirmedCreate true), not a
// real original reply. The important part is binding the actual M-owned
// source receipt resolver to the direct M100 typed writer and verifying that
// source ordinal != UID and native commands may be pending UNPUBLISHED.
// Absolutely no original game, real queue, S3, Host, or FPS asserted.
#include "m101_incremental_original_lease_v2.h"
#include "m105_source_resource_receipts.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>
#include <iostream>
namespace m=ldb_m100;
namespace c=ldb_m101_callsite;
namespace i=ldb_m101_incremental;
namespace s=ldb_m105_source;
static void check(bool ok,const char* label) {
  if(!ok)throw std::runtime_error(label);
}
static std::vector<uint8_t> hexFile(const char* file) {
  std::ifstream f(file);
  check(bool(f),"canonical M100 golden missing");
  std::string all((std::istreambuf_iterator<char>(f)),{});
  std::string h;
  for(char x:all)if(x!=' '&&x!='\r'&&x!='\n'&&x!='\t')h+=x;
  check((h.size()%2)==0,"invalid hex");
  std::vector<uint8_t> out;
  for(size_t j=0;j<h.size();j+=2)
    out.push_back(uint8_t(std::stoul(h.substr(j,2),nullptr,16)));
  return out;
}
struct OriginalQueue {
  uint64_t nextQueueSequence=42;
  uint64_t lease=0x1122334455667788ULL;
  bool exclusive=true;
  static uint64_t head(void* p)noexcept {
    return static_cast<OriginalQueue*>(p)->nextQueueSequence;
  }
  static bool owned(void* p,uint64_t expected)noexcept {
    const auto* a=static_cast<OriginalQueue*>(p);
    return a->exclusive && expected==a->lease;
  }
  i::OriginalQueueGate gate() {
    return i::OriginalQueueGate{this,&head,&owned};
  }
};
struct OriginalSource {
  uint64_t ordinal=1000;
  uint32_t uid=500,step=1,issued=0,peeked=0;
  bool skewAtIssue=false;
  bool refuseIssue=false;
  static bool peek(void* p,uint64_t* out)noexcept {
    auto& s=*static_cast<OriginalSource*>(p);
    ++s.peeked;
    if(!out)return false;
    *out=s.ordinal;return true;
  }
  static bool mint(void* p,uint32_t* uid,uint64_t* ordinal)noexcept {
    auto& s=*static_cast<OriginalSource*>(p);
    ++s.issued;
    if(s.refuseIssue || !uid || !ordinal)return false;
    // Both values are independently taken from the original serialized
    // Writer, NEVER derive the original ordinal from numeric UID.
    *uid=s.uid;*ordinal=s.ordinal+(s.skewAtIssue?1u:0u);
    ++s.ordinal;s.uid+=s.step;return true;
  }
  i::OriginalSourceCursor cursor() {
    return i::OriginalSourceCursor{this,&peek,&mint};
  }
};
struct Inputs {
  std::array<float,4> vs{{1.f,2.f,3.f,4.f}};
  std::array<float,4> ps{{0.5f,0.25f,0.f,1.f}};
  std::array<c::Call,6> calls{};
  Inputs() {
    calls[0].kind=c::CallKind::SetStreamSource;
    calls[0].originalResourceId=101;calls[0].strideBytes=32;
    calls[1].kind=c::CallKind::SetIndices;calls[1].originalResourceId=102;
    calls[2].kind=c::CallKind::SetTexture;calls[2].originalResourceId=103;
    calls[3].kind=c::CallKind::SetVSFloat;
    calls[3].startRegister=3;calls[3].registerCount=1;
    calls[3].vectors=vs.data();
    calls[4].kind=c::CallKind::SetPSFloat;
    calls[4].startRegister=5;calls[4].registerCount=1;
    calls[4].vectors=ps.data();
    calls[5].kind=c::CallKind::DrawIndexed;
    calls[5].indexed=m::DrawIndexed{4,0,0,3,0,1};
  }
};
using Receipts=s::Receipts<8>;
static c::ResourceAuthority authority(Receipts& receipts) {
  return c::ResourceAuthority{&receipts,&Receipts::resolveExisting};
}
static c::TrustedIdentity ident() {
  return c::TrustedIdentity{
    0xa1a2a3a4a5a6a7a8ULL,0x3456,1,2,true};
}
static ldb_m101::Grant grant(uint64_t seq,uint64_t lease,uint64_t first) {
  ldb_m101::Grant g{};
  g.capacity=4096;g.sessionNonce=ident().sessionNonce;
  g.streamId=1;g.deviceEpoch=2;g.capabilities=m::SupportedCapabilities;
  g.leaseId=lease;g.blockSequence=seq;g.firstSequence=first;
  return g;
}
static bool registerHostConfirmed(Receipts& source) {
  const auto id=ident();
  if(!source.start(id))return false;
  const m::ResourceToken vb{7,3,2,uint16_t(m::Kind::VertexBuffer),0};
  const m::ResourceToken ib{8,2,2,uint16_t(m::Kind::IndexBuffer),0};
  const m::ResourceToken tex{9,5,2,uint16_t(m::Kind::Texture2D),0};
  // Simulated authenticated original reply. Real Create/Destroy ACK is M's.
  return source.confirmedCreate(id,101,m::Kind::VertexBuffer,vb,true) &&
    source.confirmedCreate(id,102,m::Kind::IndexBuffer,ib,true) &&
    source.confirmedCreate(id,103,m::Kind::Texture2D,tex,true);
}
static i::Mup2Negotiation negotiated(const c::TrustedIdentity& id,
                                     uint32_t capacity) {
  i::Mup2Negotiation w{};
  w.sessionNonce=id.sessionNonce;w.originalHostDeviceId=0x917;
  w.streamId=id.streamId;w.deviceEpoch=id.deviceEpoch;
  w.uidCapacity=capacity;w.metadataVersion=i::Version;
  w.originalClientAndHostConfirmed=true; // simulated; NOT actual Host
  return w;
}
static bool begin(i::Batch& batch,std::vector<uint8_t>& pool,
                  OriginalQueue& queue,uint64_t ordinal,uint32_t cap=6) {
  return batch.begin(pool.data(),uint32_t(pool.size()),
          grant(queue.nextQueueSequence,queue.lease,ordinal),
          cap,ident(),true,queue.gate(),negotiated(ident(),cap));
}
struct TestHostOriginalUidOracle {
  uint64_t firstOrdinal=0;
  const std::vector<uint32_t>* originalUids=nullptr;
  static bool verify(void* ctx,uint64_t ordinal,uint32_t uid)noexcept {
    const auto& source=*static_cast<TestHostOriginalUidOracle*>(ctx);
    if(!source.originalUids || ordinal<source.firstOrdinal ||
       ordinal-source.firstOrdinal>=source.originalUids->size())
      return false;
    return source.originalUids->at(size_t(ordinal-source.firstOrdinal))==uid;
  }
  i::OriginalUidOracle callback()noexcept {
    return i::OriginalUidOracle{this,&verify};
  }
};
static void accepted(const std::vector<uint8_t>& pool,
                     const i::Batch& batch,uint32_t cap,
                     uint32_t expectedCount,
                     const std::vector<uint32_t>& expectedUids) {
  i::Borrowed view{};
  TestHostOriginalUidOracle oracle{1000,&expectedUids};
  check(i::borrowWithOriginalOracle(
          pool.data(),batch.counters().committedPhysical,
          uint32_t(pool.size()),cap,ident().sessionNonce,1,2,
          0x1122334455667788ULL,42,oracle.callback(),view),
          "only original Host ordered UID oracle permits MUP2 payload");
  // An attacker can change the MUP2 UID *metadata* without changing
  // M100's FNV. The original Host queue UID oracle must catch this
  // self-consistent-looking physical loan before any DXVK/S3 effects.
  std::vector<uint8_t> altered=pool;
  uint32_t fakeUid=expectedUids[1]+1;
  std::memcpy(altered.data()+sizeof(i::Envelope)+4,&fakeUid,sizeof(fakeUid));
  i::Borrowed refused{};
  check(!i::borrowWithOriginalOracle(
          altered.data(),batch.counters().committedPhysical,
          uint32_t(altered.size()),cap,ident().sessionNonce,1,2,
          0x1122334455667788ULL,42,oracle.callback(),refused) &&
          refused.uidBytes==nullptr,"forged metadata UID zero-effect refusal");
  check(!i::borrowWithOriginalOracle(
          pool.data(),batch.counters().committedPhysical,
          uint32_t(pool.size()),cap,ident().sessionNonce,1,2,
          0x1122334455667788ULL,42,{},refused),
          "Host missing original UID oracle refuses entire MUP2 loan");
  m::BlockHeader head{};
  std::memcpy(&head,view.m100Block,sizeof(head));
  m::DecodedBatch d{};
  check(m::decodeOnce(view.m100Block,view.m100Bytes,head,d)==m::Delivery::Accepted &&
        d.count==expectedCount,"canonical M100 one authoritative decode");
  for(uint32_t j=0;j<expectedCount;++j)
    check(d.records[j].uid==expectedUids[j] &&
      i::verifyOriginalUid(view,head.firstSequence+j,expectedUids[j]),
      "actual original UID independent of ordinal");
}
int main(int argc,char** argv){
 try{
  check(argc==2,"usage fixture original-m100-golden.hex");
  const auto original=hexFile(argv[1]);
  check(original.size()==304,"M100 304B golden");
  Receipts source{};
  check(registerHostConfirmed(source),"M Host-confirmed receipt entries");
  auto auth=authority(source);const auto identity=ident();
  Inputs data{};
  std::vector<uint8_t> pool(i::prefixBytes(6)+m::MaxBlockBytes);
  {
    i::Batch b{};
    OriginalQueue q{};
    OriginalSource uid{};
    check(begin(b,pool,q,1000),"one original lease with M-source receipts");
    const auto cursor=uid.cursor();
    for(unsigned j=0;j<6;++j) {
      uint32_t out=UINT32_MAX;
      check(b.appendSourceCallAttested(data.calls[j],auth,identity,true,
                        cursor,out)==i::AppendResult::Appended &&
            out==500+j,"authentic source UID and ordinal distinct");
    }
    check(uid.issued==6 && uid.peeked==6 &&
          uid.ordinal==1006 && uid.uid==506,
          "source issuer exactly once per serial API");
    check(b.finalize([](uint32_t committed,const i::Envelope& e){
      return committed==392 && e.uidCount==6;},true),
      "one original FIFO publication no second packet");
    i::Borrowed view{};
    check(i::borrow(pool.data(),392,uint32_t(pool.size()),6,
            identity.sessionNonce,1,2,q.lease,q.nextQueueSequence,view),
           "v2 receipt valid");
    check(std::memcmp(view.m100Block,original.data(),304)==0,
          "exact original 304B M100 binary unchanged");
    accepted(pool,b,6,6,{500,501,502,503,504,505});
  }
  // Source UID may have gaps after original filtering; the logical ordinal
  // still increments strictly by one for each record in this M100 block.
  {
    i::Batch b{};OriginalQueue q{};
    OriginalSource uid{};uid.step=7;
    check(begin(b,pool,q,1000),"UID gap test lease");
    for(unsigned j=0;j<6;++j) {
      uint32_t out=UINT32_MAX;
      check(b.appendSourceCallAttested(data.calls[j],auth,identity,true,
                uid.cursor(),out)==i::AppendResult::Appended &&
            out==500+7*j,"source UID gap allowed");
    }
    check(b.finalize([](uint32_t,const i::Envelope&){return true;},true),
          "source UID gaps do not change original ordinal");
    accepted(pool,b,6,6,{500,507,514,521,528,535});
  }
  // First API accepted. An *unpublished* Native old command is then
  // constructed, advancing s_cmdCounter without publishing the FIFO head.
  // A gate based solely on FIFO head and lease would MISSED THIS.
  {
    i::Batch b{};OriginalQueue q{};OriginalSource uid{};
    check(begin(b,pool,q,1000),"partial source block");
    uint32_t out=UINT32_MAX;
    check(b.appendSourceCallAttested(data.calls[0],auth,identity,true,
          uid.cursor(),out)==i::AppendResult::Appended,
          "first API can enter original span");
    uid.ordinal+=1; // original Native consumes ordinal, not yet published!
    const uint32_t wasIssued=uid.issued;
    check(b.appendSourceCallAttested(data.calls[1],auth,identity,true,
          uid.cursor(),out)==i::AppendResult::Fatal &&
          uid.issued==wasIssued && b.phase()==i::Phase::Poisoned &&
          !b.finalize([](uint32_t,const i::Envelope&){return true;},true),
          "unpublished Native ordinal gap blocks MUP2 before UID mint");
  }
  // If source pointer is retired before a Setter, M-owned tombstone wins.
  {
    i::Batch b{};OriginalQueue q{};OriginalSource uid{};
    check(begin(b,pool,q,1000),"resource retire test lease");
    auto tok=m::ResourceToken{7,3,2,uint16_t(m::Kind::VertexBuffer),0};
    check(source.beginRetire(identity,101,tok),"M-owned source early retire");
    uint32_t out=UINT32_MAX;
    check(b.appendSourceCallAttested(data.calls[0],auth,identity,true,
           uid.cursor(),out)==i::AppendResult::LegacyBeforeUid &&
          uid.issued==0 && b.count()==0,
          "retired VB never consumes source UID nor publishes typed");
    check(b.cancel([]{return true;},true),"cancel original uncommitted credit");
    check(source.confirmedRetire(identity,101,tok,true),
          "M-owned source retire ACK clears ID");
  }
  // An incorrectly published UID / ordinal pair after original mint is a
  // source synchronization failure: session must be poisoned, not replayed.
  {
    i::Batch b{};OriginalQueue q{};OriginalSource uid{};
    check(begin(b,pool,q,1000),"late ordinal mismatch test lease");
    uid.skewAtIssue=true;
    uint32_t out=UINT32_MAX;
    check(b.appendSourceCallAttested(data.calls[1],auth,identity,true,
        uid.cursor(),out)==i::AppendResult::Fatal &&
        uid.issued==1 && b.phase()==i::Phase::Poisoned &&
        !b.cancel([]{return true;},true),
        "minted UID with changed ordinal cannot be refunded or replayed");
  }
  // Native source ordinal exhaustion: M100 may carry the penultimate
  // original ordinal, but never invent/wrap the final impossible cursor.
  {
    i::Batch b{};OriginalQueue q{};OriginalSource src{};
    const uint64_t nearWrap=UINT64_MAX-1;
    src.ordinal=nearWrap;
    check(begin(b,pool,q,nearWrap),"original counter near wrap begin");
    uint32_t minted=UINT32_MAX;
    check(b.appendSourceCallAttested(data.calls[1],auth,identity,true,
             src.cursor(),minted)==i::AppendResult::Appended,
          "one source ordinal before wrap accepted");
    const auto prior=src.issued;
    check(b.appendSourceCallAttested(data.calls[1],auth,identity,true,
             src.cursor(),minted)==i::AppendResult::Fatal &&
          src.issued==prior && b.phase()==i::Phase::Poisoned,
          "no source UID minted at UINT64_MAX ordinal");
  }
  std::cout<<"M101_S2_M105_ORIGINAL_CURSOR_PASS "
              "m_owned_source_receipts=1 uid_not_ordinal=1 "
              "unpublished_native_counter_gap=reject "
              "source_retire_fence=1 authentic_uid_oracle=1 ordinal_wrap=reject original_304B=1 game_runtime=0\n";
  return 0;
 }catch(const std::exception& e){
  std::cerr<<"M101_S2_M105_ORIGINAL_CURSOR_FAIL "<<e.what()<<"\n";
  return 1;
 }
}

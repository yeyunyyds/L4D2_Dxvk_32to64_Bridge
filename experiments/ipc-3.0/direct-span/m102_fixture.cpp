// SPDX-License-Identifier: MIT
// Real x64 native M102 registry integration/adversarial fixture.
#include "m102_registry.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <vector>
using namespace ldb_m102;
using ldb_m100::Opcode;
using ldb_m100::DecodedBatch;
using ldb_m100::Delivery;
using ldb_m100::BlockHeader;
struct FakeCom {std::atomic<int> refs{1};int tag;};
static void add(void* p) noexcept {++static_cast<FakeCom*>(p)->refs;}
static void drop(void* p) noexcept {--static_cast<FakeCom*>(p)->refs;}
static Refs refs{add,drop};
static Token tok(uint32_t slot,uint32_t gen,uint32_t epoch,Kind k){
 Token t{}; t.slot=slot;t.generation=gen;t.deviceEpoch=epoch;
 t.kind=uint16_t(k);return t;
}
static void eq(Status a,Status b){if(a!=b){std::printf("status %u != %u\n",unsigned(a),unsigned(b));std::abort();}}
static std::vector<uint8_t> readHex(const std::string& path){
 std::ifstream in(path); assert(in.good());
 std::string s((std::istreambuf_iterator<char>(in)),{});
 std::vector<uint8_t> v;int hi=-1;
 for(char c:s){int digit=-1;
  if(c>='0'&&c<='9')digit=c-'0';
  else if(c>='a'&&c<='f')digit=c-'a'+10;
  else if(c>='A'&&c<='F')digit=c-'A'+10;
  else continue;
  if(hi<0)hi=digit;else{v.push_back(uint8_t(hi*16+digit));hi=-1;}
 }
 assert(hi<0);return v;
}
static void golden(const std::string& path){
 auto bytes=readHex(path);assert(bytes.size()==304);
 BlockHeader h{};std::memcpy(&h,bytes.data(),sizeof(h));
 assert(h.magic==ldb_m100::Magic && h.deviceEpoch==2 && h.recordCount==6);
 DecodedBatch d{};
 eq(Status::Ok,Status::Ok);
 assert(ldb_m100::decodeOnce(bytes.data(),bytes.size(),h,d)==Delivery::Accepted);
 assert(d.count==6);
 FakeCom vb{{1},7},ib{{1},8},tex{{1},9};
 {
  Registry reg(2,refs);
  const Token handles[]={
   tok(7,3,2,Kind::VertexBuffer),tok(8,2,2,Kind::IndexBuffer),
   tok(9,5,2,Kind::Texture2D)};
  assert(reg.registerExact(handles[0],&vb)==Status::Ok);
  assert(reg.registerExact(handles[1],&ib)==Status::Ok);
  assert(reg.registerExact(handles[2],&tex)==Status::Ok);
  assert(vb.refs==2 && ib.refs==2 && tex.refs==2);
  std::vector<Pin> pins;
  for(unsigned i=0;i<3;++i){
   assert(d.records[i].opcode==Opcode(i+1));
   Token token{};std::memcpy(&token,d.records[i].payload,sizeof(token));
   Pin pin;eq(reg.acquire(token,pin),Status::Ok);
   assert(pin.get()!=nullptr);
   pins.push_back(std::move(pin));
  }
  // Host resource death while DXVK still borrows the decoded batch:
  // acquired objects must survive; new lookups must fail.
  eq(reg.unregisterExact(handles[0]),Status::Ok);
  Pin refused;
  eq(reg.acquire(handles[0],refused),Status::NotFound);
  assert(pins[0].get()==&vb && vb.refs==2);
  eq(reg.reset(3),Status::Busy);assert(reg.epoch()==2);
  pins.clear(); assert(vb.refs==1);
  eq(reg.reset(3),Status::Ok); assert(ib.refs==1 && tex.refs==1);
  eq(reg.acquire(handles[1],refused),Status::WrongEpoch);
 }
 assert(vb.refs==1 && ib.refs==1 && tex.refs==1);
}
static void lifetime(){
 FakeCom vb{{1},1},newvb{{1},2},ib{{1},3};
 Registry reg(2,refs,10);
 auto a=tok(7,3,2,Kind::VertexBuffer);
 auto b=tok(7,4,2,Kind::VertexBuffer);
 auto wrong=tok(7,3,2,Kind::IndexBuffer);
 eq(reg.registerExact(a,&vb),Status::Ok);
 Pin held;eq(reg.acquire(a,held),Status::Ok);
 eq(reg.acquire(wrong,held),Status::WrongKind); // releases first pin
 eq(reg.acquire(a,held),Status::Ok);
 eq(reg.registerExact(b,&newvb),Status::Ok);
 assert(vb.refs==2 && newvb.refs==2);
 Pin old;eq(reg.acquire(a,old),Status::StaleGeneration);
 assert(held.get()==&vb);
 eq(reg.acquire(b,old),Status::Ok);
 eq(reg.unregisterExact(a),Status::StaleGeneration);
 eq(reg.unregisterExact(b),Status::Ok);
 assert(old.get()==&newvb && newvb.refs==2);
 eq(reg.reset(3),Status::Busy);
 held.release();assert(vb.refs==1);
 old.release();assert(newvb.refs==1);
 eq(reg.reset(3),Status::Ok);
 eq(reg.registerExact(a,&vb),Status::WrongEpoch);
 auto c=tok(7,1,3,Kind::VertexBuffer);
 eq(reg.registerExact(c,&vb),Status::Ok);
 eq(reg.acquire(c,held),Status::Ok);
 reg.deviceLost();
 assert(vb.refs==2 && held.get()==&vb);
 eq(reg.acquire(c,old),Status::DeviceLost);
 eq(reg.reset(4),Status::Busy);
 held.release();assert(vb.refs==1);
 eq(reg.reset(4),Status::Ok);
 assert(reg.epoch()==4);
 auto maxGen=tok(8,UINT32_MAX,4,Kind::IndexBuffer);
 eq(reg.registerExact(maxGen,&ib),Status::Ok);
 auto wrapped=tok(8,1,4,Kind::IndexBuffer);
 eq(reg.registerExact(wrapped,&ib),Status::EpochExhausted);
 eq(reg.unregisterExact(maxGen),Status::Ok);
 eq(reg.registerExact(wrapped,&ib),Status::EpochExhausted);
 auto s=reg.counters();
 assert(s.outstandingPins==0 && s.releases==4 && s.resetBusy==2);
 reg.shutdown();
 eq(reg.registerExact(tok(10,1,4,Kind::VertexBuffer),&vb),Status::Closed);
 assert(ib.refs==1 && vb.refs==1 && newvb.refs==1);
}
static void tearDownPinAfterRegistry(){
 FakeCom obj{{1},8};
 Pin pin;
 {
  Registry reg(2,refs);
  auto t=tok(7,1,2,Kind::VertexBuffer);
  eq(reg.registerExact(t,&obj),Status::Ok);
  eq(reg.acquire(t,pin),Status::Ok);
 }
 assert(pin.get()==&obj && obj.refs==2);
 pin.release();assert(obj.refs==1);
}
static void loadCost(){
 FakeCom obj{{1},1};
 Registry reg(2,refs);
 constexpr uint32_t N=20000;
 const auto begin=std::chrono::steady_clock::now();
 for(uint32_t i=1;i<=N;++i){
  auto t=tok(1,i,2,Kind::VertexBuffer);
  eq(reg.registerExact(t,&obj),Status::Ok);
  Pin p;eq(reg.acquire(t,p),Status::Ok);
  assert(p.get()==&obj);p.release();
  eq(reg.unregisterExact(t),Status::Ok);
 }
 const auto end=std::chrono::steady_clock::now();
 const double ns=double(std::chrono::duration_cast<std::chrono::nanoseconds>(end-begin).count())/(3*N);
 assert(reg.counters().outstandingPins==0 && obj.refs==1);
 std::printf("M102_OFFLINE_3_OP_CHURN_NS_PER_OP %.2f sample_operations=%u (not in-game)\n",ns,3*N);
}
int main(int argc,char** argv){
 if(argc!=2)return 2;
 golden(argv[1]);lifetime();tearDownPinAfterRegistry();loadCost();
 std::puts("M102_GOLDEN_REAL_BINDING_AND_LIFETIME_PASS");
 return 0;
}

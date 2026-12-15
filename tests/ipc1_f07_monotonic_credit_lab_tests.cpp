// SPDX-License-Identifier: MIT
// F07 standalone lab: no Bridge/D3D9 process or original transport altered.
#include "../experiments/ipc1/f07/monotonic_credit_lab.h"
#include <iostream>
#include <stdexcept>
#include <limits>
#include <thread>
#include <atomic>
#include <string>

using namespace ipc1_f07_lab;
#define REQUIRE(b) do { if (!(b)) throw std::runtime_error(#b " line " + std::to_string(__LINE__)); } while (0)

static Frame send(Writer& w, uint64_t words) {
  auto p=w.preflight(words);
  REQUIRE(p.status==Status::Ready);
  Frame f;
  REQUIRE(w.publish(p,f,true));
  return f;
}
static void test_uid30_wait_before_header() {
  Shared c(101);Writer w(c,16);Reader r(c,16);
  auto f1=send(w,8);auto f2=send(w,6);
  auto future=w.preflight(5);
  REQUIRE(future.status==Status::NeedCredit);
  REQUIRE(c.published_sequence.load()==2);
  REQUIRE(r.consume(f1,true)); // Host progresses without UID30 Header
  auto ready=w.preflight(5);REQUIRE(ready.status==Status::Ready);
  REQUIRE(ready.begin==16 && ready.end==21 && ready.padding==2);
  Frame f3;REQUIRE(w.publish(ready,f3,true));
  REQUIRE(r.consume(f2,true));REQUIRE(r.consume(f3,true));
  REQUIRE(c.consumed.load()==21);
}
static void test_future_credit_poison() {
  Shared c(20);Writer w(c,32);
  send(w,7);c.consumed.store(8);
  REQUIRE(w.preflight(1).status==Status::Closed);
  REQUIRE(c.closed.load());
}
static void test_regressive_credit_poison() {
  Shared c(20);Writer w(c,32);Reader r(c,32);
  auto f=send(w,7);REQUIRE(r.consume(f,true));
  REQUIRE(w.preflight(3).status==Status::Ready);
  c.consumed.store(0);
  REQUIRE(w.preflight(1).status==Status::Closed);
}
static void test_bad_generation_and_missing_copy() {
  {Shared c(20);Writer w(c,32);Reader r(c,32);
   auto f=send(w,5);f.generation=21;
   REQUIRE(!r.consume(f,true));REQUIRE(c.closed.load());}
  {Shared c(21);Writer w(c,32);Reader r(c,32);
   auto f=send(w,5);REQUIRE(!r.consume(f,false));REQUIRE(c.closed.load());}
}
static void test_oversized_abort_and_double_publish() {
  Shared c(1234);Writer w(c,32);Reader r(c,32);
  REQUIRE(w.preflight(32).status==Status::Oversized);
  REQUIRE(w.preflight(0).status==Status::Oversized);
  auto p=w.preflight(4);REQUIRE(p.status==Status::Ready);
  Frame f;
  REQUIRE(!w.publish(p,f,false));REQUIRE(w.published_end()==0);
  REQUIRE(w.publish(p,f,true));REQUIRE(!w.publish(p,f,true));
  REQUIRE(r.consume(f,true));
}
static void test_fake_unpublished_and_duplicate_frame() {
  Shared c(77);Writer w(c,32);Reader r(c,32);
  auto p=w.preflight(4);REQUIRE(p.status==Status::Ready);
  Frame fake={p.generation,p.sequence,p.begin,p.end,p.words};
  REQUIRE(!r.consume(fake,true)); // no incomplete Command credit
  REQUIRE(c.closed.load());
  {Shared d(78);Writer x(d,32);Reader y(d,32);
   auto f=send(x,4);REQUIRE(y.consume(f,true));
   REQUIRE(!y.consume(f,true));REQUIRE(d.closed.load());}
}
static void test_wrap_identity_no_aba() {
  Shared c(1000);Writer w(c,16);Reader r(c,16);
  uint64_t last=0;
  for (int i=0;i<150;i++) {
    auto p=w.preflight(3);REQUIRE(p.status==Status::Ready);
    Frame f;REQUIRE(w.publish(p,f,true));
    REQUIRE(f.begin%16+3<16); // original >= wrap threshold
    REQUIRE(r.consume(f,true));
    REQUIRE(f.end>last);last=f.end;
    REQUIRE(c.consumed.load()==w.published_end());
  }
  REQUIRE(last>16*10);
}
static void test_empty_ring_wrap_large_payload() {
  Shared c(555);Writer w(c,16);Reader r(c,16);
  auto f=send(w,1);REQUIRE(r.consume(f,true));
  auto p=w.preflight(15); // 15 words padding, but no unread bytes
  REQUIRE(p.status==Status::Ready && p.begin==16 && p.end==31);
  Frame big;REQUIRE(w.publish(p,big,true));REQUIRE(r.consume(big,true));
  auto p2=w.preflight(1);
  REQUIRE(p2.status==Status::Ready && p2.begin==32);
  Frame tiny;REQUIRE(w.publish(p2,tiny,true));REQUIRE(r.consume(tiny,true));
}
static void test_overflow_and_packet_budget() {
  uint64_t words=0;
  REQUIRE(blob_words(0,words) && words==1);
  REQUIRE(blob_words(5,words) && words==3);
  REQUIRE(!blob_words(std::numeric_limits<uint64_t>::max(),words));
  uint64_t total=2;REQUIRE(add_words(total,3) && total==5);
  total=std::numeric_limits<uint64_t>::max();REQUIRE(!add_words(total,1));
  const auto near=std::numeric_limits<uint64_t>::max()-2;
  Shared c(789,near);Writer w(c,16,near);
  REQUIRE(w.preflight(4).status==Status::Closed);
}
static void test_stale_credit_isolated_by_generation() {
  Shared old(1);Writer oldw(old,16);Reader oldr(old,16);
  auto oldframe=send(oldw,8);REQUIRE(oldr.consume(oldframe,true));
  Shared fresh(2);Writer neww(fresh,16);Reader newr(fresh,16);
  REQUIRE(fresh.consumed.load()==0);
  auto f=send(neww,6);REQUIRE(newr.consume(f,true));
  REQUIRE(fresh.consumed.load()==6 && old.consumed.load()==8);
}
static void test_receiver_interleaving() {
  Shared c(404);Writer w(c,32);Reader r(c,32);
  auto f1=send(w,18);auto f2=send(w,7);
  REQUIRE(w.preflight(12).status==Status::NeedCredit);
  std::atomic<bool> start{false}, done{false};
  std::thread host([&]() {
    while (!start.load(std::memory_order_acquire)) std::this_thread::yield();
    REQUIRE(r.consume(f1,true));done.store(true,std::memory_order_release);
  });
  start.store(true,std::memory_order_release);
  while (!done.load(std::memory_order_acquire)) std::this_thread::yield();
  auto p=w.preflight(12);REQUIRE(p.status==Status::Ready);
  Frame f3;REQUIRE(w.publish(p,f3,true));host.join();
  REQUIRE(r.consume(f2,true));REQUIRE(r.consume(f3,true));
}
static void test_mutated_plan() {
  for (int mode=0;mode<3;++mode) {
    Shared c(901);Writer w(c,16);
    auto p=w.preflight(4);
    REQUIRE(p.status==Status::Ready);
    if (mode==0) { p.begin=1;p.end=5; }
    if (mode==1) { p.words=20;p.end=20; }
    if (mode==2) { p.padding=2; }
    Frame f;
    REQUIRE(!w.publish(p,f,true));
    REQUIRE(c.published_sequence.load()==0);
    REQUIRE(c.closed.load());
  }
}
int main() {
  try {
    test_uid30_wait_before_header();test_future_credit_poison();
    test_regressive_credit_poison();test_bad_generation_and_missing_copy();
    test_oversized_abort_and_double_publish();test_fake_unpublished_and_duplicate_frame();
    test_wrap_identity_no_aba();test_empty_ring_wrap_large_payload();
    test_overflow_and_packet_budget();test_stale_credit_isolated_by_generation();
    test_receiver_interleaving();test_mutated_plan();
    std::cout<<"IPC1_F07_MONOTONIC_CREDIT_LAB_PASS tests=12 original_transport_modified=0 player_ready=0 runtime_ipc=0\n";
  } catch(const std::exception& ex) {
    std::cerr<<"IPC1_F07_LAB_FAIL "<<ex.what()<<"\n";return 1;
  }
  return 0;
}

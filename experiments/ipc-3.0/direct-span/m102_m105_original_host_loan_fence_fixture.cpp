// SPDX-License-Identifier: MIT
// Deterministic S3 Host original FIFO credit fence + actual verified Registry.
// Origin-side callback blocking is synthetic. Not actual L4D2 gameplay.
#include "m102_m105_original_host_loan_fence.h"
#include "m102_verified_device.h"
#include <atomic>
#include <cassert>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>
#include <stdexcept>
using namespace ldb_m102_original_loan;
using namespace ldb_m102;
namespace {
constexpr DeviceKey k{0x123456789ULL,1,2,0xabcdefULL};
constexpr DeviceKey stranger{0x123456789ULL,1,2,0xabcdf0ULL};
constexpr HostDeviceIdentity key{0x123456789ULL,1,2,0xabcdefULL};
constexpr HostDeviceIdentity next{0x123456789ULL,1,3,0xabcdefULL};
constexpr Token vt{1,1,2,uint16_t(Kind::VertexBuffer),0};
struct Gate {
  std::mutex mu;std::condition_variable cv;
  bool started=false,continueNow=false;
  void block(){
    std::unique_lock<std::mutex> lock(mu);
    started=true;cv.notify_all();
    cv.wait(lock,[&]{return continueNow;});
  }
  void await(){
    std::unique_lock<std::mutex> lock(mu);
    cv.wait(lock,[&]{return started;});
  }
  void unblock(){
    std::lock_guard<std::mutex> lock(mu);
    continueNow=true;cv.notify_all();
  }
  // Start-latch for workers that only await(), never call block().
  void signalReady(){
    std::lock_guard<std::mutex> lock(mu);
    started=true;continueNow=true;cv.notify_all();
  }
};
struct FakeCom {
  std::atomic<int> refs{1};
  Gate* releaseGate=nullptr;
};
void addRef(void* p)noexcept {
  static_cast<FakeCom*>(p)->refs.fetch_add(1);
}
void release(void* p)noexcept {
  auto* o=static_cast<FakeCom*>(p);
  if(o->releaseGate)o->releaseGate->block();
  o->refs.fetch_sub(1);
}
bool valid(void*,const Token&,void* p,
           const HostDeviceIdentity&)noexcept {return p!=nullptr;}
const Refs refs{&addRef,&release};
void testBorrowThenReset(){
  HostLoanFence fence(k);
  const auto rejected=fence.acquireBeforeEndpoint(stranger);
  assert(!rejected);
  auto loan=fence.acquireBeforeEndpoint(k);
  assert(bool(loan));
  Gate finish;
  std::thread worker([borrow=std::move(loan),&finish]() mutable {
    finish.block(); // Loan still held; original m105FinishOriginal NOT called.
    borrow.finish(true); // in production this runs after real finishRead
  });
  finish.await();
  fence.closeToNewBorrows();
  assert(!fence.drained());
  assert(!fence.acquireBeforeEndpoint(k)); // must not re-borrow old epoch
  int called=0;
  assert(!fence.tryOneFinalDrain([&] {++called;return true;}));
  assert(called==0);
  finish.unblock();worker.join();
  assert(fence.drained());
  assert(fence.tryOneFinalDrain([&]{++called;return true;}));
  assert(called==1);
  assert(!fence.tryOneFinalDrain([&]{++called;return true;}));
  assert(called==1);
  const auto snap=fence.snapshot();
  assert(snap.closed && snap.committed && !snap.poisoned);
  assert(snap.acquired==1 && snap.originalCreditsReturned==1 &&
         snap.outstanding==0 && snap.refused==2);
}
void testPoisonOnUncertainOriginalLoan(){
  HostLoanFence fence(k);
  {auto loan=fence.acquireBeforeEndpoint(k);assert(bool(loan));}
  // A V2 receiver Accepted alone, without original m105FinishOriginal,
  // is NEVER sufficient. An unreturned/ambiguous read poisons the epoch.
  fence.closeToNewBorrows();
  assert(fence.poisoned() && !fence.drained());
  assert(!fence.acquireBeforeEndpoint(k));
  assert(!fence.tryOneFinalDrain([]{return true;}));
}
void testRealRegistryBusyWhileNativeComRelease(){
  HostLoanFence fence(k);
  VerifiedDeviceRegistry registry(key,refs);
  FakeCom native;
  assert(registry.registerVerified(key,vt,&native,&valid)==Status::Ok);
  Pin pinned;
  assert(registry.acquire(key,vt,pinned)==Status::Ok);
  // The Host FIFO borrowed record has already returned its ORIGINAL pool
  // credit, but the verified S3 Pin is still held by the consuming record.
  {auto loan=fence.acquireBeforeEndpoint(k);assert(bool(loan));loan.finish(true);}
  fence.closeToNewBorrows();
  assert(fence.drained());
  assert(registry.retire(key,vt)==Status::Ok);
  int attempts=0;
  const auto strictReset=[&] {
    ++attempts;
    return registry.resetAfterRetirement(key,next)==Status::Ok;
  };
  assert(!fence.tryOneFinalDrain(strictReset)); // outstanding Pin
  assert(attempts==1);
  assert(fence.drained());
  assert(!fence.acquireBeforeEndpoint(k)); // no reborrow after BUSY
  Gate finalRelease;
  native.releaseGate=&finalRelease;
  std::thread releaseThread([&] {pinned.release();});
  finalRelease.await();
  assert(registry.registryCounters().outstandingPins==1);
  assert(!fence.tryOneFinalDrain(strictReset)); // COM still releasing
  assert(attempts==2);
  finalRelease.unblock();releaseThread.join();
  assert(native.refs==1);
  assert(fence.tryOneFinalDrain(strictReset)); // exactly one old->new epoch
  assert(attempts==3 && registry.registryCounters().liveSlots==0);
  assert(registry.registryCounters().outstandingPins==0);
  assert(!fence.tryOneFinalDrain(strictReset));
}
void testNewBorrowVersusRetireAtomicFrontier(){
  HostLoanFence fence(k);
  constexpr int N=12;
  Gate go;
  std::atomic<int> admitted{0};
  std::thread workers[N];
  for(auto& t:workers)t=std::thread([&]{
    go.await();
    auto ticket=fence.acquireBeforeEndpoint(k);
    if(ticket){admitted.fetch_add(1);ticket.finish(true);}
  });
  // No guarantees about how many win before Closed. ALL admitted tickets
  // MUST finish before drained(); none may win AFTER Closed returns.
  go.signalReady();
  fence.closeToNewBorrows();
  for(auto& t:workers)t.join();
  assert(fence.drained() && fence.snapshot().outstanding==0);
  assert(!fence.acquireBeforeEndpoint(k));
  assert(fence.snapshot().originalCreditsReturned==uint64_t(admitted.load()));
}
// Signature-compatible simulator of M's REAL inl method. This stage test
// verifies the typed bridge adapter and no accepted-but-unreturned loan claim;
// real cross-process UploadPool is not instantiated by this fixture.
struct SimulatedOriginalDeviceBridge {
  enum class Result{Success,Failure};
  static inline bool headReady=true,creditReturned=false,fail=false;
  static bool m105OriginalHeadReady() {return headReady;}
  template<class Consumer>
  static Result m105ReadOriginalDirect(uint64_t session,uint32_t stream,
                       uint32_t epoch,Consumer&& callback) {
    assert(session==k.sessionNonce && stream==k.streamId &&
           epoch==k.deviceEpoch);
    if(!callback(77u) || fail)return Result::Failure;
    creditReturned=true; // stands for original m105FinishOriginal return
    return Result::Success;
  }
};
void testSourceShapedRealMethodWrapper(){
  HostLoanFence healthy(k);
  SimulatedOriginalDeviceBridge::headReady=false;
  assert(!consumeActualOriginalHostHead<SimulatedOriginalDeviceBridge>(
      healthy,[](unsigned){return true;}));
  assert(!healthy.closed() && !healthy.poisoned());
  SimulatedOriginalDeviceBridge::headReady=true;
  SimulatedOriginalDeviceBridge::creditReturned=false;
  assert(consumeActualOriginalHostHead<SimulatedOriginalDeviceBridge>(
      healthy,[&](unsigned marker) {
        assert(marker==77 && healthy.snapshot().outstanding==1);
        assert(!SimulatedOriginalDeviceBridge::creditReturned);
        return true;
      }));
  assert(SimulatedOriginalDeviceBridge::creditReturned);
  healthy.closeToNewBorrows();
  assert(healthy.drained());
  assert(!consumeActualOriginalHostHead<SimulatedOriginalDeviceBridge>(
      healthy,[](unsigned){return true;}));
  HostLoanFence rejected(k);
  SimulatedOriginalDeviceBridge::fail=true;
  assert(!consumeActualOriginalHostHead<SimulatedOriginalDeviceBridge>(
      rejected,[](unsigned){return true;}));
  rejected.closeToNewBorrows();
  assert(rejected.poisoned() && !rejected.drained());
  SimulatedOriginalDeviceBridge::fail=false;
}

void testThrownFinalizerQuarantinesUnknownOldEpoch(){
  HostLoanFence fence(k);
  fence.closeToNewBorrows();
  Gate insideCallback;
  std::atomic<int> finalizerCalls{0};
  std::thread worker([&] {
    // A throwing COM/Host callback may already have performed irreversible
    // work. No later finalizer may retry that same old-epoch transition.
    assert(!fence.tryOneFinalDrain([&]() -> bool {
      finalizerCalls.fetch_add(1);
      insideCallback.block();
      throw std::runtime_error("synthetic partial native COM teardown");
    }));
  });
  insideCallback.await();
  // Exclusive finalizer ownership holds even while a native callback stalls.
  assert(!fence.tryOneFinalDrain([&]{
    finalizerCalls.fetch_add(1);return true;
  }));
  insideCallback.unblock();
  worker.join();
  const auto snap=fence.snapshot();
  assert(snap.closed && snap.poisoned && !snap.committed &&
         snap.outstanding==0 && finalizerCalls==1);
  assert(!fence.acquireBeforeEndpoint(k));
  assert(!fence.tryOneFinalDrain([&]{
    finalizerCalls.fetch_add(1);return true;
  }));
  assert(finalizerCalls==1);
}

void testClassifiedOriginalHostPartialDetachFailClosed(){
  using Outcome=HostLoanFence::FinalDrainOutcome;
  // Real S3 registry epoch transition CAN complete even when a separate
  // original Host ingress/endpoint detach fails afterward.
  HostLoanFence partial(k);
  VerifiedDeviceRegistry registry(key,refs);
  FakeCom native;
  assert(registry.registerVerified(key,vt,&native,&valid)==Status::Ok);
  partial.closeToNewBorrows();
  int calls=0;
  assert(!partial.tryOneFinalDrainClassified([&]()->Outcome {
    ++calls;
    assert(registry.resetAfterRetirement(key,next)==Status::Busy);
    return Outcome::BusyBeforeMutation;
  }));
  assert(!partial.poisoned() && partial.drained() && calls==1);
  // The old registered COM slot has since been retired, with true
  // Release callback complete; the epoch transition now succeeds.
  assert(registry.retire(key,vt)==Status::Ok);
  assert(native.refs.load()==1);
  assert(!partial.tryOneFinalDrainClassified([&]()->Outcome {
    ++calls;
    assert(registry.resetAfterRetirement(key,next)==Status::Ok);
    // Simulate separate Host ingress detach REFUSAL after a successful
    // S3 epoch reset: this is NOT a retryable pre-mutation Busy.
    return Outcome::UnknownOrPartiallyCommitted;
  }));
  assert(partial.poisoned() && partial.closed() && !partial.drained());
  assert(!partial.snapshot().committed && calls==2);
  assert(!partial.acquireBeforeEndpoint(k));
  assert(!partial.tryOneFinalDrainClassified([&]()->Outcome {
    ++calls;
    return Outcome::Completed;
  }));
  assert(calls==2); // Never call the original Host finalizer again.

  HostLoanFence fullyDrained(k);
  fullyDrained.closeToNewBorrows();
  int successes=0;
  assert(fullyDrained.tryOneFinalDrainClassified([&]()->Outcome {
    ++successes;
    return Outcome::Completed;
  }));
  assert(fullyDrained.snapshot().committed && !fullyDrained.poisoned());
  assert(!fullyDrained.tryOneFinalDrainClassified([&]()->Outcome {
    ++successes;
    return Outcome::Completed;
  }));
  assert(successes==1);

  HostLoanFence invalid(k);
  invalid.closeToNewBorrows();
  assert(!invalid.tryOneFinalDrainClassified([&]()->Outcome {
    return static_cast<Outcome>(255);
  }));
  assert(invalid.poisoned()); // unknown enum defaults to fail-closed
}

void testConcurrentFinalizersOnce(){
  HostLoanFence fence(k);
  fence.closeToNewBorrows();
  Gate finalizerEntered;
  std::atomic<int> calls{0};
  std::thread winner([&]{
    assert(fence.tryOneFinalDrain([&]{
      calls.fetch_add(1);finalizerEntered.block();return true;
    }));
  });
  finalizerEntered.await();
  assert(!fence.tryOneFinalDrain([&]{calls.fetch_add(1);return true;}));
  finalizerEntered.unblock();winner.join();
  assert(calls==1);
  assert(!fence.tryOneFinalDrain([&]{calls.fetch_add(1);return true;}));
}
}
int main(){
  testBorrowThenReset();
  testPoisonOnUncertainOriginalLoan();
  testRealRegistryBusyWhileNativeComRelease();
  testNewBorrowVersusRetireAtomicFrontier();
  testConcurrentFinalizersOnce();
  testThrownFinalizerQuarantinesUnknownOldEpoch();
  testClassifiedOriginalHostPartialDetachFailClosed();
  testSourceShapedRealMethodWrapper();
  std::puts("M102_M105_ORIGINAL_HOST_LOAN_RESET_FENCE_PASS old_borrow_busy=1 new_borrow_blocked=1 uncertain_poison=1 exact_one_reset=1 native_com_release_busy=1 atomic_frontier=1 original_method_adapter=1 exception_poison=1 classified_partial_retire=1 game_reset=0");
}

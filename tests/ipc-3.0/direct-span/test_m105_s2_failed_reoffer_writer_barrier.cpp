// SPDX-License-Identifier: MIT
// S2 negative: authentic old UID72 -> backend reset S_OK really reopens the
// original writer, THEN an unaccepted next 0xfffd must permanently poison it.
#include "../../../experiments/ipc-3.0/direct-span/m105_original_reset_source_barrier.h"
#include <cassert>
#include <atomic>
#include <mutex>
#include <thread>

int main() {
  using Barrier=ldb_m105_reset::OriginalSourceWriterBarrier;
  constexpr uint64_t device=0x1234;
  Barrier b{};
  assert(b.seal(device,100,4,true,true,true));
  assert(b.admitOriginalCommand(0xfffc,100,true,device));
  assert(b.completeAfterVerifiedAck(device,100,101,true,true,[](){return true;}));
  assert(b.admitOriginalCommand(0x0030,101,true,device,0x0030,0x0031));
  assert(b.completeAfterVerifiedBackendReset(device,101,102,true,true));
  // This is the precise M field failure window: Source identity is gone
  // after backend reset, but ordinary/Native and typed writer are Open.
  assert(b.state()==Barrier::State::Open);
  assert(b.admitTypedPublicationUnderWriterLock());
  assert(b.admitOriginalCommand(0x0010,102,true,device));

  // Other source writer thread is active at the time the Reset callback
  // wants to poison. Failstop MUST wait rather than early-return on its
  // s_commandOwned flag. This does not claim queued work is undone.
  std::mutex originalWriter;
  std::atomic<bool> owns{false}, release{false};
  std::thread publisher([&]{
    std::unique_lock<std::mutex> lk(originalWriter);
    owns.store(true,std::memory_order_release);
    while(!release.load(std::memory_order_acquire))
      std::this_thread::yield();
    owns.store(false,std::memory_order_release);
  });
  while(!owns.load(std::memory_order_acquire))std::this_thread::yield();
  std::atomic<bool> requested{false}, blocked{false};
  std::thread failedOffer([&]{
    requested.store(true,std::memory_order_release);
    std::unique_lock<std::mutex> lk(originalWriter);
    b.poison();
    blocked.store(b.state()==Barrier::State::Poisoned,std::memory_order_release);
  });
  while(!requested.load(std::memory_order_acquire))std::this_thread::yield();
  release.store(true,std::memory_order_release);
  publisher.join();
  failedOffer.join();

  assert(blocked.load(std::memory_order_acquire));
  assert(b.state()==Barrier::State::Poisoned);
  assert(!b.admitTypedPublicationUnderWriterLock());
  assert(!b.admitOriginalCommand(0x0010,103,true,device));
  assert(!b.admitOriginalCommand(0xfffd,103,true,device));
  assert(!b.seal(device,103,5,true,true,true));
  assert(!b.completeAfterVerifiedBackendReset(device,101,102,true,true));
  assert(b.state()==Barrier::State::Poisoned);
}

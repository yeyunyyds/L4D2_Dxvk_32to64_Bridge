// SPDX-License-Identifier: MIT
// Host-local one-shot Reset loan admission, no game, no IPC queue.
#include "../../../experiments/ipc-3.0/direct-span/m102_m105_original_host_loan_fence.h"
#include <cstdio>
#include <stdexcept>
namespace L=ldb_m102_original_loan;
static void ck(bool ok,const char* message) {
  if(!ok)throw std::runtime_error(message);
}
int main() {
 try {
  const ldb_m105::DeviceKey original{0x19023,4,2,0x1993};
  L::HostLoanFence gate(original);
  auto pre=gate.acquireBeforeEndpoint(original);
  ck(bool(pre)&&!gate.drained(),"ticket must be held before endpoint read");
  auto other=original;other.deviceEpoch++;
  ck(!gate.acquireBeforeEndpoint(other),"wrong epoch cannot borrow original COM");
  gate.closeToNewBorrows();
  ck(gate.closed()&&!gate.drained() &&
     !gate.acquireBeforeEndpoint(original),
     "closed boundary stops new loans but waits the real older ticket");
  pre.finish(true);
  ck(gate.drained() && !gate.poisoned(),
     "actual original FinishRead/credit returned before fully drained");
  uint32_t attempts=0;
  ck(!gate.tryOneFinalDrain([&](){++attempts;return false;}) &&
     gate.closed() && attempts==1 && gate.drained(),
     "BUSY strict COM retired test leaves gate closed not old-session reopened");
  ck(gate.tryOneFinalDrain([&](){++attempts;return true;}) &&
     attempts==2 && gate.snapshot().committed,
     "exact one later finalizer may succeed after real COM callbacks complete");
  ck(!gate.tryOneFinalDrain([&](){++attempts;return true;}) &&
     attempts==2,"never retire same S3 Host epoch twice");

  L::HostLoanFence uncertain(original);
  {
    auto borrow=uncertain.acquireBeforeEndpoint(original);
    ck(bool(borrow),"second original Host ticket");
    uncertain.closeToNewBorrows();
    // A real original V2 callback whose credit wasn't definitely returned
    // goes out of scope: RAII permanently poisons old epoch.
  }
  ck(uncertain.poisoned() && !uncertain.drained() &&
     !uncertain.tryOneFinalDrain([](){return true;}) &&
     !uncertain.acquireBeforeEndpoint(original),
     "uncertain original shared pool credit cannot reset or reborrow");

  std::puts("M105_ACTUAL_HOST_OWNER_LOAN_FENCE_PASS "
            "admit_before_endpoint=1 close=1 scoped_old_credit=1 "
            "busy_remains_closed=1 poison_terminal=1 one_finalizer=1");
  return 0;
 } catch(const std::exception& e) {
  std::fprintf(stderr,"M105_ACTUAL_HOST_OWNER_LOAN_FENCE_FAIL %s\n",e.what());
  return 1;
 }
}

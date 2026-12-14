// SPDX-License-Identifier: MIT
// Test-only exact M original Ledger + genuine S3 Registry COM reference model.
// Source STOP and Host 0xfffc current-head proofs are NOT implemented here.
// No game Reset, Client receipt/ACK, DXVK pixels or forged Destroy UIDs.
#include "m105_host_source_lifecycle_receipts.h"
#include "m102_registry.h"
#include "m102_m105_host_ordered_epoch_revoke.h"
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
using namespace ldb_m105_host_lifecycle;
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using ldb_m105::DeviceKey;
namespace {
constexpr DeviceKey kDevice{0x112233445566ULL,2,2,0x99abccULL};
constexpr ldb_m105::Negotiated contract{
  ldb_m100::Abi,0,
  ldb_m105::FullV1Capabilities,
  ldb_m105::FullV1Capabilities,
  ldb_m105::FullV1Capabilities,
  ldb_m105::CanonicalM100V1Fingerprint,true,true,true
};
struct FakeCom {std::atomic<int> refs{1};};
void addRef(void* p) noexcept {static_cast<FakeCom*>(p)->refs.fetch_add(1);}
void release(void* p) noexcept {static_cast<FakeCom*>(p)->refs.fetch_sub(1);}
struct Callbacks {
  ldb_m102::Registry registry{2,{&addRef,&release},8};
  int retireCalls=0,failRetireAt=0,published=0;
  static bool create(void* context,const DeviceKey&,const ResourceToken& t,
                     void* object) {
    return static_cast<Callbacks*>(context)->registry.registerExact(t,object)
      ==ldb_m102::Status::Ok;
  }
  static bool retire(void* context,const DeviceKey&,const ResourceToken& t) {
    auto& c=*static_cast<Callbacks*>(context);
    ++c.retireCalls;
    if(c.failRetireAt && c.retireCalls==c.failRetireAt)return false;
    return c.registry.unregisterExact(t)==ldb_m102::Status::Ok;
  }
  static bool uid(void*,const DeviceKey&,uint64_t,uint32_t) {
    return true; // synthetic original authenticated-UID oracle
  }
  static bool pin(void*,const DeviceKey&,const ResourceToken&,
                  ldb_m105::PinnedResource*) {return false;}
  static void releasePin(void*,const DeviceKey&,
                         ldb_m105::PinnedResource*) {}
  static bool reply(void* context,const Receipt&) {
    ++static_cast<Callbacks*>(context)->published;
    return true; // simulated nonblocking genuine old reply commit
  }
  ldb_m105::ResourceApi api() {
    return {this,&create,&retire,&pin,&releasePin,&uid};
  }
  ReplyLane lane() {return {this,&reply};}
};
using L=Ledger<8>;
void liveResourcesPinBusyThenSafeReset(){
  Callbacks callback;
  L ledger;
  assert(ledger.install(kDevice,callback.api(),callback.lane(),contract));
  FakeCom vb,ib,tex;
  assert(ledger.created(kDevice,0xf0000001u,Kind::VertexBuffer,&vb,1,10));
  assert(ledger.created(kDevice,0xf0000002u,Kind::IndexBuffer,&ib,2,11));
  assert(ledger.created(kDevice,0xf0000003u,Kind::Texture2D,&tex,3,12));
  assert(callback.published==3 && callback.registry.counters().liveSlots==3);
  ResourceToken t{};
  assert(ledger.current(kDevice,0xf0000001u,&t));
  ldb_m102::Pin pinned;
  assert(callback.registry.acquire(t,pinned)==ldb_m102::Status::Ok);
  assert(vb.refs==2); // Registry's one COM AddRef; Pin shares owner without an extra AddRef
  // Source-provided booleans cannot grant a Reset. This fixture only tests
  // necessary negative gates; in game M must independently authenticate STOP.
  assert(ledger.revokeLiveForAuthenticatedReset(kDevice,false,true)
         ==L::EpochRevocation::Denied);
  assert(ledger.revokeLiveForAuthenticatedReset(kDevice,true,false)
         ==L::EpochRevocation::Denied);
  auto foreign=kDevice;foreign.deviceEpoch++;
  assert(ledger.revokeLiveForAuthenticatedReset(foreign,true,true)
         ==L::EpochRevocation::Denied);
  assert(callback.registry.counters().liveSlots==3);
  assert(ledger.revokeLiveForAuthenticatedReset(kDevice,true,true)
         ==L::EpochRevocation::AllRetired);
  assert(callback.published==3); // NO invented source Retire UID or reply
  assert(callback.retireCalls==3 && ledger.quiescent());
  assert(callback.registry.counters().liveSlots==0);
  assert(callback.registry.counters().outstandingPins==1);
  assert(callback.registry.reset(3)==ldb_m102::Status::Busy);
  pinned.release();
  assert(callback.registry.counters().outstandingPins==0);
  assert(vb.refs==1 && ib.refs==1 && tex.refs==1);
  assert(callback.registry.reset(3)==ldb_m102::Status::Ok);
  assert(ledger.clearAfterDrain());
}
void partialBulkRetireIsTerminal(){
  Callbacks cb;cb.failRetireAt=2;
  L ledger;assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  FakeCom vb,tex;
  assert(ledger.created(kDevice,93,Kind::VertexBuffer,&vb,1,2));
  assert(ledger.created(kDevice,94,Kind::Texture2D,&tex,2,3));
  assert(ledger.revokeLiveForAuthenticatedReset(kDevice,true,true)
         ==L::EpochRevocation::Indeterminate);
  assert(cb.retireCalls==2 && ledger.faulted());
  assert(!ledger.quiescent() && !ledger.clearAfterDrain());
  assert(cb.registry.counters().liveSlots==1);
  assert(ledger.revokeLiveForAuthenticatedReset(kDevice,true,true)
         ==L::EpochRevocation::Denied);
  assert(cb.retireCalls==2 && cb.published==2);
  assert(vb.refs==1 && tex.refs==2);
  // Shut down solely for this isolated fixture's cleanup, NOT old-epoch Reset.
  cb.registry.shutdown();
}
void noActiveIsNotSyntheticRetirement(){
  Callbacks cb;L ledger;
  assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  assert(ledger.revokeLiveForAuthenticatedReset(kDevice,true,true)
         ==L::EpochRevocation::NoLiveResources);
  assert(cb.retireCalls==0 && cb.published==0);
  assert(ledger.quiescent() && ledger.clearAfterDrain());
}

using ldb_m102_m105_host_revoke::revokeAndRetireOriginalEpoch;
using Result=ldb_m102_m105_host_revoke::Status;
using Fence=ldb_m102_original_loan::HostLoanFence;
// These predicates are MOCKS. They model an independently verified
// physical original ProducerState STOP and original Host 0xfffc loan drain;
// they do NOT establish real x86/Host cross-process authorization.
void coordinatorBlocksUnverifiedAndLivePin(){
  Callbacks cb;L ledger;
  assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  FakeCom vb,ib,tex;
  assert(ledger.created(kDevice,11,Kind::VertexBuffer,&vb,2,7));
  assert(ledger.created(kDevice,12,Kind::IndexBuffer,&ib,3,8));
  assert(ledger.created(kDevice,13,Kind::Texture2D,&tex,4,9));
  ResourceToken t{};
  assert(ledger.current(kDevice,11,&t));
  ldb_m102::Pin pinned;
  assert(cb.registry.acquire(t,pinned)==ldb_m102::Status::Ok);
  Fence fence(kDevice);
  int finishes=0,probes=0;
  bool sourceStop=false;
  auto probe=[&](){
    ++probes;
    return sourceStop && cb.registry.counters().outstandingPins==0;
  };
  auto finish=[&](){
    ++finishes;
    if(!ledger.quiescent() || cb.registry.counters().liveSlots)
      return false;
    if(cb.registry.reset(3)!=ldb_m102::Status::Ok)return false;
    return ledger.clearAfterDrain();
  };
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::UnprovenPreflight);
  assert(!fence.closed() && cb.retireCalls==0 && finishes==0);
  sourceStop=true;
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::UnprovenPreflight);
  assert(!fence.closed() && cb.retireCalls==0 && finishes==0);
  pinned.release();
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::Retired);
  assert(fence.closed() && fence.snapshot().committed &&
         !fence.poisoned() && cb.retireCalls==3 &&
         cb.published==3 && finishes==1);
  assert(cb.registry.epoch()==3);
  assert(vb.refs==1 && ib.refs==1 && tex.refs==1);
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::AlreadyRetired);
  assert(finishes==1 && cb.retireCalls==3);
}
void coordinatorOldTicketClosesBeforeRevoke(){
  Callbacks cb;L ledger;
  assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  FakeCom vb;
  assert(ledger.created(kDevice,11,Kind::VertexBuffer,&vb,2,7));
  Fence fence(kDevice);
  auto ticket=fence.acquireBeforeEndpoint(kDevice);
  assert(ticket);
  int detach=0;
  const auto probe=[](){return true;}; // synthetic trusted stop
  const auto finish=[&](){
    ++detach;
    assert(ledger.quiescent());
    assert(cb.registry.counters().liveSlots==0);
    return cb.registry.reset(3)==ldb_m102::Status::Ok &&
           ledger.clearAfterDrain();
  };
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::ClosedBorrowStillOutstanding);
  assert(fence.closed() && !fence.poisoned());
  assert(cb.retireCalls==0 && detach==0 && vb.refs==2);
  assert(!fence.acquireBeforeEndpoint(kDevice)); // no reborrow
  ticket.finish(true); // actual original credit return (fixture surrogate)
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::Retired);
  assert(cb.retireCalls==1 && detach==1 && vb.refs==1);
}
void coordinatorPhysicalStopChangesAfterClose(){
  Callbacks cb;L ledger;
  assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  FakeCom vb;
  assert(ledger.created(kDevice,11,Kind::VertexBuffer,&vb,2,7));
  Fence fence(kDevice);
  int observations=0,detaches=0;
  auto probe=[&](){return ++observations==1;};
  auto finish=[&](){++detaches;return true;};
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::IrreversibleFailure);
  assert(fence.closed() && fence.poisoned());
  assert(observations==2 && cb.retireCalls==0 && detaches==0);
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::IrreversibleFailure);
  assert(observations==2 && cb.retireCalls==0);
  cb.registry.shutdown();
}
void coordinatorPartialRetirementNeverRetries(){
  Callbacks cb;cb.failRetireAt=2;L ledger;
  assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  FakeCom vb,tex;
  assert(ledger.created(kDevice,11,Kind::VertexBuffer,&vb,2,7));
  assert(ledger.created(kDevice,12,Kind::Texture2D,&tex,3,8));
  Fence fence(kDevice);
  int detaches=0;
  const auto probe=[](){return true;};
  auto finish=[&](){++detaches;return true;};
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::IrreversibleFailure);
  assert(ledger.faulted() && fence.poisoned() &&
         cb.retireCalls==2 && detaches==0 && vb.refs==1);
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,finish)
         ==Result::IrreversibleFailure);
  assert(cb.retireCalls==2 && detaches==0);
  cb.registry.shutdown();
}
void coordinatorS3AdvancedThenHostDetachedFailed(){
  Callbacks cb;L ledger;
  assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  FakeCom tex;
  assert(ledger.created(kDevice,11,Kind::Texture2D,&tex,2,7));
  Fence fence(kDevice);
  int calls=0;
  const auto probe=[](){return true;};
  auto failure=[&](){
    ++calls;
    assert(ledger.quiescent());
    assert(cb.registry.counters().liveSlots==0);
    // Physical S3 Registry epoch was irreversibly advanced. Later Host
    // ingress detach REFUSES: no second callback or false BUSY retry.
    assert(cb.registry.reset(3)==ldb_m102::Status::Ok);
    return false;
  };
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,failure)
         ==Result::IrreversibleFailure);
  assert(cb.registry.epoch()==3 && calls==1 && fence.poisoned());
  assert(revokeAndRetireOriginalEpoch(fence,ledger,kDevice,probe,failure)
         ==Result::IrreversibleFailure);
  assert(calls==1);
  assert(ledger.quiescent() && ledger.clearAfterDrain());
  assert(tex.refs==1);
}
void coordinatorWrongDeviceKeyFailsBeforeSeal(){
  Callbacks cb;L ledger;
  assert(ledger.install(kDevice,cb.api(),cb.lane(),contract));
  FakeCom vb;
  assert(ledger.created(kDevice,11,Kind::VertexBuffer,&vb,2,7));
  Fence fence(kDevice);
  int probes=0,finishes=0;
  auto foreign=kDevice;foreign.hostDeviceId++;
  assert(revokeAndRetireOriginalEpoch(fence,ledger,foreign,
      [&](){++probes;return true;},
      [&](){++finishes;return true;})
      ==Result::UnprovenPreflight);
  assert(!fence.closed() && cb.retireCalls==0 &&
         probes==0 && finishes==0);
  cb.registry.shutdown();
}
}
int main(){
  liveResourcesPinBusyThenSafeReset();
  partialBulkRetireIsTerminal();
  noActiveIsNotSyntheticRetirement();
  coordinatorBlocksUnverifiedAndLivePin();
  coordinatorOldTicketClosesBeforeRevoke();
  coordinatorPhysicalStopChangesAfterClose();
  coordinatorPartialRetirementNeverRetries();
  coordinatorS3AdvancedThenHostDetachedFailed();
  coordinatorWrongDeviceKeyFailsBeforeSeal();
  std::puts("S3_M105_REAL_LEDGER_LIVE_EPOCH_REVOKE_PASS"
            " real_registry=1 active_vb_ib_texture=3"
            " no_synthetic_destroy_uid=1 pin_blocks_strict_reset=1"
            " partial_retire_poison=1 original_client_stop_authenticated=0"
            " ordered_fence_live_revoke=1"
            " recheck_stop_poison=1 no_duplicate_reset=1"
            " game_reset=0");
}

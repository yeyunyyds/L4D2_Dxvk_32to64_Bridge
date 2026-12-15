// SPDX-License-Identifier: MIT
#include "m102_registry.h"
#include <mutex>
#include <atomic>
#include <unordered_map>
#include <utility>
#include <new>
#include <limits>

namespace ldb_m102 {
class Object {
public:
  Object(void* p, Refs refs) noexcept : p_(p), refs_(refs) { refs_.addRef(p_); }
  ~Object() noexcept { refs_.release(p_); }
  void* get() const noexcept { return p_; }
  std::atomic<uint64_t> livePins{0};
private:
  void* p_;
  Refs refs_;
};
struct Slot {
  uint32_t generation=0; // high water persists across unregister
  Kind kind=Kind::VertexBuffer;
  std::shared_ptr<Object> obj;
};
class State {
public:
  mutable std::mutex mutex;
  std::unordered_map<uint32_t,Slot> slots;
  uint32_t epoch;
  bool lost=false, closed=false, resetting=false;
  // A Reset cannot race final COM Release from an in-flight Pin or from an
  // ordered Host unregister/replace/deviceLost. No COM callback under mutex.
  uint64_t pendingDrops=0;
  uint64_t lossEvents=0; // distinguishes pre-Reset loss from concurrent new loss
  Counters counts;
  explicit State(uint32_t e):epoch(e){}
};
namespace {
bool tokenShape(const Token& t) noexcept {
  return t.slot!=0 && t.generation!=0 && t.deviceEpoch!=0 &&
    t.reserved==0 && (t.kind==uint16_t(Kind::VertexBuffer) ||
                       t.kind==uint16_t(Kind::IndexBuffer) ||
                       t.kind==uint16_t(Kind::Texture2D));
}
}
Pin::Pin(std::shared_ptr<State> s,std::shared_ptr<Object> o) noexcept
 :state_(std::move(s)),object_(std::move(o)) {}
Pin::Pin(Pin&& other) noexcept
 :state_(std::move(other.state_)),object_(std::move(other.object_)){}
Pin& Pin::operator=(Pin&& other) noexcept {
 if(this!=&other){ release(); state_=std::move(other.state_);
                   object_=std::move(other.object_); }
 return *this;
}
void* Pin::get() const noexcept { return object_ ? object_->get() : nullptr; }
void Pin::release() noexcept {
 auto object=std::move(object_);
 auto s=std::move(state_);
 if(s && object){
   // The Pin remains counted as outstanding until the final Host COM Release
   // callback has actually RETURNED. Otherwise concurrent Reset could
   // advance the device epoch in the middle of native object destruction.
   object->livePins.fetch_sub(1,std::memory_order_relaxed);
   object.reset(); // never invoke the final COM callback with State locked
   std::lock_guard<std::mutex> lock(s->mutex);
   --s->counts.outstandingPins;
   ++s->counts.releases;
 }
}
Registry::Registry(uint32_t deviceEpoch,Refs refs,uint32_t maxSlots)
 :state_(std::make_shared<State>(deviceEpoch)),refs_(refs),maxSlots_(maxSlots) {
 if(deviceEpoch==0 || maxSlots==0) state_->closed=true;
}
Registry::~Registry() noexcept { shutdown(); }

Status Registry::registerExact(const Token& t,void* p) noexcept {
 auto s=state_;
 std::shared_ptr<Object> previous;
 if(!tokenShape(t) || !p || !refs_.addRef || !refs_.release){
   std::lock_guard<std::mutex> lock(s->mutex);++s->counts.rejected;
   return Status::InvalidToken;
 }
 // Constructing the COM owner and AddRef must be OUTSIDE the registry lock.
 // In particular, an unordered_map allocation failure must not accidentally
 // destroy a newly AddRef-ed COM object while still holding the mutex.
 std::shared_ptr<Object> fresh;
 try { fresh=std::make_shared<Object>(p,refs_); }
 catch(const std::bad_alloc&) { return Status::OutOfSlots; }
 Status status=Status::Ok;
 try {
  std::lock_guard<std::mutex> lock(s->mutex);
  if(s->closed)status=Status::Closed;
  else if(s->resetting)status=Status::Busy;
  else if(s->lost)status=Status::DeviceLost;
  else if(t.deviceEpoch!=s->epoch)status=Status::WrongEpoch;
  else {
   auto it=s->slots.find(t.slot);
   if(it!=s->slots.end() &&
      it->second.generation==std::numeric_limits<uint32_t>::max())
     status=Status::EpochExhausted;
   else if(it!=s->slots.end() && t.generation<=it->second.generation)
     status=Status::StaleGeneration;
   else if(it==s->slots.end() && s->slots.size()>=maxSlots_)
     status=Status::OutOfSlots;
   else if(it==s->slots.end()){
     // Allocate the empty map node first. If allocation throws there is no
     // in-lock Slot destructor containing a live COM reference.
     auto placed=s->slots.try_emplace(t.slot);
     auto& slot=placed.first->second;
     slot.generation=t.generation;slot.kind=Kind(t.kind);
     slot.obj=std::move(fresh);
     ++s->counts.liveSlots;
   } else {
     auto& slot=it->second;
     previous=std::move(slot.obj);
     slot.generation=t.generation;slot.kind=Kind(t.kind);
     slot.obj=std::move(fresh);
     if(previous){
       ++s->counts.replacements;
       if(previous->livePins.load(std::memory_order_relaxed))
         ++s->counts.retiredWhilePinned;
       ++s->pendingDrops;
     }else ++s->counts.liveSlots;
   }
   if(status==Status::Ok){
     ++s->counts.registrations;++s->counts.allocations;
   }
  }
 }catch(const std::bad_alloc&) { status=Status::OutOfSlots; }
 // Both old and unused new COM owners leave only AFTER mutex destruction.
 const bool replaced=bool(previous);
 previous.reset();
 if(replaced){
   std::lock_guard<std::mutex> lock(s->mutex);
   --s->pendingDrops;
 }
 return status;
}
Status Registry::unregisterExact(const Token& t) noexcept {
 auto s=state_;std::shared_ptr<Object> old;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  if(s->closed)return Status::Closed;
  if(s->resetting)return Status::Busy;
  if(s->lost)return Status::DeviceLost;
  if(!tokenShape(t))return Status::InvalidToken;
  if(t.deviceEpoch!=s->epoch)return Status::WrongEpoch;
  auto it=s->slots.find(t.slot);
  if(it==s->slots.end())return Status::NotFound;
  auto& slot=it->second;
  if(t.generation!=slot.generation)return Status::StaleGeneration;
  if(t.kind!=uint16_t(slot.kind))return Status::WrongKind;
  if(!slot.obj)return Status::NotFound;
  old=std::move(slot.obj);
  if(old->livePins.load(std::memory_order_relaxed))
    ++s->counts.retiredWhilePinned;
  --s->counts.liveSlots;++s->counts.unregisters;
  ++s->pendingDrops;
 }
 old.reset();
 {std::lock_guard<std::mutex> lock(s->mutex);--s->pendingDrops;}
 return Status::Ok;
}
Status Registry::acquire(const Token& t,Pin& out) noexcept {
 // Reassigning output is not allowed to leak any previously acquired pin.
 out.release();
 auto s=state_;
 std::lock_guard<std::mutex> lock(s->mutex);
 ++s->counts.resolves;
 auto fail=[&](Status status) {++s->counts.resolveFailures;return status;};
 if(s->closed)return fail(Status::Closed);
 if(s->resetting)return fail(Status::Busy);
 if(s->lost)return fail(Status::DeviceLost);
 if(!tokenShape(t))return fail(Status::InvalidToken);
 if(t.deviceEpoch!=s->epoch)return fail(Status::WrongEpoch);
 auto it=s->slots.find(t.slot);
 if(it==s->slots.end())return fail(Status::NotFound);
 const auto& slot=it->second;
 if(t.generation!=slot.generation)return fail(Status::StaleGeneration);
 if(t.kind!=uint16_t(slot.kind))return fail(Status::WrongKind);
 if(!slot.obj)return fail(Status::NotFound);
 if(s->counts.outstandingPins==std::numeric_limits<uint64_t>::max())
   return fail(Status::Refusal);
 ++s->counts.pins;++s->counts.outstandingPins;
 slot.obj->livePins.fetch_add(1,std::memory_order_relaxed);
 out=Pin(s,slot.obj);
 return Status::Ok;
}
Status Registry::preflightHostEpochRevocation(
    uint32_t expectedOldEpoch) const noexcept {
  auto s=state_;
  std::lock_guard<std::mutex> lock(s->mutex);
  if(s->closed)return Status::Closed;
  // A PRIOR DeviceLost is precisely why an original Reset may be needed.
  // Registry::reset(nextEpoch) accepts a pre-existing lost epoch, but rejects
  // a NEW loss racing the one-way Reset via lossEvents. Preserve that policy.
  // Native Release from deviceLost still blocks through private pendingDrops.
  if(!expectedOldEpoch || expectedOldEpoch!=s->epoch)return Status::WrongEpoch;
  if(s->resetting || s->counts.outstandingPins || s->pendingDrops)
    return Status::Busy;
  return Status::Ok; // resources may still be live and will be retired later
}
Status Registry::preflightLostHostEpochOwnershipDrained(
    uint32_t expectedOldEpoch) const noexcept {
  auto s=state_;
  std::lock_guard<std::mutex> lock(s->mutex);
  if(s->closed)return Status::Closed;
  if(!expectedOldEpoch || expectedOldEpoch!=s->epoch)return Status::WrongEpoch;
  // An empty-but-NOT-lost Registry cannot authorize dropping Host Ledger
  // records. A DeviceLost observed only on x86 or inferred from HRESULT
  // is NOT this authoritative x64 S3 loss.
  if(!s->lost || !s->lossEvents)return Status::Refusal;
  // Public liveSlots/outstandingPins alone omit native pendingDrops.
  if(s->resetting || s->counts.outstandingPins || s->pendingDrops ||
     !s->slots.empty() || s->counts.liveSlots)return Status::Busy;
  return Status::Ok;
}
Status Registry::reset(uint32_t nextEpoch) noexcept {
 auto s=state_;std::unordered_map<uint32_t,Slot> prior;
 uint64_t lossBefore=0;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  ++s->counts.resetAttempts;
  if(s->closed)return Status::Closed;
  if(s->resetting)return Status::Busy;
  if(nextEpoch==0 || nextEpoch<=s->epoch)return Status::EpochExhausted;
  if(s->counts.outstandingPins || s->pendingDrops){
    ++s->counts.resetBusy;return Status::Busy;
  }
  lossBefore=s->lossEvents;
  s->resetting=true; // block concurrent create/acquire until all COM releases return
  prior.swap(s->slots);s->counts.liveSlots=0;
 }
 prior.clear(); // no COM Release callback is invoked while State locked
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  s->resetting=false;
  if(s->closed)return Status::Closed; // concurrent shutdown wins
  if(s->lossEvents!=lossBefore)return Status::DeviceLost; // only NEW loss wins
  s->epoch=nextEpoch;s->lost=false;
 }
 return Status::Ok;
}
void Registry::deviceLost() noexcept {
 auto s=state_;std::unordered_map<uint32_t,Slot> prior;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  s->lost=true;++s->lossEvents;prior.swap(s->slots);s->counts.liveSlots=0;
  ++s->pendingDrops;
 }
 prior.clear();
 {std::lock_guard<std::mutex> lock(s->mutex);--s->pendingDrops;}
}
void Registry::shutdown() noexcept {
 auto s=state_;std::unordered_map<uint32_t,Slot> prior;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  s->closed=true;prior.swap(s->slots);s->counts.liveSlots=0;
  ++s->pendingDrops;
 }
 prior.clear();
 {std::lock_guard<std::mutex> lock(s->mutex);--s->pendingDrops;}
}
Counters Registry::counters() const noexcept {
 std::lock_guard<std::mutex> lock(state_->mutex);return state_->counts;
}
uint32_t Registry::epoch() const noexcept {
 std::lock_guard<std::mutex> lock(state_->mutex);return state_->epoch;
}
} // namespace ldb_m102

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
  bool lost=false, closed=false;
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
   { std::lock_guard<std::mutex> lock(s->mutex);
     if(s->counts.outstandingPins){--s->counts.outstandingPins;}
     if(object->livePins.load(std::memory_order_relaxed))
       object->livePins.fetch_sub(1,std::memory_order_relaxed);
     ++s->counts.releases;
   }
   // Drop the final COM owner ref OUTSIDE lock, preventing callback reentry.
   object.reset();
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
 try {
  std::lock_guard<std::mutex> lock(s->mutex);
  if(s->closed)return Status::Closed;
  if(s->lost)return Status::DeviceLost;
  if(t.deviceEpoch!=s->epoch)return Status::WrongEpoch;
  auto it=s->slots.find(t.slot);
  if(it!=s->slots.end()){
    if(it->second.generation==std::numeric_limits<uint32_t>::max())
      return Status::EpochExhausted;
    if(t.generation<=it->second.generation)return Status::StaleGeneration;
  } else if(s->slots.size()>=maxSlots_)return Status::OutOfSlots;
  // Acquire the registry's COM reference while the Host ordered create still
  // owns p. No pointer or callback is serialized into M100 shared bytes.
  auto fresh=std::make_shared<Object>(p,refs_);
  if(it==s->slots.end()){
    Slot slot; slot.generation=t.generation;
    slot.kind=Kind(t.kind);slot.obj=fresh;
    s->slots.emplace(t.slot,std::move(slot));
    ++s->counts.liveSlots;
  } else {
    auto& slot=it->second;
    previous=std::move(slot.obj);
    slot.generation=t.generation;slot.kind=Kind(t.kind);
    slot.obj=std::move(fresh);
    if(previous){++s->counts.replacements;
      if(previous->livePins.load(std::memory_order_relaxed))
        ++s->counts.retiredWhilePinned;
    }else ++s->counts.liveSlots;
  }
  ++s->counts.registrations;++s->counts.allocations;
 }catch(const std::bad_alloc&) {return Status::OutOfSlots;}
 previous.reset(); // never call COM Release under registry mutex
 return Status::Ok;
}
Status Registry::unregisterExact(const Token& t) noexcept {
 auto s=state_;std::shared_ptr<Object> old;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  if(s->closed)return Status::Closed;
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
 }
 old.reset();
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
Status Registry::reset(uint32_t nextEpoch) noexcept {
 auto s=state_;std::unordered_map<uint32_t,Slot> prior;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  ++s->counts.resetAttempts;
  if(s->closed)return Status::Closed;
  if(nextEpoch==0 || nextEpoch<=s->epoch)return Status::EpochExhausted;
  if(s->counts.outstandingPins){++s->counts.resetBusy;return Status::Busy;}
  prior.swap(s->slots);s->counts.liveSlots=0;
  s->epoch=nextEpoch;s->lost=false;
 }
 prior.clear(); // release COM owners after dropping lock
 return Status::Ok;
}
void Registry::deviceLost() noexcept {
 auto s=state_;std::unordered_map<uint32_t,Slot> prior;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  s->lost=true;prior.swap(s->slots);s->counts.liveSlots=0;
 }
 prior.clear();
}
void Registry::shutdown() noexcept {
 auto s=state_;std::unordered_map<uint32_t,Slot> prior;
 {
  std::lock_guard<std::mutex> lock(s->mutex);
  s->closed=true;prior.swap(s->slots);s->counts.liveSlots=0;
 }
 prior.clear(); // pins may outlive Registry object; State is shared
}
Counters Registry::counters() const noexcept {
 std::lock_guard<std::mutex> lock(state_->mutex);return state_->counts;
}
uint32_t Registry::epoch() const noexcept {
 std::lock_guard<std::mutex> lock(state_->mutex);return state_->epoch;
}
} // namespace ldb_m102

// SPDX-License-Identifier: MIT
// Generic PSCS packet seam. No legacy Command/Encoder dependency.
// Caller owns the same session submission gate as the typed scalar path.
#pragma once
#include "stream.h"
#include "ipc_full/upload_pool.h"
#include <array>
#include <utility>
namespace pscs_core {
using ldb_full::Descriptor;
using ldb_full::UploadPool;

// Bounded wait using the same forward credits as the original production pool.
class UploadWait {
  Channel& channel;
  StreamWriter& writer;
  uint32_t timeout;
  uint32_t waits=0;
  bool alive()const{
    return channel.healthy()&&!channel.shared().cold.consumerClosed.load(std::memory_order_acquire);
  }
  template<class F> bool waitFor(F&& attempt){
    if(!alive())return false;
    if(attempt())return true;
    writer.flush();
    ++waits;
    Metrics metrics;
    bool success=false;
    const auto r=channel.wait(true,[&]{
      return !alive()||success||(success=attempt());
    },timeout,128,channel.shared().cold.consumerPid.load(std::memory_order_acquire),metrics);
    // Ownership remains with the caller if an attempt succeeded. It must
    // separately check health before publishing; never lose an allocated lease.
    return success&&r==ldb_ipc_v2::Result::Success;
  }
public:
  UploadWait(Channel& ch,StreamWriter& w,uint32_t timeoutMs=2000)
    :channel(ch),writer(w),timeout(timeoutMs){require(timeoutMs>0,"upload wait budget");}
  bool allocate(UploadPool& pool,uint32_t bytes,Descriptor& out){
    if(!bytes||bytes>pool.capacity())return false;
    bool owned=false;
    try{
      const bool ok=waitFor([&]{return owned=pool.allocate(bytes,out);});
      if(ok&&alive())return true;
    }catch(...){if(owned)pool.abort(out);throw;}
    if(owned)pool.abort(out);
    return false;
  }
  bool grow(UploadPool& pool,Descriptor& d,uint32_t bytes,bool borrowed){
    if(!bytes||bytes>pool.capacity())return false;
    return waitFor([&]{return pool.grow(d,bytes,borrowed);})&&alive();
  }
  uint32_t waitCount()const{return waits;}
};

// Generic inline bodies use the same 32-bit scalar and length-prefixed,
// four-byte-aligned blob layout as existing bridge handlers. External bodies
// carry ONLY the production upload descriptor in the new record.
class PacketBuilder {
  UploadPool& pool;
  UploadWait* backpressure;
  std::array<uint8_t,MaxBody> local{};
  Descriptor lease{};
  uint32_t used=0;
  bool external=false,borrowed=false,open=false,done=false,invalid=false;
  uint8_t* data(){return external?pool.pointer(lease):local.data();}
  void checkOpen()const{require(!done&&!open&&!invalid,"packet state");}
  bool ensure(uint32_t n,bool reserve){
    if(done||invalid||open||n>pool.capacity()||used>pool.capacity()-n)return false;
    const uint32_t total=used+n;
    if(!external&&total<=MaxBody&&!reserve)return true;
    if(!external){
      Descriptor d{};
      if(!(backpressure?backpressure->allocate(pool,total,d):pool.allocate(total,d)))return false;
      lease=d;external=true;
      if(used)std::memcpy(pool.pointer(lease),local.data(),used);
      lease.bytes=used;
      return true;
    }
    lease.bytes=used;
    return backpressure?backpressure->grow(pool,lease,total,borrowed):pool.grow(lease,total,borrowed);
  }
  static uint32_t blobWire(uint32_t n){
    require(n<=UINT32_MAX-7,"blob length");
    return 4+((n+3)&~3u);
  }
public:
  explicit PacketBuilder(UploadPool& p,UploadWait* wait=nullptr):pool(p),backpressure(wait){}
  PacketBuilder(const PacketBuilder&)=delete;
  PacketBuilder& operator=(const PacketBuilder&)=delete;
  ~PacketBuilder() noexcept{
    if(external&&!done){try{pool.abort(lease);}catch(...){std::terminate();}}
  }
  uint32_t bytes()const{return used;}
  bool isExternal()const{return external;}
  bool scalars(const uint32_t* words,uint32_t n){
    checkOpen();
    if(!n)return true;
    if(!words||n>UINT32_MAX/4||!ensure(n*4,false)){invalid=true;return false;}
    std::memcpy(data()+used,words,n*4);used+=n*4;return true;
  }
  bool scalar(uint32_t v){return scalars(&v,1);}
  bool blob(const void* p,uint32_t n){
    checkOpen();const auto wire=blobWire(n);
    if((n&&!p)||!ensure(wire,false)){invalid=true;return false;}
    auto* dst=data()+used;std::memcpy(dst,&n,4);
    if(n)std::memcpy(dst+4,p,n);
    if(wire-4-n)std::memset(dst+4+n,0,wire-4-n);
    used+=wire;return true;
  }
  // Borrowed storage must be external and cannot move afterwards. Reserve
  // complete final body capacity before exposing the pointer, where known.
  uint8_t* reserveBlob(uint32_t n,uint32_t tailBytes=0){
    checkOpen();const auto wire=blobWire(n);
    if(tailBytes>UINT32_MAX-wire||!ensure(wire+tailBytes,true)){invalid=true;return nullptr;}
    auto* dst=data()+used;std::memcpy(dst,&n,4);
    if(wire-4-n)std::memset(dst+4+n,0,wire-4-n);
    used+=wire;borrowed=open=true;return dst+4;
  }
  void endBlob(){require(open&&!done&&!invalid,"end blob state");open=false;}
  // A failed publication is fatal to the session; a published lease is never
  // aborted or recycled by this builder. The caller must fault both directions.
  void publish(StreamWriter& writer,uint16_t opcode,uint32_t uid,uint32_t object){
    checkOpen();
    if(external){
      require(used!=0,"empty external packet");
      lease.bytes=used;pool.publish(lease);done=true;
      writer.append({opcode,Lane::Upload,uid,object,sizeof(Descriptor)},&lease);
    }else{
      writer.append({opcode,Lane::Generic,uid,object,used},local.data());
      done=true;
    }
  }
};

// Reader's initial reference is scoped to dispatch; explicit pins retain the
// same lease independently for legacy Lock/reserved-data lifetimes.
class PacketView {
  UploadPool& pool;
  Channel& channel;
  Descriptor lease{};
  const uint8_t* p=nullptr;
  uint32_t size=0,pos=0;
  bool external=false,active=false;
  void release(){
    if(active){
      active=false;
      if(pool.release(lease))require(channel.notifyCredits(),"packet lease credit");
    }
  }
public:
  PacketView(UploadPool& up,Channel& ch,const Header& h,const uint8_t* body):pool(up),channel(ch){
    require(h.lane==Lane::Generic||h.lane==Lane::Upload,"generic lane");
    if(h.lane==Lane::Upload){
      require(h.bytes==sizeof(Descriptor)&&body,"generic descriptor");
      std::memcpy(&lease,body,sizeof(lease));
      require(lease.bytes%4==0,"external packet alignment");
      p=pool.acquire(lease);size=lease.bytes;external=active=true;
    }else{
      require(h.bytes<=MaxBody&&h.bytes%4==0&&(!h.bytes||body),"generic body");
      p=body;size=h.bytes;
    }
  }
  PacketView(const PacketView&)=delete;
  PacketView& operator=(const PacketView&)=delete;
  ~PacketView() noexcept{
    if(active){
      try{release();}catch(...){channel.fault(Fault::Handler);}
    }
  }
  uint32_t remaining()const{return size-pos;}
  bool scalars(uint32_t* out,uint32_t n){
    if(n>remaining()/4||(n&&!out))return false;
    if(n)std::memcpy(out,p+pos,n*4);
    pos+=n*4;return true;
  }
  uint32_t scalar(){uint32_t v=0;require(scalars(&v,1),"packet scalar bounds");return v;}
  const uint8_t* blob(uint32_t& n){
    n=scalar();require(n<=UINT32_MAX-3,"packet blob length");
    const uint32_t padded=(n+3)&~3u;
    require(padded<=remaining(),"packet blob bounds");
    const auto* result=n?p+pos:nullptr;pos+=padded;return result;
  }
  Descriptor retain(){
    require(active&&external,"pin requires external lease");
    pool.retain(lease);return lease;
  }
  void finish(){require(!remaining(),"unconsumed packet body");release();}
};
inline void releasePin(UploadPool& pool,Channel& channel,const Descriptor& d){
  if(pool.release(d))require(channel.notifyCredits(),"pinned lease credit");
}
}

// SPDX-License-Identifier: MIT
#include "m105_original_control_uid_witness.h"
#include <cstdio>
#include <stdexcept>
using namespace ldb_m105_control;
static void ck(bool b,const char* s){if(!b)throw std::runtime_error(s);}
int main(){
 try{
  const ldb_m105::DeviceKey device{0xaaaabbbbccccddddULL,1,3,0x10000};
  const uint32_t x86Device=0xf0042001u;
  OriginalOrderedWitness first{};
  ck(first.arm(device,x86Device,0,0,true),
     "new original queue cursor zero is valid");
  Hint firstHint{};
  ck(create(x86Device,1,ldb_m100::Kind::VertexBuffer,Event::Create,
            0,0,firstHint),"first original command UID0 ordinal0");
  ck(first.observe(device,0,1,ldb_m100::Kind::VertexBuffer,
                   Event::Create,&firstHint,sizeof(firstHint)),
     "original first lifecycle command 0 accepted after empty handshake");
  uint64_t firstOrdinal=123;
  ck(OriginalOrderedWitness::lookup(&first,device,0,&firstOrdinal) &&
     firstOrdinal==0,
     "original seq0 UID0 ordinal0 preserved unmodified");
  ck(!first.observe(device,0,1,ldb_m100::Kind::VertexBuffer,
                    Event::Create,&firstHint,sizeof(firstHint)),
     "original seq0 duplicate rejected");
  OriginalOrderedWitness w{};
  ck(!w.arm(device,x86Device,100,200,false),"no unauthenticated install");
  ck(w.arm(device,x86Device,100,200,true),"exact FIFO handshake seed");
  uint64_t out=123;
  ck(!w.originalOrdinal(device,101,&out)&&out==0,
     "no fabricated UID/ordinal before real head");
  Hint h{};
  ck(create(x86Device,0xf5000001u,ldb_m100::Kind::Texture2D,
            Event::Create,105,207,h),"Client original Command UID+ordinal");
  ck(sizeof(h)==32 && w.observe(device,105,0xf5000001u,
       ldb_m100::Kind::Texture2D,Event::Create,&h,sizeof(h)),
     "Host ordered head must carry same source UID/ordinal");
  ck(OriginalOrderedWitness::lookup(&w,device,105,&out)&&out==207,
     "Host UID->original logical ordinal is witnessed");
  ck(OriginalOrderedWitness::verify(&w,device,207,105),
     "S3 exact same-source UID oracle");
  ck(!OriginalOrderedWitness::verify(&w,device,207,106),
     "different UID cannot resolve same resource");
  ck(!w.originalOrdinal(device,104,&out),
     "previous native command cannot borrow newest proof");
  Hint retire{};
  ck(create(x86Device,0xf5000001u,ldb_m100::Kind::Texture2D,
            Event::Retire,109,211,retire),"Client original Destroy");
  ck(w.observe(device,109,0xf5000001u,
       ldb_m100::Kind::Texture2D,Event::Retire,&retire,sizeof(retire)),
     "Host original Destroy logical ordering");
  ck(!w.originalOrdinal(device,105,&out),
     "old original Create UID not reused as Destroy proof");
  ck(OriginalOrderedWitness::verify(&w,device,211,109),
     "current original Destroy UID authority");
  // LDB's patched Present() calls ClientMessage::reset_counter().
  // UID remains global, but original source ordinal restarts at frame 0.
  Hint frameTwo{};
  ck(create(x86Device,0xf5000002u,ldb_m100::Kind::VertexBuffer,
            Event::Create,135,0,frameTwo),
     "next frame Create carries first in-frame ordinal0");
  ck(w.observe(device,135,0xf5000002u,
       ldb_m100::Kind::VertexBuffer,Event::Create,
       &frameTwo,sizeof(frameTwo)),
     "Host accepts real Present frame-counter reset with monotone UID");
  ck(OriginalOrderedWitness::verify(&w,device,0,135),
     "exact UID and reset ordinal authorize current resource only");
  // Real CreateDevice Offer was already observed by the Host at UID300,
  // frame-local ordinal 12. It is a floor, not guessed NEXT 301/13.
  OriginalOrderedWitness completedFence{};
  ck(completedFence.armAfterObservedOriginalFence(
        device,x86Device,300,12,true),
     "observed original FIFO fence may arm with its actual UID");
  Hint oldFence{};
  ck(create(x86Device,87,ldb_m100::Kind::IndexBuffer,
            Event::Create,300,12,oldFence),"old fence resource hint");
  ck(!completedFence.observe(device,300,87,ldb_m100::Kind::IndexBuffer,
          Event::Create,&oldFence,sizeof(oldFence)),
     "already-consumed offer UID must never authorize a resource");
  OriginalOrderedWitness afterFence{};
  ck(afterFence.armAfterObservedOriginalFence(
        device,x86Device,300,12,true),"separate valid observed fence");
  Hint afterPresent{};
  ck(create(x86Device,87,ldb_m100::Kind::IndexBuffer,
            Event::Create,304,0,afterPresent),"real UID gap plus Present");
  ck(afterFence.observe(device,304,87,ldb_m100::Kind::IndexBuffer,
          Event::Create,&afterPresent,sizeof(afterPresent)),
     "higher true UID with frame-local ordinal reset is accepted");
  ck(afterFence.originalOrdinal(device,304,&out) && out==0,
     "real ordinal is observed from same original resource command");
  OriginalOrderedWitness sameCursor{};
  ck(sameCursor.arm(device,x86Device,200,4,true),
     "authenticated immediate next cursor");
  Hint tampered{};
  ck(create(x86Device,123,ldb_m100::Kind::VertexBuffer,Event::Create,
            200,3,tampered),"mismatched immediate ordinal");
  ck(!sameCursor.observe(device,200,123,ldb_m100::Kind::VertexBuffer,
                         Event::Create,&tampered,sizeof(tampered)),
     "immediate next original UID must match its exact cursor ordinal");
  Hint bad=retire;bad.originalUid=110; // wrong original FIFO header UID
  ck(!w.observe(device,109,0xf5000001u,ldb_m100::Kind::Texture2D,
                Event::Retire,&bad,sizeof(bad)) && w.faulted(),
     "malformed proof poisons original epoch");
  ck(!w.originalOrdinal(device,109,&out),
     "poisoning prevents UID replay");
  ck(w.resetAfterDrain(),"drain+epoch barrier reset");
  ck(!w.armed(),"old epoch cannot still be used");
  OriginalOrderedWitness d{};
  ck(d.arm(device,x86Device,101,200,true),"new scope");
  Hint wrong{};
  ck(create(x86Device+1,0xf5000001u,ldb_m100::Kind::VertexBuffer,
            Event::Create,102,201,wrong),"different source device");
  ck(!d.observe(device,102,0xf5000001u,ldb_m100::Kind::VertexBuffer,
                Event::Create,&wrong,sizeof(wrong)),
     "x86 Device wrapper cannot impersonate Host device");
  OriginalOrderedWitness replay{};
  ck(replay.arm(device,x86Device,101,200,true),"replay scope");
  ck(create(x86Device,77,ldb_m100::Kind::IndexBuffer,Event::Create,
            102,201,wrong),"valid first resource event");
  ck(replay.observe(device,102,77,ldb_m100::Kind::IndexBuffer,
                    Event::Create,&wrong,sizeof(wrong)),"first accepted");
  ck(!replay.observe(device,102,77,ldb_m100::Kind::IndexBuffer,
                     Event::Create,&wrong,sizeof(wrong)),
     "same original FIFO UID ordinal may not be replayed");
  std::puts("M105_ORIGINAL_CONTROL_UID_WITNESS_PASS wire32=1 first_seq0_ordinal0=1 source_lock_evidence=1 host_fifo_uid=1 present_counter_reset=1 sparse_ids=1 replay_poison=1");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"M105_ORIGINAL_CONTROL_UID_WITNESS_FAIL %s\n",e.what());
  return 1;
 }
}

// SPDX-License-Identifier: MIT
// Source-neutral S3 Host STOP / actual original FIFO frontier negative tests.
// All "mapped" observations here are explicitly controlled test substitutes:
// NO real C53 cross-process shared STOP witness exists yet.
#include "m102_m105_host_reset_frontier_precheck.h"
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <utility>
using namespace ldb_m102_m105_host_frontier;
namespace {
constexpr uint64_t session=0x198220c1ULL, host=0x1f710e23ULL;
Head actualHead() {
  Head h{};
  h.sessionNonce=session;h.hostDeviceId=host;
  h.streamId=3;h.deviceEpoch=2;h.originalX86Device=0x1f3;
  h.originalUid=91;h.originalOrdinal=17;
  h.readerBlockSequence=6;h.producerPublished=7;
  h.opcode=0xfffc;h.actualOwnedHead=true;h.finalRecord=true;
  return h;
}
Stop sealed() {
  Stop s{};
  s.sessionNonce=session;s.hostDeviceId=host;
  s.streamId=3;s.deviceEpoch=2;s.originalX86Device=0x1f3;
  s.offerUid=91;s.nextUid=92;s.offerOrdinal=17;
  s.stopGeneration=123;s.producerPublished=7;
  s.coveredPublishers=AllKnownWriters;
  s.originalWriterSealed=true;s.writerReservationsEmpty=true;
  s.origin=ObservationSource::ReadFromMappedOriginalChannel;
  return s;
}
Result test(const Stop& s,const Head& h,bool pool=true) {
  return auditReadOnlyTwoSnapshots(h,[&](Stop& o){o=s;return true;},
                                   [&](){return pool;});
}
void negativeAndPositive(){
  auto h=actualHead();auto s=sealed();
  assert(test(s,h)==Result::ReadOnlyConsistent);
  // Original C53 UID 0 is a legal first publication; reset proof must
  // preserve that fact even though M's current real Create preceded Reset.
  {auto x=s;auto q=h;x.offerUid=0;x.nextUid=1;q.originalUid=0;
   assert(test(x,q)==Result::ReadOnlyConsistent);}
  {auto x=s;auto q=h;x.offerUid=UINT32_MAX;q.originalUid=UINT32_MAX;
   assert(test(x,q)==Result::WrongHead);}
  assert(test(s,h,false)==Result::ResourceBusy);
  {auto x=s;x.origin=ObservationSource::CopiedFromRequest;
   assert(test(x,h)==Result::UntrustedStop);}
  {auto x=s;x.sessionNonce++;
   assert(test(x,h)==Result::ForeignSession);}
  {auto x=s;x.hostDeviceId++;
   assert(test(x,h)==Result::ForeignSession);}
  {auto x=s;x.deviceEpoch++;
   assert(test(x,h)==Result::ForeignSession);}
  {auto x=s;x.originalX86Device++;
   assert(test(x,h)==Result::ForeignSession);}
  {auto x=s;x.stopGeneration=0;
   assert(test(x,h)==Result::ForeignSession);}
  {auto x=s;x.originalWriterSealed=false;
   assert(test(x,h)==Result::OldWriterNotSealed);}
  {auto x=s;x.writerReservationsEmpty=false;
   assert(test(x,h)==Result::OldWriterNotSealed);}
  for(uint32_t i=0;i<4;++i) {
    auto x=s;x.coveredPublishers &=~(uint32_t(1)<<i);
    assert(test(x,h)==Result::MissingPublisherCoverage);
  }
  {auto x=h;x.opcode=0xfffe;
   assert(test(s,x)==Result::WrongHead);}
  {auto x=h;x.finalRecord=false;
   assert(test(s,x)==Result::WrongHead);}
  {auto x=h;x.actualOwnedHead=false;
   assert(test(s,x)==Result::WrongHead);}
  {auto x=h;x.externalBorrow=true;
   assert(test(s,x)==Result::WrongHead);}
  {auto x=h;x.writerSide=true;
   assert(test(s,x)==Result::WrongHead);}
  {auto x=h;x.originalUid++;
   assert(test(s,x)==Result::WrongHead);}
  {auto x=s;x.nextUid++;
   assert(test(x,h)==Result::WrongHead);}
  {auto x=h;x.readerBlockSequence=UINT64_MAX;
   assert(test(s,x)==Result::WrongHead);}
  {auto x=h;x.producerPublished++;
   assert(test(s,x)==Result::FuturePublication);}
  {auto x=s;x.producerPublished++;
   assert(test(x,h)==Result::FuturePublication);}
}
void twoSidedHeadAndStopDrift(){
  const auto s=sealed();
  const auto h=actualHead();
  int hostReads=0,stopReads=0,poolScans=0;
  // Stable genuine original Host head and stable mapped stop structure:
  // read-only structural success, NOT a verified real writer stop.
  auto result=auditBothFrontiers(
    [&](Head& out){++hostReads;out=h;return true;},
    [&](Stop& out){++stopReads;out=s;return true;},
    [&](){++poolScans;return true;});
  assert(result==Result::ReadOnlyConsistent &&
         hostReads==2 && stopReads==2 && poolScans==1);
  // Source shared witness remains unchanged but the ORIGINAL producer has
  // published a new block during the pool scan: forbid stale authorization.
  hostReads=0;stopReads=0;poolScans=0;
  result=auditBothFrontiers(
    [&](Head& out){
      out=h;
      if(++hostReads==2)out.producerPublished++;
      return true;
    },
    [&](Stop& out){++stopReads;out=s;return true;},
    [&](){++poolScans;return true;});
  assert(result==Result::ChangedDuringScan &&
         hostReads==2 && stopReads==2 && poolScans==1);
  // The Host reader no longer owns this exact 0xfffc Reset head after scan.
  hostReads=0;
  result=auditBothFrontiers(
    [&](Head& out){
      out=h;
      if(++hostReads==2)out.actualOwnedHead=false;
      return true;
    },
    [&](Stop& out){out=s;return true;},[]{return true;});
  assert(result==Result::ChangedDuringScan);
  // A busy original pool is an immediate refusal; don't read subsequent
  // frontier observations and invent a usable stop proof.
  hostReads=0;stopReads=0;poolScans=0;
  result=auditBothFrontiers(
    [&](Head& out){++hostReads;out=h;return true;},
    [&](Stop& out){++stopReads;out=s;return true;},
    [&](){++poolScans;return false;});
  assert(result==Result::ResourceBusy &&
         hostReads==1 && stopReads==1 && poolScans==1);
  // The second shared-memory acquire read can fail, never reuse first read.
  hostReads=0;stopReads=0;
  result=auditBothFrontiers(
    [&](Head& out){++hostReads;out=h;return true;},
    [&](Stop& out){
      if(++stopReads==2)return false;
      out=s;return true;
    },
    []{return true;});
  assert(result==Result::Incomplete && stopReads==2);
}

void twoSnapshotDrift(){
  auto s=sealed();auto h=actualHead();
  int count=0;
  auto res=auditReadOnlyTwoSnapshots(h,[&](Stop& out) {
    out=s;
    if(++count==2)out.stopGeneration++;
    return true;
  },[]{return true;});
  assert(res==Result::ChangedDuringScan && count==2);
  count=0;
  res=auditReadOnlyTwoSnapshots(h,[&](Stop& out) {
    out=s;
    if(++count==2)out.producerPublished++;
    return true;
  },[]{return true;});
  assert(res==Result::ChangedDuringScan);
  count=0;
  res=auditReadOnlyTwoSnapshots(h,[&](Stop& out) {
    if(++count==2)return false;
    out=s;return true;
  },[]{return true;});
  assert(res==Result::Incomplete && count==2);
  count=0;
  res=auditReadOnlyTwoSnapshots(h,[&](Stop& out) {
    ++count;out=s;return true;
  },[]{return false;});
  assert(res==Result::ResourceBusy && count==1);
}
} // namespace
int main(){
  negativeAndPositive();twoSnapshotDrift();twoSidedHeadAndStopDrift();
  std::puts("S3_M105_HOST_RESET_FRONTIER_READONLY_PRECHECK_PASS"
            " original_head=1 four_publishers_required=1"
            " second_snapshot_drift_rejected=1 host_frontier_reread=1 future_queue_rejected=1"
            " source_offer_untrusted=1 read_only=1"
            " authenticated_source_stop=0 game_reset=0");
}

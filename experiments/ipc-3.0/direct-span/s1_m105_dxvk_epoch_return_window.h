// SPDX-License-Identifier: MIT
// S1: boundary-only CPU Draw HRESULT evidence for one verified Host epoch.
// No GPU completion or display claim. No per-Draw query/log/lock.
#pragma once
#include "s1_m105_dxvk_v2_draw_return_receipt.h"
#include "m105_m_postreset_rearm_gate.h"
#include <cstdint>
namespace s1_m105_dxvk_epoch {
using ldb_m105_postreset::Key;
using ldb_s1_m105_draw_return::Snapshot;
using ldb_s1_m105_draw_return::ReadThread;
struct Context {
  Key key{};
  uintptr_t module=0; // local module identity, never serialized
  uint32_t ownerThread=0;
  ReadThread reader=nullptr; // resolved once from verified same module
};
struct HostCounts {
  uint64_t deliveredBlocks=0,decodedRecords=0,preflightRejects=0,noReplayStops=0;
};
enum class Result : uint8_t {
  Ready, Captured, Terminal, Missing, ScopeMismatch, BadSnapshot,
  AmbiguousCounts, NotDrained, Poisoned
};
struct Evidence {
  Key key{};
  uint32_t offerUid=0,drainUid=0,lastDrawUid=0,lastHresult=0;
  uint64_t lastDrawOrdinal=0;
  uint64_t registrySubmits=0,drawReturns=0,drawD3DOk=0,drawOther=0,deviceLost=0;
  uint64_t hostDeliveredBlocks=0,hostDecodedRecords=0;
  bool terminal=false;
};
class Window {
  Context scope_{};
  HostCounts hostStart_{};
  Snapshot start_{};
  Evidence pending_{};
  uint32_t offerUid_=0;
  bool opened_=false,captured_=false,poisoned_=false;
  static bool valid(const Snapshot& s) noexcept {
    return s.size==sizeof(Snapshot) &&
      s.abi==ldb_s1_m105_draw_return::Abi &&
      s.fingerprint==ldb_s1_m105_draw_return::Fingerprint && !s.overflow &&
      s.v2DrawD3DOk<=s.v2DrawCallsReturned &&
      s.v2DrawOtherResult==s.v2DrawCallsReturned-s.v2DrawD3DOk &&
      s.v2DrawDeviceLost<=s.v2DrawOtherResult;
  }
  static bool read(const Context& c,Snapshot& s) {
    return c.reader && c.reader(ldb_s1_m105_draw_return::Abi,
        ldb_s1_m105_draw_return::Fingerprint,&s,uint32_t(sizeof(s))) && valid(s);
  }
  bool sameScope(const Context& c) const noexcept {
    return ldb_m105_postreset::same(c.key,scope_.key) && c.module==scope_.module &&
      c.ownerThread==scope_.ownerThread && c.reader==scope_.reader;
  }
  Result fail(Result r) noexcept {poisoned_=true;return r;}
public:
  // Call only after real active Host S3/DXVK attach and successful
  // epoch gate, before ACK publication, on the original FIFO thread.
  // An absent diagnostic export is evidence unavailable, not render failure.
  Result begin(const Context& c,uint32_t actualOfferUid,HostCounts host) {
    if(poisoned_)return Result::Poisoned;
    if(opened_ || !ldb_m105_postreset::valid(c.key) || !c.module ||
       !c.ownerThread || actualOfferUid==UINT32_MAX)return fail(Result::ScopeMismatch);
    if(!c.reader)return Result::Missing;
    Snapshot s{};
    if(!read(c,s))return fail(Result::BadSnapshot);
    scope_=c;start_=s;hostStart_=host;offerUid_=actualOfferUid;
    opened_=true;return Result::Ready;
  }
  // At actual authenticated original Drain head, before destruction of
  // receiver/COM, after old Writer STOP and original pool quiescence.
  // This is still NOT terminal; exact old drain ACK must succeed below.
  Result capture(const Context& c,uint32_t actualDrainUid,HostCounts host,
                 bool originalHeadAndSourceStopAndLoansVerified) {
    if(poisoned_)return Result::Poisoned;
    if(!opened_)return Result::Missing;
    if(captured_ || !sameScope(c) || actualDrainUid==UINT32_MAX ||
       actualDrainUid<=offerUid_)return fail(Result::ScopeMismatch);
    if(!originalHeadAndSourceStopAndLoansVerified)return Result::NotDrained;
    Snapshot end{};
    if(!read(c,end))return fail(Result::BadSnapshot);
    if(end.registryAdmittedV2SubmitCalls<start_.registryAdmittedV2SubmitCalls ||
       end.v2DrawCallsReturned<start_.v2DrawCallsReturned ||
       end.v2DrawD3DOk<start_.v2DrawD3DOk ||
       end.v2DrawOtherResult<start_.v2DrawOtherResult ||
       end.v2DrawDeviceLost<start_.v2DrawDeviceLost ||
       host.deliveredBlocks<hostStart_.deliveredBlocks ||
       host.decodedRecords<hostStart_.decodedRecords ||
       host.preflightRejects<hostStart_.preflightRejects ||
       host.noReplayStops<hostStart_.noReplayStops)
      return fail(Result::AmbiguousCounts);
    Evidence e{};
    e.key=c.key;e.offerUid=offerUid_;e.drainUid=actualDrainUid;
    e.registrySubmits=end.registryAdmittedV2SubmitCalls-start_.registryAdmittedV2SubmitCalls;
    e.drawReturns=end.v2DrawCallsReturned-start_.v2DrawCallsReturned;
    e.drawD3DOk=end.v2DrawD3DOk-start_.v2DrawD3DOk;
    e.drawOther=end.v2DrawOtherResult-start_.v2DrawOtherResult;
    e.deviceLost=end.v2DrawDeviceLost-start_.v2DrawDeviceLost;
    e.hostDeliveredBlocks=host.deliveredBlocks-hostStart_.deliveredBlocks;
    e.hostDecodedRecords=host.decodedRecords-hostStart_.decodedRecords;
    // Current real game typed route: one indexed Draw per block.
    // Any multi-record use, rejected submission or ambiguous partial
    // execution is not a clean conservation window.
    if(host.preflightRejects!=hostStart_.preflightRejects ||
       host.noReplayStops!=hostStart_.noReplayStops ||
       e.hostDeliveredBlocks!=e.hostDecodedRecords ||
       e.registrySubmits!=e.hostDeliveredBlocks ||
       e.drawReturns!=e.registrySubmits ||
       e.drawD3DOk!=e.drawReturns || e.drawOther || e.deviceLost)
      return fail(Result::AmbiguousCounts);
    if(e.drawReturns) {
      if(end.lastVerifiedOriginalUid<=offerUid_ ||
         end.lastVerifiedOriginalUid>=actualDrainUid ||
         end.lastReturnedHresult!=0)return fail(Result::AmbiguousCounts);
      e.lastDrawUid=end.lastVerifiedOriginalUid;
      e.lastDrawOrdinal=end.lastVerifiedOriginalOrdinal;
      e.lastHresult=end.lastReturnedHresult;
    }else if(end.lastVerifiedOriginalUid!=start_.lastVerifiedOriginalUid ||
             end.lastVerifiedOriginalOrdinal!=start_.lastVerifiedOriginalOrdinal ||
             end.lastReturnedHresult!=start_.lastReturnedHresult)
      return fail(Result::AmbiguousCounts);
    pending_=e;captured_=true;return Result::Captured;
  }
  // Only the completed exact original drain response may seal the window.
  // Does not claim the x86 received the reply. Failure poisons this evidence.
  Result seal(Key key,uint32_t actualDrainUid,bool hostDrainCompleted,Evidence& out) noexcept {
    if(poisoned_)return Result::Poisoned;
    if(!captured_ || !hostDrainCompleted ||
       !ldb_m105_postreset::same(key,pending_.key) ||
       actualDrainUid!=pending_.drainUid)return fail(Result::NotDrained);
    pending_.terminal=true;out=pending_;
    opened_=false;captured_=false;scope_={};pending_={};start_={};hostStart_={};
    return Result::Terminal;
  }
};
} // namespace s1_m105_dxvk_epoch

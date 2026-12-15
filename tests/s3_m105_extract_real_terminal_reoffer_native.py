#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile-test actual M #177 Host COMMIT's first irreversible decision only.

Extract verbatim from the REAL current fragment. Dummy objects have no COM,
DXVK, game queue or native D3D9. A positive result ONLY means the precommit
gate would be reached, never that a real Host S3/ACK was installed.
"""
import argparse
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_next_host_real_commit_failstop.inl"
HEAD="    using Outcome=M105NextOriginalHostOutcome;\n"
END="    PreparedOriginalNextEpoch fresh{};"


def extract_guard():
    text=SOURCE.read_text("utf-8")
    if text.count(HEAD)!=1 or text.count(END)!=1:
        raise RuntimeError("S3_TERMINAL_REPEAT_FAIL_CLOSED original Host fragment drift")
    beg=text.index(HEAD)
    end=text.index(END,beg)
    code=text[beg:end]
    first="if(m105NewOriginalHostTerminal_ || session_ || s3_ || loanFence_)"
    if (code.count(first)!=1 or
        code.count("return Outcome::StopAfterMutation;")!=1 or
        code.count("return Outcome::RefusedBeforeMutation;")!=1 or
        code.index(first)>code.index("if(!actualS1SameOfferPrepared ||") or
        "m105PrepareOriginalNextEpochNoAttach(" in code or
        "installRealS3OriginalSession(" in code):
        raise RuntimeError("S3_TERMINAL_REPEAT_FAIL_CLOSED prior global mutation not terminal")
    return code


def generate():
    source=extract_guard()
    preamble=r'''// GENERATED from source-locked original M Host #177 REAL precommit gate.
#include <cstdint>
#include <cstdio>
#include <stdexcept>
namespace ldb_m105_next_host_offer {
enum class Result : uint8_t { CandidateOnlyNeedsS1ComPromotionAndNewS3=6 };
}
struct OriginalOffer {uint32_t expectedDeviceEpoch=2;};
struct Observation {
 bool onlyReadOnlyCandidate=true;
 ldb_m105_next_host_offer::Result result=
     ldb_m105_next_host_offer::Result::CandidateOnlyNeedsS1ComPromotionAndNewS3;
 uint32_t originalUid=11,oldHostSource=4,nextEpoch=2;
};
struct OriginalAccept {uint64_t magic=19;};
bool validOffer(const OriginalOffer& offer,uint32_t,uint32_t) {
 return offer.expectedDeviceEpoch!=0;
}
class OriginalHostOwnerStub {
public:
 bool m105NewOriginalHostTerminal_=false;
 bool session_=false,s3_=false,loanFence_=false;
 enum class M105NextOriginalHostOutcome : uint8_t {
    RefusedBeforeMutation=0,Committed=1,StopAfterMutation=2,
    ReachedPrepareForTest=99
 };
 M105NextOriginalHostOutcome onlyPrecommitDecision(
    const OriginalOffer& offer,uint32_t originalUid,
    uint32_t originalX86Device,void* realHostDevice,
    const Observation& preflight,bool exactSourceAndOwnedRoots,
    bool actualS1SameOfferPrepared,OriginalAccept& originalAck) {
'''
    post=r'''    return Outcome::ReachedPrepareForTest;
 }
};
static void require(bool ok,const char* msg) {
 if(!ok)throw std::runtime_error(msg);
}
int main() {
 try {
  using Outcome=OriginalHostOwnerStub::M105NextOriginalHostOutcome;
  OriginalOffer offer{};
  Observation proof{};
  OriginalAccept ack{};
  OriginalHostOwnerStub host{};
  const auto go=[&](bool ready=true)->Outcome {
    ack.magic=0xdead;
    return host.onlyPrecommitDecision(
      offer,11,4,reinterpret_cast<void*>(uintptr_t(1)),proof,
      ready,ready,ack);
  };
  require(go()==Outcome::ReachedPrepareForTest && !ack.magic,
      "clean original Host must reach separate PREPARE stage");
  host.m105NewOriginalHostTerminal_=true;
  offer.expectedDeviceEpoch=0;proof.onlyReadOnlyCandidate=false;
  require(go(false)==Outcome::StopAfterMutation && !ack.magic,
      "prior irreversible failure overrides malformed reoffer");
  host.m105NewOriginalHostTerminal_=false;
  offer.expectedDeviceEpoch=2;proof.onlyReadOnlyCandidate=true;
  host.session_=true;
  require(go(false)==Outcome::StopAfterMutation,
      "existing Host Session MUST NOT map to legacy S_FALSE");
  host.session_=false;host.s3_=true;
  require(go(false)==Outcome::StopAfterMutation,
      "existing S3 verified registry MUST NOT map to legacy S_FALSE");
  host.s3_=false;host.loanFence_=true;
  require(go(false)==Outcome::StopAfterMutation,
      "existing original FIFO loan fence MUST NOT map to legacy S_FALSE");
  host.loanFence_=false;
  require(go(false)==Outcome::RefusedBeforeMutation,
      "truly clean but invalid offer may refuse BEFORE COM");
  proof.onlyReadOnlyCandidate=false;
  require(go()==Outcome::RefusedBeforeMutation,
      "invalid read-only Host admission stays pre-mutation");
  std::puts("S3_M105_ACTUAL_HOST_TERMINAL_REOFFER_NATIVE_PASS"
      " real_fragment_extracted=1"
      " previous_partial_or_committed_S3_never_S_FALSE=1"
      " truly_pre_mutation_S_FALSE_unchanged=1"
      " no_real_game=1 no_new_ipc=1");
 } catch(const std::exception& e) {
  std::fprintf(stderr,"S3_M105_TERMINAL_REOFFER_NATIVE_FAIL %s\n",e.what());
  return 1;
 }
 return 0;
}
'''
    return preamble+source+post


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    result=generate()
    if args.out.exists():
        raise RuntimeError("S3_TERMINAL_REPEAT_FAIL_CLOSED never overwrite fixture")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(result,"utf-8",newline="\n")
    print("S3_M105_REAL_HOST_PRECOMMIT_SOURCE_EXTRACT_PASS"
          " sha256="+hashlib.sha256(SOURCE.read_bytes()).hexdigest()+
          " input_real_original_fragment=1 clean_or_terminal_semantics=1"
          " no_game=1")

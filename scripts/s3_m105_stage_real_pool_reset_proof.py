#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 staging-only real original Pool/Reader reset loan proof.
Runs AFTER M original Native+C53 source-locked M105 PSCS transport overlay
and BEFORE its actual x86/x64 process extraction. No production changes.
"""
import argparse
import hashlib
import json
from pathlib import Path

def one(source,old,new,label):
    if source.count(old)!=1 or new in source:
        raise RuntimeError(f"original staged {label} source changed")
    return source.replace(old,new)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--m-root",type=Path,required=True)
    a=parser.parse_args()
    m=a.m_root.resolve()
    prepared=m/".deps/dxvk-remix/bridge/src/util/ipc_full"
    pool=prepared/"upload_pool.h"
    queue=prepared/"message_queue.h"
    fixture=m/"tests/ipc-3.0/m105_original_bridge_x86_x64_queue.h"
    original={
        "pool":hashlib.sha256(pool.read_bytes()).hexdigest(),
        "queue":hashlib.sha256(queue.read_bytes()).hexdigest(),
        "fixture":hashlib.sha256(fixture.read_bytes()).hexdigest()
    }
    p=pool.read_text(encoding="utf-8")
    p=one(p,"  uint32_t capacity() const { return m_capacity; }",
    """#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  // True original shared Pool control states and reader-local pin references.
  // Reset slow-path only; NOT called from Draw or user-visible Present.
  // State 1=producer-owned, 2=published/borrowable, 3=released.
  // 3 is safe after original Host release even before producer reaps it.
  uint32_t m105HostUnreturnedLeases() const noexcept {
    if(m_writer)return UINT32_MAX;
    uint32_t count=0;
    for(uint32_t i=0;i<Slots;++i) {
      const auto st=m_leases[i].state.load(std::memory_order_acquire);
      if(m_refs[i] || st==1 || st==2 || st>3)++count;
    }
    return count;
  }
#endif
  uint32_t capacity() const { return m_capacity; }""","original UploadPool")
    pool.write_text(p,encoding="utf-8",newline="\n")
    q=queue.read_text(encoding="utf-8")
    q=one(q,
    """  void m105FinishOriginal() {
    if(!m105Ready())throw std::runtime_error("M105 original queue head");
    m_readCursor=m_readBytes;
    finishRead(); // existing exactly-once original lease credit and FIFO ACK
  }
#endif""",
    """  void m105FinishOriginal() {
    if(!m105Ready())throw std::runtime_error("M105 original queue head");
    m_readCursor=m_readBytes;
    finishRead(); // existing exactly-once original lease credit and FIFO ACK
  }
  uint32_t m105HostUnreturnedPoolLeases() const noexcept {
    return m_writerSide?UINT32_MAX:m_pool.m105HostUnreturnedLeases();
  }
  // Requires the caller already owns the single original Host FIFO reader.
  // Not a reset permit by itself: S2's original x86 writer-stop and Host
  // same UID/ordinal 0xfffc evidence MUST also be independently authenticated.
  bool m105HostPoolQuiescentAfterRead() const noexcept {
    return !m_writerSide && !m_current && m_pins.empty() &&
      m_pool.m105HostUnreturnedLeases()==0;
  }
  bool m105HostOwnedResetHeadLoansReturned() const noexcept {
    if(m_writerSide || !m_current || m_readExternal || m_pins.size() ||
       static_cast<uint16_t>(m_header.command)!=0xfffc ||
       m_pool.m105HostUnreturnedLeases()!=0)return false;
    const auto published=m_channel.shared().producer.published.load(
        std::memory_order_acquire);
    if(uint64_t(published)!=uint64_t(m_sequence)+1u)return false;
    const auto& block=m_channel.block(m_sequence);
    return uint64_t(m_recordsRead)+1u==uint64_t(block.records) &&
           m_readCursor==m_readBytes;
  }
#endif""","original MessageQueue")
    queue.write_text(q,encoding="utf-8",newline="\n")
    f=fixture.read_text(encoding="utf-8")
    f=one(f,"    bool verified=false;\n    const bool s3RealCreditReturned=",
          "    bool s3ObservedActualPoolLoan=false;\n"
          "    bool verified=false;\n    const bool s3RealCreditReturned=",
          "original process fixture probe setup")
    f=one(f,
      "      s3LoanFence,[&](const ldb_m105_provenance::Borrowed& b) {\n"
      "        if(b.blockBytes!=304",
      "      s3LoanFence,[&](const ldb_m105_provenance::Borrowed& b) {\n"
      "        s3ObservedActualPoolLoan =\n"
      "          dr.commands->m105HostUnreturnedPoolLeases()>0 &&\n"
      "          !dr.commands->m105HostPoolQuiescentAfterRead() &&\n"
      "          !dr.commands->m105HostOwnedResetHeadLoansReturned();\n"
      "        if(b.blockBytes!=304",
      "original borrowed original Pool state")
    f=one(f,
       "    m105Check(s3RealCreditReturned && verified &&\n"
       "              s3LoanFence.drained() &&",
       "    m105Check(s3RealCreditReturned && verified &&\n"
       "              s3ObservedActualPoolLoan &&\n"
       "              dr.commands->m105HostUnreturnedPoolLeases()==0 &&\n"
       "              dr.commands->m105HostPoolQuiescentAfterRead() &&\n"
       "              !dr.commands->m105HostOwnedResetHeadLoansReturned() &&\n"
       "              s3LoanFence.drained() &&",
       "original full Reader/Pooled loan drain proof")
    f=one(f,
       '    std::puts("S3_M105_REAL_HOST_ORIGINAL_UPLOADPOOL_LOAN_RETURN_PASS old_credit=1 scoped_ticket=1 no_reborrow=1 game_reset=0");',
       '    std::puts("S3_M105_REAL_HOST_ORIGINAL_UPLOADPOOL_LOAN_RETURN_PASS old_credit=1 scoped_ticket=1 no_reborrow=1 actual_pool_state=1 active_read_ref_was_seen=1 game_reset=0");',
       "original stage receipt")
    fixture.write_text(f,encoding="utf-8",newline="\n")
    manifest={"schema":"ldb.ipc3.s3.actual-native-pool-reset-preflight.v1",
      "staging_only":True,"original_source_changing":False,
      "source_before_sha256":original,
      "staged_after_sha256":{
        "pool":hashlib.sha256(pool.read_bytes()).hexdigest(),
        "queue":hashlib.sha256(queue.read_bytes()).hexdigest(),
        "fixture":hashlib.sha256(fixture.read_bytes()).hexdigest()},
      "real_pool_states":True,
      "reader_local_slot_refs":True,
      "no_new_queue_or_credit":True,
      "not_an_authenticated_original_writer_stop":True,
      "0xfffc_game_reset_not_proven":True}
    out=m/"work/s3-real-original-host-all-pool-loans-stage.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("S3_M105_ACTUAL_ORIGINAL_POOL_STATE_SOURCE_STAGE_PASS "
          "unreturned_ref=1 reset_head_preflight=1 default_game_hook=0")

if __name__=="__main__":
    main()

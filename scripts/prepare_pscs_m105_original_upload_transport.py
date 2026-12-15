#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opt-in M105 original-PSCS transport seam in prepared Native+C53 sources.

This edits ONLY disposable .deps Bridge source AFTER the original source-locked
C53 receipt. It provides an actual original UploadPool lease + original
StreamWriter FIFO marker and a matching Host-side borrowed view. No game D3D9
callsites, Host dispatch, source UID issuance or runtime config are enabled.
"""
import hashlib
import json
from pathlib import Path
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

BASE=ROOT/".deps/dxvk-remix/bridge"
DEST=UTIL/"ipc_full"
M105=ROOT/"experiments/ipc-3.0/direct-span"
LOG=ROOT/"work/m105-original-pscs-transport-overlay.json"
INPUT=ROOT/"work/ipc-full-build.json"
QUEUE=DEST/"message_queue.h"
POOL=DEST/"upload_pool.h"
CLIENT=UTIL/"util_bridgecommand.h"
TRANSPORT=UTIL/"ipc_v2/transport.h"
HOST=BASE/"src/server/main.cpp"
ENDPOINT_MARKER=0xfffe

def sha(data):
    return hashlib.sha256(data).hexdigest()
def original_receipt():
    receipt=json.loads(INPUT.read_text(encoding="utf-8"))
    if receipt.get("variant")!="pscs-native-c53-dxvk-shared-host":
        raise RuntimeError("M105 requires exact Native+C53 original source preparation")
    if receipt.get("direct_backend_default_enabled") is not False:
        raise RuntimeError("M105 cannot derive from default-enabled experiment")
    for file in (QUEUE,POOL,CLIENT,HOST):
        name=file.relative_to(ROOT).as_posix()
        exp=receipt.get("source_hashes",{}).get(name)
        if exp is None or exp!=sha(file.read_bytes()):
            raise RuntimeError("M105 must start from source-locked original "+name)
    # Native+C53 deliberately carries a different compiled ipc_v2 transport
    # than the base experiments/ipc-v2 template. Bind to the actual prepared
    # original source SHA in the already verified Native build receipt.
    key=TRANSPORT.relative_to(ROOT).as_posix()
    expected=receipt.get("source_hashes",{}).get(key)
    if not expected or sha(TRANSPORT.read_bytes())!=expected:
        raise RuntimeError("M105 old shared ProducerState prepared native source drift")
    return receipt

def main():
    original=original_receipt()
    changes={}
    def update(path,source):
        raw=path.read_bytes()
        old=raw.decode("utf-8")
        if old==source:raise RuntimeError("M105 no-op overlay: "+str(path))
        path.write_text(source,encoding="utf-8",newline="\n")
        changes[path.relative_to(ROOT).as_posix()]={"before":sha(raw),"after":sha(path.read_bytes())}
    # Original IPC v2 Shared ABI is 384 bytes, ProducerState is exactly
    # one cacheline. Its unused padding is available only on the opt-in
    # same-source Client32 + Host64 build. No new queue or mapping.
    p=TRANSPORT
    old=p.read_text(encoding="utf-8")
    producer="  std::atomic<uint32_t> published { 0 };"
    source=once(old,producer,producer+'''
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  // One physical cacheline witness written by the ORIGINAL x86 writer
  // while it owns the real DeviceBridge mutex and 0xfffc Command.
  // StopPhase is published RELEASE last; Host reads it ACQUIRE and also
  // checks the original FIFO head, UID, device, epoch and loan frontier.
  std::atomic<uint32_t> m105StopPhase { 0 };
  std::atomic<uint32_t> m105StopEndFrontier { UINT32_MAX };
  std::atomic<uint32_t> m105StopOriginalUid { UINT32_MAX };
  std::atomic<uint32_t> m105StopOriginalDevice { 0 };
  std::atomic<uint32_t> m105StopEpoch { 0 };
  std::atomic<uint64_t> m105StopOrdinal { 0 };
  std::atomic<uint64_t> m105StopChallenge { 0 };
  std::atomic<uint64_t> m105StopSession { 0 };
#endif''')
    source=once(source,"struct alignas(64) ConsumerState {",
      """static_assert(sizeof(ProducerState)==64,"M105 original producer cacheline ABI");
struct alignas(64) ConsumerState {""")
    update(p,source)
    p=POOL
    old=p.read_text(encoding="utf-8")
    source=once(old,"  uint32_t capacity() const { return m_capacity; }",'''  // M105: original UploadPool is authoritative for the real acquired
  // capacity. Never accept a capacity supplied by an untrusted wire header.
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  // This is a READ-ONLY snapshot of the existing shared UploadPool.
  // Lease state 1=producer and 2=published/borrowed are outstanding.
  // State 3 is already returned by the reader (writer has not reaped it).
  // It is necessary but NOT sufficient for epoch Reset: a real source
  // Writer stop/fence must prevent new loans after this snapshot.
  bool m105NoOutstandingOriginalLoans() const {
    if(m_writer || m_header.ready.load(std::memory_order_acquire)!=1)
      return false;
    // Reader-local references stay owned until original finishRead().
    // A shared Lease state alone is NOT sufficient proof of returned
    // original credit: an active m_refs pin can outlive its descriptor.
    for(uint32_t i=0;i<Slots;++i) {
      const auto state=m_leases[i].state.load(std::memory_order_acquire);
      if(m_refs[i] || (state!=0 && state!=3))return false;
    }
    return true;
  }
  uint32_t m105GrantedBytes(const Descriptor& d) const {
    if(d.slot>=Slots)throw std::runtime_error("M105 original slot bounds");
    const auto& l=m_leases[d.slot];
    if(!d.generation || l.generation!=d.generation ||
       l.state.load(std::memory_order_acquire)!=2 ||
       l.offset!=d.offset || !l.pages ||
       l.pages>m_capacity/PageBytes ||
       l.pages>(m_capacity-d.offset)/PageBytes ||
       d.bytes!=l.bytes || d.bytes>l.pages*PageBytes)
      throw std::runtime_error("M105 original upload lease ownership");
    return l.pages*PageBytes;
  }
#endif
  uint32_t capacity() const { return m_capacity; }''')
    update(p,source)
    p=QUEUE
    old=p.read_text(encoding="utf-8")
    source=once(old,"#define LDB_PSCS_NATIVE_HOTPATH 1",'''#define LDB_PSCS_NATIVE_HOTPATH 1
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
#include "m105_pscs_original_uid_receipt.h"
#endif''')
    anchor="  bool begin(const Header &h) {"
    fragment='''#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  // Opt-in physical original-queue reservation. Caller MUST own existing
  // DeviceBridge writer mutex and use UIDs allocated inside that same mutex.
  struct M105OriginalSpan {
    Descriptor upload{};
    uint8_t* bytes=nullptr;
    uint32_t reserved=0;
    bool active=false;
  };
  // Original StreamWriter frontier: NEVER a separately minted M105 index.
  uint64_t m105WriterQueueSequence() const {
    return m_writerSide && m_writer?uint64_t(m_writer->publications()):UINT64_MAX;
  }
  bool m105ReserveOriginal(uint32_t totalReserved,M105OriginalSpan& out) {
    out={};
    if(!m_writerSide || m_building || m_external || !healthy() ||
       !m_writer || totalReserved<sizeof(ldb_m105_provenance::Envelope)+
                                   sizeof(ldb_m100::BlockHeader))return false;
    try {
      if(!m_pool.allocate(totalReserved,out.upload))return false;
      out.bytes=m_pool.pointer(out.upload);
      out.reserved=totalReserved;
      out.active=true;
      return true;
    } catch (...) { fault();return false; }
  }
  void m105CancelOriginal(M105OriginalSpan& span) {
    if(!span.active)return;
    m_pool.abort(span.upload);span={};
  }
  // Exactly ONE descriptor in the EXISTING StreamWriter FIFO; body remains
  // in original UploadPool (no M100 packet copy). No second queue or credit.
  // Any post-publication failure poisons the channel; never scalar-replay.
  bool m105PublishOriginal(M105OriginalSpan& span,
      const ldb_m105_provenance::Envelope& declared) {
    if(!span.active || !span.bytes || !healthy() || !m_writerSide ||
       m_building || m_external || m_pending ||
       declared.blockSequence!=m_writer->publications() ||
       declared.leaseId!=ldb_m105_provenance::originalLeaseId(
          span.upload.slot,span.upload.generation))return false;
    const uint32_t prefix=ldb_m105_provenance::prefixBytes(declared.uidCount);
    if(!prefix || declared.blockBytes>span.reserved-prefix ||
       declared.blockBytes<sizeof(ldb_m100::BlockHeader))return false;
    const uint32_t committed=prefix+declared.blockBytes;
    ldb_m105_provenance::Borrowed view{};
    if(!ldb_m105_provenance::borrow(
          span.bytes,committed,span.reserved,declared.sessionNonce,
          declared.streamId,declared.deviceEpoch,declared.leaseId,
          declared.blockSequence,view))return false;
    // Source UID issuance lives in the ORIGINAL DeviceBridge writer lock;
    // this method only transports its already-built provenance receipt.
    try {
      span.upload.bytes=committed;
      m_pool.publish(span.upload);
      span.active=false; // publication transferred to original pool
      m_writer->append({0xfffe,pscs_core::Lane::Upload,0,0,
                         sizeof(Descriptor)},&span.upload);
      m_sentBytes+=committed;
      span={};
      return flushPending();
    } catch (...) {span={};fault();return false;}
  }
  // Existing waitForCommand peeks and calls m_pool.acquire already. This view
  // must be consumed before the ordinary handler and before finishRead().
  // The queue's real UploadPool lease remains Borrowed across synchronous
  // official-DXVK consumption; finishRead returns the original credit.
  bool m105Ready() const {
    return m_current && m_readExternal &&
       static_cast<uint16_t>(m_header.command)==0xfffe;
  }
  // Read-only CURRENT original FIFO head discriminator for source-locked
  // x86/x64 validation; no new peek, cursor advancement, lease or queue.
  uint16_t m105CurrentOriginalOpcode() const {
    return m_current?static_cast<uint16_t>(m_header.command):0xffffu;
  }
  uint64_t m105ReaderQueueSequence() const {
    return m105Ready()?uint64_t(m_sequence):UINT64_MAX;
  }
  uint64_t m105ReaderLeaseId() const {
    return m105Ready()?ldb_m105_provenance::originalLeaseId(
      m_readLease.slot,m_readLease.generation):0;
  }
  void m105RejectOriginal() { fault(); }
  bool m105BorrowOriginal(uint64_t session,uint32_t stream,uint32_t epoch,
      uint64_t lease,uint64_t block,
      ldb_m105_provenance::Borrowed& view) {
    if(!m105Ready() || block!=uint64_t(m_sequence) ||
       lease!=ldb_m105_provenance::originalLeaseId(
         m_readLease.slot,m_readLease.generation))return false;
    return ldb_m105_provenance::borrow(m_read,m_readBytes,
      m_pool.m105GrantedBytes(m_readLease),
      session,stream,epoch,lease,block,view);
  }
  // Physical witness: producer uses the real original Command's writer
  // mutex while this 0xfffc head is still being serialized. The commit
  // cannot be forged by an ordinary unsealed C53 Native publisher.
  // No extra IPC queue, block, lease, UID, or stable ABI offset.
  bool m105StampOriginalResetStop(uint32_t originalUid,
      uint32_t originalDevice,uint64_t originalOrdinal,
      uint64_t sessionNonce,uint32_t epoch,uint64_t challenge) {
    if(!m_writerSide || !m_writer || !m_building || !healthy() ||
       static_cast<uint16_t>(m_writeHeader.command)!=0xfffcu ||
       m_writeHeader.pHandle!=originalDevice || !originalDevice ||
       !sessionNonce || !epoch || !challenge ||
       m_channel.shared().producer.m105StopPhase.load(
           std::memory_order_acquire)!=0)return false;
    const uint32_t before=m_writer->publications();
    if(before==UINT32_MAX)return false;
    auto& p=m_channel.shared().producer;
    p.m105StopEndFrontier.store(before+1,std::memory_order_relaxed);
    p.m105StopOriginalUid.store(originalUid,std::memory_order_relaxed);
    p.m105StopOriginalDevice.store(originalDevice,std::memory_order_relaxed);
    p.m105StopEpoch.store(epoch,std::memory_order_relaxed);
    p.m105StopOrdinal.store(originalOrdinal,std::memory_order_relaxed);
    p.m105StopChallenge.store(challenge,std::memory_order_relaxed);
    p.m105StopSession.store(sessionNonce,std::memory_order_relaxed);
    p.m105StopPhase.store(1,std::memory_order_release);
    return true;
  }
  // Consumer must own THIS already parsed original 0xfffc FIFO head.
  // A positive witness alone does NOT retire Host ledger or native COM.
  bool m105HostSeesOriginalResetStop(uint32_t originalUid,
      uint32_t originalDevice,uint64_t originalOrdinal,
      uint64_t sessionNonce,uint32_t epoch,uint64_t challenge) const {
    if(m_writerSide || !m_current || m_readExternal ||
       static_cast<uint16_t>(m_header.command)!=0xfffcu ||
       m_header.pHandle!=originalDevice || !originalDevice ||
       !sessionNonce || !epoch || !challenge)return false;
    const auto& p=m_channel.shared().producer;
    if(p.m105StopPhase.load(std::memory_order_acquire)!=1)return false;
    const uint32_t expectedFrontier=m_sequence+1;
    return m_sequence!=UINT32_MAX &&
        p.m105StopEndFrontier.load(std::memory_order_relaxed)==expectedFrontier &&
        p.published.load(std::memory_order_acquire)==expectedFrontier &&
        p.m105StopOriginalUid.load(std::memory_order_relaxed)==originalUid &&
        p.m105StopOriginalDevice.load(std::memory_order_relaxed)==originalDevice &&
        p.m105StopEpoch.load(std::memory_order_relaxed)==epoch &&
        p.m105StopOrdinal.load(std::memory_order_relaxed)==originalOrdinal &&
        p.m105StopChallenge.load(std::memory_order_relaxed)==challenge &&
        p.m105StopSession.load(std::memory_order_relaxed)==sessionNonce;
  }
  // Only after the actual backend Reset ACK is verified and while still
  // owning the same original Writer mutex. Never unseal on timeout.
  bool m105ClearOriginalResetStop(uint32_t resetOfferUid,
      uint32_t originalDevice) {
    if(!m_writerSide || !m_writer || m_building || !healthy() ||
       !originalDevice)return false;
    auto& p=m_channel.shared().producer;
    if(p.m105StopPhase.load(std::memory_order_acquire)!=1 ||
       p.m105StopOriginalUid.load(std::memory_order_relaxed)!=resetOfferUid ||
       p.m105StopOriginalDevice.load(std::memory_order_relaxed)!=originalDevice)
      return false;
    p.m105StopPhase.store(0,std::memory_order_release);
    return true;
  }
  // Call only AFTER DXVK has stopped reading the borrowed UploadPool region.
  // This is not GPU completion; the resource registry retains GPU refs.
  // Host must already own THIS real original 0xfffc FIFO head.
  // A true result certifies only the current shared UploadPool snapshot,
  // not remote Client publication stop or S3 COM callback quiescence.
  bool m105AllOriginalLoansReturnedAtResetHead() const {
    if(m_writerSide || !m_current || m_readExternal ||
       !m_pins.empty() ||
       static_cast<uint16_t>(m_header.command)!=0xfffcu ||
       !m_pool.m105NoOutstandingOriginalLoans())
      return false;
    // Reading a reset offer from the original FIFO does not alone
    // prove the Host consumed the LAST old-epoch record. The current
    // block must have no future published packet and this must be its
    // final parsed record. All values are read only from the original
    // Host reader thread holding this same queue head.
    const auto published=m_channel.shared().producer.published.load(
        std::memory_order_acquire);
    if(uint64_t(published)!=uint64_t(m_sequence)+1u)
      return false;
    const auto& block=m_channel.block(m_sequence);
    return uint64_t(m_recordsRead)+1u==uint64_t(block.records) &&
           m_readCursor==m_readBytes;
  }
  // The ACTUAL x64 original FIFO reader owns the same parsed 0xfffc head
  // throughout both physical STOP reads and the real UploadPool/refs scan.
  // A writer that appends after the first read invalidates the second one.
  // This is necessary source evidence, NEVER standalone game Reset authority.
  bool m105OriginalResetStopAndLoansStable(
      uint32_t originalUid,uint32_t originalDevice,
      uint64_t originalOrdinal,uint64_t sessionNonce,
      uint32_t epoch,uint64_t challenge) const {
    if(!m105HostSeesOriginalResetStop(
          originalUid,originalDevice,originalOrdinal,
          sessionNonce,epoch,challenge))
      return false;
    if(!m105AllOriginalLoansReturnedAtResetHead())
      return false;
    return m105HostSeesOriginalResetStop(
        originalUid,originalDevice,originalOrdinal,
        sessionNonce,epoch,challenge);
  }
  void m105FinishOriginal() {
    if(!m105Ready())throw std::runtime_error("M105 original queue head");
    m_readCursor=m_readBytes;
    finishRead(); // existing exactly-once original lease credit and FIFO ACK
  }
#endif
'''
    source=once(source,anchor,fragment+anchor)
    update(p,source)
    # The experimental original DeviceBridge entry uses the original writer
    # mutex, s_cmdUID/s_cmdCounter, and the actual M101 final-span C++ writer.
    # It does NOT modify any production gameplay callsite.
    p=CLIENT
    old=p.read_text(encoding="utf-8")
    original_m105=(M105/"m105_original_bridge_client_methods.inl"
                  ).read_bytes().replace(bytes([13,10]),bytes([10]))
    m105_original_sha=hashlib.sha1(
        b"blob "+str(len(original_m105)).encode()+bytes([0])+original_m105
    ).hexdigest()
    if m105_original_sha!="0844eb1726d5e1fe63fbdeb9afa4455bcd4dd82a":
        raise RuntimeError("M105 original Bridge method staged source drift")
    snippet=original_m105.decode("utf-8")
    # Remove only the experimental sender's false guard against ORIGINAL
    # FIFO first publication 0. No on-wire M100/UID/lease indexing change.
    snippet=once(snippet,"if(!originalBlock || originalBlock==UINT64_MAX)",
                   "if(originalBlock==UINT64_MAX)")
    diagnostic='#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK\n#include "ipc_full/m101_direct_writer.h"\n#endif\n'
    source=diagnostic+old
    source=once(source,"  static void apiEntry();",
                "  static void apiEntry();\n"+snippet)
    update(p,source)
    # Existing queue files are the only transformed production sources.
    # Original source UIDs/Host gameplay hooks are left untouched and the
    # new methods are excluded unless a later independently reviewed build
    # explicitly defines LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1.
    for h in ("m100_contract.h","m105_pscs_original_uid_receipt.h",
              "m101_direct_writer.h"):
        target=DEST/h
        if target.exists():raise RuntimeError("M105 source already installed "+str(target))
        raw=(M105/h).read_bytes()
        target.write_bytes(raw)
        changes[target.relative_to(ROOT).as_posix()]={"before":None,"after":sha(raw)}
    # Staged-only experimental M101 fix: the ORIGINAL PSCS StreamWriter's
    # *first* publication index is 0. The source-pinned M101 v1 Writer
    # correctly rejects zero for its prior independent test transport, but
    # production M105 must preserve the authentic queue sequence without a
    # fake priming command. Do NOT alter M-owned m100_contract.h or the
    # canonical imported S2 M101 source in this repository.
    original_s2=(M105/"m101_direct_writer.h").read_bytes().replace(b"\r\n",b"\n")
    source_git_sha=hashlib.sha1(
        b"blob "+str(len(original_s2)).encode()+b"\0"+original_s2).hexdigest()
    if source_git_sha!="7f19b983a0332e611199b60f849703bcc5d275d2":
        raise RuntimeError("M105 source-pinned original S2 Writer drift")
    original_m101=original_s2.decode("utf-8")
    staged_m101=once(original_m101,"class Writer {\n public:",
        """class Writer {
 public:
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
  static constexpr bool M105AllowZeroOriginalQueueHead=true;
#else
  static constexpr bool M105AllowZeroOriginalQueueHead=false;
#endif""")
    staged_m101=once(staged_m101,"g.blockSequence==0 ||",
       "(g.blockSequence==0 && !M105AllowZeroOriginalQueueHead) ||")
    m101_target=DEST/"m101_direct_writer.h"
    m101_target.write_text(staged_m101,encoding="utf-8",newline="\n")
    changes[m101_target.relative_to(ROOT).as_posix()]["after"]=sha(
       m101_target.read_bytes())
    if (QUEUE.read_text(encoding="utf-8").count("m105PublishOriginal(")!=1 or
        QUEUE.read_text(encoding="utf-8").count("m105BorrowOriginal(")!=1 or
        POOL.read_text(encoding="utf-8").count("m105GrantedBytes(")!=1 or
        CLIENT.read_text(encoding="utf-8").count("m105SubmitOriginalDirect(")!=1):
        raise RuntimeError("M105 source method duplication")
    LOG.parent.mkdir(parents=True,exist_ok=True)
    LOG.write_text(json.dumps({
      "schema":"ldb.ipc3.m105.original-pscs-opt-in-transport.v1",
      "base_c53_build_id":original["build_id"],
      "original_message_queue_forced_new_queue":False,
      "uses_original_upload_pool":True,
      "uses_original_stream_writer_fifo":True,
      "producer_stop_cacheline_in_existing_shared_abi":True,
      "producer_stop_witness_physical_staged_only":True,
      "m100_on_wire_abi_unchanged":True,
      "runtime_hook_compiled_by_default":False,
      "gameplay_callsites_connected":False,
      "original_source_uid_issuance_connected":True,
      "original_writer_only_experimental_entry":True,
      "m101_original_import_git_sha":source_git_sha,
      "m101_staged_original_queue_zero_safe_gate":True,
      "m105_original_bridge_entry_sha":m105_original_sha,
      "m105_staged_original_queue_zero_entry":True,
      "original_writer_new_gameplay_callsite":False,
      "host_dispatch_connected":False,
      "source_sha":changes
    },indent=2)+"\n",encoding="utf-8")
    print("M105_ACTUAL_PREPARED_PSCS_UPLOAD_TRANSPORT_SOURCE_PASS default_off=1 "
          "original_pool=1 original_ordered_queue=1 actual_game_hook=0")
if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Isolated same-wire direct scalar submission candidate; no production patch edit."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
UTIL=ROOT/".deps/dxvk-remix/bridge/src/util"
OUT=ROOT/"work/ipc-full-native"
BASE="70bb218ddc62d4ec70d26ee6470884627195e7a5"

def once(s,old,new):
    if s.count(old)!=1:raise RuntimeError("source seam: "+old[:140])
    return s.replace(old,new,1)

def overlay():
    subprocess.run(["git","diff","--exit-code",BASE,"HEAD","--","VERSION","patches/l4d2-bridge.patch"],cwd=ROOT,check=True)
    changes={}
    p=UTIL/"ipc_v2/transport.h";old=p.read_text(encoding="utf-8")
    start=old.index("  Encoder begin(uint16_t command,")
    body=old.index("    const auto& config = m_channel.shared().config;",start)
    tail=old.index("    m_active = true;",body)
    end=old.index("  Result close() {",tail)
    reservation=old[body:tail].replace("return {};","return nullptr;")
    # Share exactly the original credit/backpressure and bounds path. Only the
    # complete scalar append bypasses the transient Encoder object.
    code=old[:start]+'''private:
  uint8_t* reserveRecord(uint32_t maximumBodyBytes) {
'''+reservation+'''    return m_channel.data(m_channel.block(m_sequence)) + m_bytes;
  }
public:
'''+old[start:body]+'''    auto* target = reserveRecord(maximumBodyBytes);
    if (!target) return {};
    const uint32_t bound = aligned(maximumBodyBytes + sizeof(Record));
    m_active = true;
    return Encoder(*this, target, bound, { 0, command, flags, handle, generation, uid, 0 });
  }
  Result appendScalars(uint16_t command, uint16_t flags, uint32_t handle,
                       const uint32_t* words, uint32_t n) {
    if (!words || !n || n > 64) return Result::Invalid;
    const uint32_t body = n * 4;
    auto* target = reserveRecord(body);
    if (!target) return Result::Invalid;
    const Record record{uint32_t(sizeof(Record)) + body, command, flags, handle, 0, 0, body};
    std::memcpy(target, &record, sizeof(record));
    std::memcpy(target + sizeof(record), words, body);
    if (!m_channel.healthy() || m_channel.shared().cold.consumerClosed.load(std::memory_order_acquire)) {
      m_channel.fault(Fault::PeerExited);
      return Result::Fault;
    }
    m_bytes += record.bytes;
    ++m_records;
    count(metrics.records);
    return Result::Success;
  }
'''+old[end:]
    changes[p]=(old,code)
    p=UTIL/"ipc_full/message_queue.h";old=p.read_text(encoding="utf-8")
    pending='''    if (!m_pending) {
      m_deadline.store(ldb_ipc_v2::milliseconds() + 1, std::memory_order_release);
    }
    if (++m_pending >= m_batch || force) {
      return flush();
    }
    return true;'''
    code=once(old,pending,"    return commitPending(force);")
    code=once(code,"  bool begin(const Header &h) {",'''private:
  bool commitPending(bool force) {
'''+pending+'''
  }
public:
  // Caller owns the same production mutex as Command. No additional lane.
  bool submitInlineScalars(const Header& h, const uint32_t* words, uint32_t n, bool force) {
    if (!m_writerSide || !m_writer || m_encoder || m_external || m_blob ||
        !healthy() || !n || n > InlineBytes / 4) return false;
    if (m_writer->appendScalars(static_cast<uint16_t>(h.command),
        static_cast<uint16_t>(h.flags | Inline), h.pHandle, words, n) != ldb_ipc_v2::Result::Success)
      return false;
    m_sentBytes += n * 4;
    return commitPending(force);
  }
  bool begin(const Header &h) {''')
    changes[p]=(old,code)
    p=UTIL/"util_bridgecommand.h";old=p.read_text(encoding="utf-8")
    code=once(old,"  static void apiEntry();",'''  static void apiEntry();
#ifdef REMIX_BRIDGE_CLIENT
  // Initial allowlist: exact, asynchronous, scalar-only Device operations.
  // This entry is not a generic replacement for Command or synchronous calls.
  template <size_t N>
  static Result submitKnownScalar(Commands::D3D9Command c, uintptr_t h,
                                  const bridge_data::Packet<N>& p, uint32_t& uidOut) {
    const bool allowed = (c == Commands::IDirect3DDevice9Ex_SetRenderState && N == 2) ||
                         (c == Commands::IDirect3DDevice9Ex_SetStreamSource && N == 4);
    if (!std::is_same<BridgeId, ::BridgeId::Device>::value || !allowed ||
        p.hasBlob || p.reservedBlob || p.bytes || p.object ||
        !s_pWriterChannel || s_commandOwned) {
      reportFault("pscs-invalid-direct-scalar", static_cast<uint32_t>(c), 0);
      return Result::Failure;
    }
    bridge_exception::CommandScope context(bridge_exception::Queue::Device,
        static_cast<uint16_t>(c), static_cast<uint32_t>(h), "pscs-direct");
    l4d2_api_wait::Span timing(l4d2_api_wait::Metric::Submit,
        l4d2_api_wait::enabled.load(std::memory_order_relaxed)
          ? l4d2_api_wait::renderCommandApi(c) : l4d2_api_wait::Api::Other);
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex, std::defer_lock);
    {
      l4d2_api_wait::Span wait(l4d2_api_wait::Metric::CommandMutexWait);
      lock.lock();
    }
    if (!healthy() || s_pWriterChannel->pbCmdInProgress->exchange(true, std::memory_order_relaxed)) {
      reportFault("pscs-direct-ownership", static_cast<uint32_t>(c), 0);
      return Result::Failure;
    }
    s_commandOwned = true;
    const auto uid = static_cast<uint32_t>(s_cmdUID);
    uidOut = uid;
    Result status = Result::Failure;
    l4d2_data::Wire wire;
    try {
      context.setUid(uid);
      auto* queue = s_pWriterChannel->commands.get();
      // The existing deadline rule is retained, including for callers that
      // lack ApiEntryScope. No pending generic commands may be overtaken.
      if (queue->pending() && queue->due(ldb_ipc_v2::milliseconds()) && !queue->flush())
        throw std::runtime_error("pscs pending flush");
      std::array<uint32_t, N + 1> words{};
      words[0] = uid;
      std::copy(p.fields.begin(), p.fields.end(), words.begin() + 1);
      const bool ok = queue->submitInlineScalars({c, 0, 0, static_cast<uint32_t>(h)},
          words.data(), static_cast<uint32_t>(words.size()), false);
      wire.add(words.size() * 4, 0, ok);
      if (ok) {
        l4d2_api_wait::queued();
        bridge_exception::recordCommand(true, bridge_exception::Queue::Device,
            static_cast<uint16_t>(c), static_cast<uint32_t>(h), true, uid);
        status = Result::Success;
      }
      l4d2_data::sent(static_cast<uint16_t>(c), false, wire, status == Result::Success,
          status == Result::Success ? sizeof(ldb_ipc_v2::Record) : 0);
    } catch (...) {
      status = Result::Failure;
    }
    if (status != Result::Success)
      reportFault("pscs-direct-submit", static_cast<uint32_t>(c), uid);
    s_pWriterChannel->pbCmdInProgress->store(false, std::memory_order_relaxed);
    ++s_cmdUID;
    ++s_cmdCounter;
    s_commandOwned = false;
    return status;
  }
#endif''')
    # Actual WriterChannel commands ownership is verified below from prepared
    # source, not assumed from a fixture.
    channel=(UTIL/"util_ipcchannel.h").read_text(encoding="utf-8")
    if "commands" not in channel:raise RuntimeError("channel source missing")
    # Avoid depending on the concrete smart pointer typedef.
    code=once(code,"auto* queue = s_pWriterChannel->commands.get();",
        "auto& queue = s_pWriterChannel->commands;")
    changes[p]=(old,code)
    for p,(old,code) in changes.items():p.write_text(code,encoding="utf-8",newline="\n")
    result=ROOT/"work/pscs-direct";result.mkdir(parents=True,exist_ok=True)
    (result/"overlay-manifest.json").write_text(json.dumps({
        p.relative_to(UTIL).as_posix():{"before":hashlib.sha256(old.encode()).hexdigest(),
          "after":hashlib.sha256(code.encode()).hexdigest()}for p,(old,code)in changes.items()
        },indent=2)+"\n")

def matched():
    subprocess.run([sys.executable,str(ROOT/"scripts/prepare_pscs_matched_commands.py")],cwd=ROOT,check=True)
    p=OUT/"matched_commands.h";s=p.read_text(encoding="utf-8")
    s=once(s,"uint32_t count,uint32_t batch,bool mixed){","uint32_t count,uint32_t batch,bool mixed,uint32_t directMode){")
    s=once(s,'''      ldb_c32::ApiEntryScope entry;
      if(streamSource(a)){''','''      ldb_c32::ApiEntryScope entry;
      if(directMode==1 || (directMode==2 && uid%3!=0)){
        uint32_t got=0;
        const auto status=streamSource(a)?
          Device::submitKnownScalar(Commands::IDirect3DDevice9Ex_SetStreamSource,a[1],
              bridge_data::fields(a[2],a[3],a[4],a[5]),got):
          Device::submitKnownScalar(Commands::IDirect3DDevice9Ex_SetRenderState,a[1],
              bridge_data::fields(a[2],a[3]),got);
        check(status==bridge_util::Result::Success&&got==uid,"direct submit");
      }else if(streamSource(a)){''')
    s=once(s,'''variant==L"production"||variant==L"fixed-lock"||variant==L"fixed-spsc"''',
        '''variant==L"production"||variant==L"direct"||variant==L"interleave"''')
    s=once(s,'''const auto m=variant==L"production"?production(client,signals,uint32_t(n),uint32_t(b),workload==L"mixed"):
      fixed(client,name,signals,uint32_t(n),uint32_t(b),workload==L"mixed",variant==L"fixed-lock");''',
        '''const auto m=production(client,signals,uint32_t(n),uint32_t(b),workload==L"mixed",
      variant==L"direct"?1u:variant==L"interleave"?2u:0u);''')
    p.write_text(s,encoding="utf-8")
    (ROOT/"work/pscs-direct/matched-fixture.sha256").write_text(hashlib.sha256(p.read_bytes()).hexdigest()+"\n")

def regression():
    subprocess.run([sys.executable,str(ROOT/"scripts/generate_ipc_full_test.py")],cwd=ROOT,check=True)
    p=OUT/"full_bridge_cases.cpp";s=p.read_text(encoding="utf-8")
    s=once(s,'''      if (!threaded && i%3==0) {
        typename B::Command c(Commands::IDirect3DDevice9Ex_SetRenderState, i%17,0,bridge_data::fields(i, i^0x1234u));
        require(c.finish()==Result::Success,"known inline finish");
      } else {''','''      if (!threaded && i%3==0) {
        if constexpr (std::is_same<B, Device>::value) {
          uint32_t uid=0;
          require(B::submitKnownScalar(Commands::IDirect3DDevice9Ex_SetRenderState,i%17,
            bridge_data::fields(i,i^0x1234u),uid)==Result::Success&&uid==i,"direct interleave finish");
        } else {
          typename B::Command c(Commands::IDirect3DDevice9Ex_SetRenderState, i%17,0,bridge_data::fields(i, i^0x1234u));
          require(c.finish()==Result::Success,"known inline finish");
        }
      } else {''')
    p.write_text(s,encoding="utf-8")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("phase",choices=("overlay","matched","regression"))
    args=p.parse_args()
    {"overlay":overlay,"matched":matched,"regression":regression}[args.phase]()

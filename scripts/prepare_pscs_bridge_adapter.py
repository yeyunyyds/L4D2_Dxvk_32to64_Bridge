#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replace production MessageQueue's record codec in an isolated prepared tree.
Keep existing Bridge API, request/reply semantics and Handler body layout.
This is a compatibility adapter, not the direct typed fast path.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
UTIL=ROOT/".deps/dxvk-remix/bridge/src/util"
BASE="70bb218ddc62d4ec70d26ee6470884627195e7a5"
OUT=ROOT/"work/pscs-bridge-adapter"
def once(s,old,new):
    if s.count(old)!=1:raise RuntimeError("adapter seam: "+old[:150])
    return s.replace(old,new,1)

def main():
    # The official v1.3.8 release changes only the repository VERSION, never the upstream patch.
    # Other branches still enforce the historical frozen VERSION guard.
    freeze=["patches/l4d2-bridge.patch"] if os.environ.get("LDB_V138_OFFICIAL_RELEASE")=="1" else ["VERSION","patches/l4d2-bridge.patch"]
    subprocess.run(["git","diff","--exit-code",BASE,"HEAD","--",*freeze],cwd=ROOT,check=True)
    p=UTIL/"ipc_full/message_queue.h"
    old=p.read_text(encoding="utf-8")
    s=once(old,'#include "upload_pool.h"','#include "upload_pool.h"\n#include "pscs_stream.h"\n#define LDB_PSCS_BRIDGE_ADAPTER 1')
    s=once(s,"  std::unique_ptr<ldb_ipc_v2::Writer> m_writer;\n  std::optional<ldb_ipc_v2::Encoder> m_encoder;",
        """  std::unique_ptr<pscs_core::StreamWriter> m_writer;
  std::array<uint8_t,InlineBytes> m_inline{};
  bool m_building = false;""")
    # This isolated compatibility wire retains legacy UID in the command body.
    # Header.uid stores legacy flags, not a native PSCS UID. Dedicated build
    # identity prevents connecting this adapter to native typed streams.
    s=once(s,"    c.blockCount = 64;","    c.build[0] ^= pscs_core::BuildTag ^ 0x41444150u;\n    c.blockCount = 64;")
    s=once(s,"m_encoder.reset(); // Abort only the unpublished current record.","// Inline staging is local. Earlier complete records can be flushed independently.")
    s=once(s,"std::memcpy(prefix.data(), m_encoder->bodyData(), m_written);","std::memcpy(prefix.data(), m_inline.data(), m_written);")
    s=once(s,"if (!flush()) {\n          return false;\n        }\n        ldb_ipc_v2::Metrics metrics;","if (!flushPending()) {\n          return false;\n        }\n        ldb_ipc_v2::Metrics metrics;")
    s=once(s,"if (!flush()) {\n        return false;\n      }\n      bool grown = false;","if (!flushPending()) {\n        return false;\n      }\n      bool grown = false;")
    s=once(s,"m_encoder->bodyData();","m_inline.data();")
    s=once(s,"std::make_unique<ldb_ipc_v2::Writer>(m_channel, 2000, 128)","std::make_unique<pscs_core::StreamWriter>(m_channel, 128, 128)")
    s=once(s,"    session().detach(&m_channel);\n    if (!m_writerSide) {",
        """    if (m_writerSide && m_writer && healthy() && !m_building) {
      try { m_writer->flush(); } catch (...) { fault(); }
    }
    session().detach(&m_channel);
    if (!m_writerSide) {""")
    s=once(s,"if (m_pending || m_encoder || m_external)","if (m_pending || m_building || m_external)")
    start=s.index("  bool flush() {")
    end=s.index("  bool declare(",start)
    s=s[:start]+"""private:
  bool flushPending() {
    if (!healthy()) return false;
    if (!m_writerSide) return true;
    try { m_writer->flush(); }
    catch (...) { fault(); return false; }
    m_pending = 0;
    m_deadline.store(0, std::memory_order_release);
    return true;
  }
public:
  bool flush() {
    return !m_building && flushPending();
  }
  bool begin(const Header &h) {
    if (!m_writerSide || m_building || m_external || !healthy()) return false;
    m_writeHeader = h;
    m_written = m_declared = 0;
    m_hasDeclaration = false;
    m_borrowed = m_blob = false;
    m_building = true;
    return true;
  }
"""+s[end:]
    s=once(s,"if (m_blob || additional > m_pool.capacity() - m_written || !healthy() ||",
        "if (!m_building || m_blob || additional > m_pool.capacity() - m_written || !healthy() ||")
    start=s.index("    if (m_external) {",s.index("  bool scalar(uint32_t value)"))
    end=s.index("  uint8_t *beginBlob",start)
    s=s[:start]+"""    std::memcpy(writePointer() + m_written, &value, 4);
    wrote(4);
    return true;
  }
"""+s[end:]
    start=s.index("    uint8_t *pointer = nullptr;",s.index("  uint8_t *beginBlob"))
    end=s.index("    wrote(static_cast<uint32_t>(wire));",start)
    s=s[:start]+"""    auto *base = writePointer() + m_written;
    const auto size = static_cast<uint32_t>(bytes);
    std::memcpy(base, &size, 4);
    auto *pointer = base + 4;
    const auto padding = static_cast<uint32_t>(wire) - 4 - size;
    if (padding) std::memset(pointer + size, 0, padding);
"""+s[end:]
    s=once(s,"  void abort() {\n    m_encoder.reset();","  void abort() {\n    m_building = false;")
    start=s.index("  bool finish(bool force) {")
    end=s.index("  Header peek(",start)
    s=s[:start]+"""  bool finish(bool force) {
    if (!m_building || !healthy() || m_blob ||
        (m_hasDeclaration && m_written != m_declared)) return false;
    try {
      const auto opcode = static_cast<uint16_t>(m_writeHeader.command);
      const auto flags = static_cast<uint32_t>(m_writeHeader.flags);
      if (flags & ~(Commands::DataInSharedHeap | Commands::DataIsReserved)) return false;
      if (m_external) {
        m_pool.publish(m_writeLease);
        m_external = false; // transferred; never abort a published lease
        m_writer->append({opcode, pscs_core::Lane::Upload, flags, m_writeHeader.pHandle,
                          sizeof(Descriptor)}, &m_writeLease);
        force = true;
      } else {
        m_writer->append({opcode, force ? pscs_core::Lane::Generic : pscs_core::Lane::Scalar,
                          flags, m_writeHeader.pHandle, m_written}, m_inline.data());
      }
      m_building = false;
      m_sentBytes += m_written;
      m_written = m_declared = 0;
      if (!m_pending) m_deadline.store(ldb_ipc_v2::milliseconds() + 1, std::memory_order_release);
      if (++m_pending >= m_batch || force) return flushPending();
      return true;
    } catch (...) {
      fault();
      return false;
    }
  }
"""+s[end:]
    s=once(s,"b.bytes - m_offset < sizeof(ldb_ipc_v2::Record)","b.bytes - m_offset < sizeof(pscs_core::Header)")
    start=s.index("        ldb_ipc_v2::Record record{};")
    end=s.index("        if (m_readBytes % 4)",start)
    s=s[:start]+"""        pscs_core::Header record{};
        const auto *base = m_channel.data(m_channel.block(m_sequence)) + m_offset;
        std::memcpy(&record, base, sizeof(record));
        if (!pscs_core::valid(record) || record.bytes > b.bytes - m_offset - sizeof(record) ||
            (record.uid & ~(Commands::DataInSharedHeap | Commands::DataIsReserved)) ||
            record.lane == pscs_core::Lane::Control) {
          throw std::runtime_error("invalid PSCS adapter record");
        }
        m_readExternal = record.lane == pscs_core::Lane::Upload;
        m_header = {static_cast<Commands::D3D9Command>(record.opcode),
                    static_cast<uint16_t>(record.uid), 0, record.object};
        if (m_readExternal) {
          if (record.bytes != sizeof(Descriptor)) throw std::runtime_error("invalid upload record");
          std::memcpy(&m_readLease, base + sizeof(record), sizeof(m_readLease));
          m_read = m_pool.acquire(m_readLease);
          m_readBytes = m_readLease.bytes;
        } else {
          m_read = base + sizeof(record);
          m_readBytes = record.bytes;
        }
"""+s[end:]
    s=once(s,"m_recordBytes = record.bytes;","m_recordBytes = sizeof(record) + record.bytes;")
    if "m_encoder" in s or "ldb_ipc_v2::Writer>" in s:raise RuntimeError("legacy encoder remains")
    # The existing fixture generator copies ipc_full/*.h and therefore includes
    # the exact production adapter and independent core without a test-only shim.
    core=ROOT/"experiments/ipc-3.0/core/stream.h"
    target=UTIL/"ipc_full/pscs_stream.h"
    shutil.copy2(core,target)
    p.write_text(s,encoding="utf-8",newline="\n")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"adapter-manifest.json").write_text(json.dumps({
      "frozen_base":BASE,"compatibility_wire":True,
      "before":hashlib.sha256(old.encode()).hexdigest(),
      "after":hashlib.sha256(s.encode()).hexdigest(),
      "core":hashlib.sha256(target.read_bytes()).hexdigest()
    },indent=2)+"\n")
if __name__=="__main__":main()

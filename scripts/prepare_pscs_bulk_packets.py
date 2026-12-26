#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Experimental production overlay: preserve wire, Command lifetime and gates."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
UTIL=ROOT/".deps/dxvk-remix/bridge/src/util"
OUT=ROOT/"work/pscs-bulk"

def once(s,old,new):
    if s.count(old)!=1:raise RuntimeError("unexpected source seam: "+old[:150])
    return s.replace(old,new,1)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=UTIL)
    a=p.parse_args()
    # Prepare every transformed source before writing any file.
    changed={}
    path=a.source/"ipc_v2/transport.h"
    old=path.read_text(encoding="utf-8")
    code=once(old,"  uint8_t* reserveBlob(uint32_t bytes) {",'''  // PSCS candidate: one bounds proof and contiguous scalar copy.
  bool scalars(const uint32_t* values, uint32_t count) {
    if (!m_valid || m_offset > m_limit || count > (m_limit - m_offset) / 4 || (count && !values)) {
      m_valid = false; return false;
    }
    if (count) std::memcpy(m_begin + m_offset, values, size_t(count) * 4);
    m_offset += count * 4;
    return true;
  }
  uint8_t* reserveBlob(uint32_t bytes) {''')
    changed[path]=(old,code)
    path=a.source/"ipc_full/message_queue.h"
    old=path.read_text(encoding="utf-8")
    code=once(old,"  bool begin(const Header &h) {","  bool begin(const Header &h, uint32_t inlineBound = InlineBytes) {")
    code=once(code,'''    if (m_encoder || m_external || !healthy()) {
      return false;
    }
    m_writeHeader = h;''','''    if (m_encoder || m_external || !healthy() || inlineBound > InlineBytes) {
      return false;
    }
    m_writeHeader = h;''')
    code=once(code,'''m_writer->begin(static_cast<uint16_t>(h.command), h.pHandle, 0, InlineBytes,''',
        '''m_writer->begin(static_cast<uint16_t>(h.command), h.pHandle, 0, inlineBound,''')
    code=once(code,"  uint8_t *beginBlob(size_t bytes, bool reserved = true) {",'''  bool scalars(const uint32_t* values, uint32_t count) {
    if (!count) return true;
    if (!values || count > UINT32_MAX / 4 || !ensure(count * 4)) return false;
    if (m_external) {
      std::memcpy(writePointer() + m_written, values, size_t(count) * 4);
    } else if (!m_encoder->scalars(values, count)) {
      return false;
    }
    wrote(count * 4);
    return true;
  }
  uint8_t *beginBlob(size_t bytes, bool reserved = true) {''')
    code=once(code,"  uint32_t remaining() const { return m_readBytes - m_readCursor; }",'''  void readExactScalars(uint32_t* values, uint32_t count) {
    if (!m_current || m_readCursor > m_readBytes ||
        count > UINT32_MAX / 4 || count * 4 != m_readBytes - m_readCursor ||
        (count && !values)) {
      throw std::runtime_error("exact scalar packet bounds");
    }
    if (count) std::memcpy(values, m_read + m_readCursor, size_t(count) * 4);
    m_readCursor += count * 4;
  }
  uint32_t remaining() const { return m_readBytes - m_readCursor; }''')
    changed[path]=(old,code)
    path=a.source/"util_bridgecommand.h"
    old=path.read_text(encoding="utf-8")
    code=once(old,"Command(Commands::D3D9Command command, uintptr_t handle, Commands::Flags flags, bool uid);",
        "Command(Commands::D3D9Command command, uintptr_t handle, Commands::Flags flags, bool uid, uint32_t inlineBound = 256);")
    code=once(code,'''    template <size_t N>
    Command(Commands::D3D9Command c, uintptr_t h, Commands::Flags f, const bridge_data::Packet<N> &p)
        : Command(c, h, f, false) {''','''    template <size_t N>
    static uint32_t packetBound(const bridge_data::Packet<N>& p) {
#ifdef REMIX_BRIDGE_CLIENT
      constexpr size_t words = N + 1;
#else
      constexpr size_t words = N;
#endif
      return !p.hasBlob && words <= 64 ? static_cast<uint32_t>(words * 4) : 256u;
    }
    template <size_t N>
    Command(Commands::D3D9Command c, uintptr_t h, Commands::Flags f, const bridge_data::Packet<N> &p)
        : Command(c, h, f, false, packetBound(p)) {''')
    code=once(code,'''#ifdef REMIX_BRIDGE_CLIENT
      send_data(s_cmdUID);
#endif
      for (auto value : p.fields) {
        send_data(value);
      }
      if (p.hasBlob) {''','''      if (!p.hasBlob && fields <= 64) {
#ifdef REMIX_BRIDGE_CLIENT
        std::array<uint32_t, N + 1> values{};
        values[0] = static_cast<uint32_t>(s_cmdUID);
        std::copy(p.fields.begin(), p.fields.end(), values.begin() + 1);
#else
        const auto& values = p.fields;
#endif
        const bool ok = s_pWriterChannel->commands->scalars(values.data(), static_cast<uint32_t>(values.size()));
        m_dataWire.add(fields * 4, 0, ok);
        accept(ok);
        return;
      }
#ifdef REMIX_BRIDGE_CLIENT
      send_data(s_cmdUID);
#endif
      for (auto value : p.fields) {
        send_data(value);
      }
      if (p.hasBlob) {''')
    code=once(code,'''    bridge_data::PacketData<N> p{};
    for (size_t i = 0; i < N; ++i) {''','''    bridge_data::PacketData<N> p{};
    if (!blob) {
      static_assert(N <= UINT32_MAX / 4, "scalar packet size");
      try {
        getReaderChannel().commands->readExactScalars(p.fields.data(), static_cast<uint32_t>(N));
      } catch (...) {
        failRead();
      }
      return p;
    }
    for (size_t i = 0; i < N; ++i) {''')
    changed[path]=(old,code)
    path=a.source/"util_bridgecommand.cpp"
    old=path.read_text(encoding="utf-8")
    code=once(old,'''DECL_COMMAND_FUNC(, Command, Commands::D3D9Command command, uintptr_t handle, Commands::Flags flags, bool uid)''',
        '''DECL_COMMAND_FUNC(, Command, Commands::D3D9Command command, uintptr_t handle, Commands::Flags flags, bool uid, uint32_t inlineBound)''')
    code=once(code,'''accept(s_pWriterChannel->commands->begin({command, flags, 0, m_handle}));''',
        '''accept(s_pWriterChannel->commands->begin({command, flags, 0, m_handle}, inlineBound));''')
    changed[path]=(old,code)
    OUT.mkdir(parents=True,exist_ok=True)
    manifest={}
    for path,(old,code) in changed.items():
        path.write_text(code,encoding="utf-8",newline="\n")
        manifest[path.relative_to(a.source).as_posix()]={
            "before_sha256":hashlib.sha256(old.encode()).hexdigest(),
            "after_sha256":hashlib.sha256(code.encode()).hexdigest()}
    (OUT/"overlay-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
if __name__=="__main__":main()

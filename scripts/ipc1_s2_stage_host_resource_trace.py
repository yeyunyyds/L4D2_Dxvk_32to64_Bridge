# SPDX-License-Identifier: MIT
"""Test-only Host64 resource-byte observer; NEVER modifies seven NVIDIA IPC files.

Run only AFTER the pristine Client32/Host64 pair has been compiled and
attested. Rebuild x64 separately and restore the pristine Host binary.
This adds read-only FNV-1a observations after original resource memcpy,
never substitutes IPC parsing, queue writes, credits, or D3D calls.
"""
import argparse
import hashlib
from pathlib import Path
import re
from prepare_ipc1_nvidia_original import PINNED, assert_bytes

PREPARED="bridge/src/server/main.cpp"
SEVEN=tuple("bridge/src/util/" + name for name in PINNED)
MARKER="IPC1_S2_HOST_RESOURCE_BYTES"

HELPER=r"""
// BEGIN IPC1_S2_TEST_ONLY_HOST_BYTES_OBSERVER
static uint64_t ipc1S2BytesHash(const void* raw, size_t size,
                               uint64_t acc = 14695981039346656037ULL) {
  const auto* data = static_cast<const uint8_t*>(raw);
  for (size_t i = 0; i < size; ++i) {
    acc ^= uint64_t(data[i]);
    acc *= 1099511628211ULL;
  }
  return acc;
}
static void ipc1S2LogObservedBytes(const char* kind, uint32_t uid,
                                   uint64_t checksum, size_t bytes) {
  std::stringstream ss;
  ss << "IPC1_S2_HOST_RESOURCE_BYTES kind=" << kind
     << " uid=" << uid << " bytes=" << bytes
     << " fnv64=" << std::hex << std::setfill('0') << std::setw(16)
     << checksum << std::dec
     << " data_pos=" << DeviceBridge::getReaderChannel().get_data_pos()
     << " data_total=" << DeviceBridge::getReaderChannel().data->get_total_size();
  bridge_util::Logger::info(ss.str());
}
static void ipc1S2LogSurfaceRows(uint32_t uid, const void* raw,
                                  size_t rowPitch, size_t rowBytes,
                                  size_t numRows) {
  uint64_t checksum = 14695981039346656037ULL;
  const auto* data = static_cast<const uint8_t*>(raw);
  for (size_t y = 0; y < numRows; ++y) {
    checksum = ipc1S2BytesHash(data + y * rowPitch, rowBytes, checksum);
  }
  ipc1S2LogObservedBytes("SURFACE", uid, checksum, rowBytes * numRows);
}
// Post-command snapshots are observations, not credit actions. The exact
// NVIDIA credit block between PRE and POST remains byte-for-byte untouched.
static void ipc1S2LogCredit(const char* phase, uint32_t uid,
                            const Header& hdr) {
  const auto& reader = DeviceBridge::getReaderChannel();
  std::stringstream ss;
  ss << "IPC1_S2_HOST_CREDIT phase=" << phase
     << " tick_ms=" << GetTickCount64()
     << " uid=" << uid
     << " command=" << static_cast<uint32_t>(hdr.command)
     << " header_end=" << hdr.dataOffset
     << " reader_pos=" << reader.get_data_pos()
     << " server_pos=" << *reader.serverDataPos
     << " expected_pos=" << *reader.clientDataExpectedPos
     << " reset_required=" << static_cast<unsigned>(*reader.serverResetPosRequired);
  bridge_util::Logger::info(ss.str());
}
// END IPC1_S2_TEST_ONLY_HOST_BYTES_OBSERVER
"""

def replace_in_case(host: str, case: str, old: str, new: str) -> str:
    anchor="case "+case+":"
    if host.count(anchor)!=1:
        raise ValueError("unexpected original Host handler count: "+case)
    begin=host.index(anchor)
    end=host.find("\n      case ",begin+len(anchor))
    if end<0:
        raise ValueError("missing next original Host switch handler: "+case)
    block=host[begin:end]
    if block.count(old)!=1:
        raise ValueError("original Host observed memcpy boundary drift: "+case)
    return host[:begin]+block.replace(old,new,1)+host[end:]

def insert_trace(source: Path)->dict:
    source=source.resolve()
    if not (source/"bridge/src/util/util_bridgecommand.cpp").is_file():
        raise FileNotFoundError("original NVIDIA IPC tree missing")
    # Keep all seven pinned transport bytes unchanged by this observer.
    assert_bytes(source)
    before={p:hashlib.sha256((source/p).read_bytes()).hexdigest() for p in SEVEN}
    path=source/PREPARED
    old=path.read_text(encoding="utf-8")
    if MARKER in old:
        raise ValueError("trace already injected; fail closed")
    if old.count("void ProcessDeviceCommandQueue()")!=1:
        raise ValueError("Host command loop anchor drift")
    first_include=re.search(r"^#include\s",old,re.M)
    if not first_include:
        raise ValueError("Host translation unit include site missing")
    with_header=old[:first_include.start()]+"#include <iomanip>\n"+old[first_include.start():]
    out=with_header.replace("void ProcessDeviceCommandQueue()",
          HELPER+"\nvoid ProcessDeviceCommandQueue()",1)
    for case,kind in (
        ("IDirect3DVertexBuffer9_Unlock","VB"),
        ("IDirect3DIndexBuffer9_Unlock","IB")):
        old_copy="memcpy(pbData, data, SizeToLock);"
        out=replace_in_case(out,case,old_copy,
             old_copy+'\n        ipc1S2LogObservedBytes("'+kind+
             '", currentUID, ipc1S2BytesHash(data, SizeToLock), SizeToLock);')
    # Staged LDB Host Surface upload is NOT upstream FOR_EACH_RECT_ROW:
    # LDB replaces the copy with its validated l4d2_upload::copyRows.
    # Verify that this actual after-IPC copy path and success guard remain
    # in the same original switch case. Observe only AFTER copying/unlocking.
    case="IDirect3DSurface9_UnlockRect"
    case_anchor="case "+case+":"
    start=out.index(case_anchor)
    end=out.find("\n      case ",start+len(case_anchor))
    if end<0:
        raise ValueError("staged Surface handler end missing")
    block=out[start:end]
    for required in ("const bool copied = l4d2_upload::copyRows(",
                     "const auto unlockResult",
                     "if (!copied || FAILED(unlockResult))",
                     "pData", "IncomingPitch", "rowSize", "numRows"):
        if required not in block:
            raise ValueError("staged LDB Surface byte-consumption path drift: "+required)
    final="\n        break;\n      }"
    if block.count(final)!=1:
        raise ValueError("staged Surface final success exit not unique")
    observe=("\n        ipc1S2LogSurfaceRows(currentUID, pData, IncomingPitch, "
             "rowSize, numRows);")
    out=out[:start]+block.replace(final,observe+final,1)+out[end:]
    if out.count("ipc1S2LogObservedBytes(\"VB\"")!=1 or out.count("ipc1S2LogObservedBytes(\"IB\"")!=1 or out.count("ipc1S2LogSurfaceRows(currentUID")!=1:
        raise ValueError("three original Host observation sites missing")
    # Read-only samples surrounding exact original Host credit code. Keep
    # the raw per-command UID from its original PULL_U, including commands
    # with no VB payload; do not synthesize it from the client fixture.
    header_anchor="    const Header rpcHeader = DeviceBridge::pop_front();"
    uid_anchor="      PULL_U(currentUID);"
    credit_start="    *DeviceBridge::getReaderChannel().serverDataPos = DeviceBridge::get_data_pos();"
    credit_end="    const auto count = DeviceBridge::end_read_data();"
    for anchor in (header_anchor,uid_anchor,credit_start,credit_end):
        if out.count(anchor)!=1:
            raise ValueError("exact restored Host credit observer anchor absent: "+anchor)
    out=out.replace(header_anchor,header_anchor+"\n    uint32_t ipc1S2ObservedUid = 0;",1)
    out=out.replace(uid_anchor,uid_anchor+"\n      ipc1S2ObservedUid = currentUID;",1)
    out=out.replace(credit_start,'    ipc1S2LogCredit("PRE", ipc1S2ObservedUid, rpcHeader);\n'+credit_start,1)
    out=out.replace(credit_end,'    ipc1S2LogCredit("POST", ipc1S2ObservedUid, rpcHeader);\n'+credit_end,1)
    path.write_text(out,encoding="utf-8",newline="\n")
    after={p:hashlib.sha256((source/p).read_bytes()).hexdigest() for p in SEVEN}
    assert_bytes(source)
    if after!=before:
        raise ValueError("observer illegally modified original NVIDIA transport")
    print("IPC1_S2_LAB_ONLY_HOST_RESOURCE_TRACE_STAGE_PASS "
          "original_ipc_blobs_unchanged=1 sites=3 original_host_memcpy_preserved=1 "
          "transport_methods_unmodified=1 player_host=0",flush=True)
    return {"host_source_sha256":hashlib.sha256(out.encode()).hexdigest(),
            "original_selected_ipc_sha256":before}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    args=parser.parse_args()
    insert_trace(args.source)

if __name__=="__main__":
    main()

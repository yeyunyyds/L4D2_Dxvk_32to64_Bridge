# SPDX-License-Identifier: MIT
"""Optional read-only x86 outer-serializer observer for the original IPC1 lab.

Never changes the seven source-locked transport files, command payload,
original constructor/destructor, reader semaphore, or timeout policy.
Compile only a separate diagnostic DLL; restore the pristine x86 binary.
"""
import argparse
import hashlib
from pathlib import Path
from prepare_ipc1_nvidia_original import assert_bytes

SITE="bridge/src/client/lockable_buffer.h"
ORIGINAL="""        ClientMessage c(UnlockCmd, getId(), cmdFlags);
        c.send_many(offset, size, lockInfo.flags);
        if (m_bUseSharedHeap) {
          c.send_data(lockInfo.bufferId);
        } else if (m_optimizedLock) {
          const uint32_t dataOffset = static_cast<uint32_t*>(ptr) -
            DeviceBridge::getWriterChannel().get_data_ptr();
          c.send_data(dataOffset);
        } else {
          c.send_data(size, ptr);
        }"""

OBSERVED="""        // IPC1 S2 diagnostic-only outer observation, only 8MiB native trial.
        const bool ipc1S2Observe = size == 8388608u && !m_bUseSharedHeap && !m_optimizedLock;
        auto ipc1S2CreditSample = [&](const char* phase, size_t uid) {
          if (!ipc1S2Observe) return;
          const auto& writer = DeviceBridge::getWriterChannel();
          bridge_util::Logger::info(
            std::string("IPC1_S2_CLIENT_CREDIT phase=") + phase +
            " tick_ms=" + std::to_string(GetTickCount64()) +
            " uid=" + std::to_string(uid) +
            " command=" + std::to_string(static_cast<uint32_t>(UnlockCmd)) +
            " writer_pos=" + std::to_string(writer.get_data_pos()) +
            " server_pos=" + std::to_string(*writer.serverDataPos) +
            " expected_pos=" + std::to_string(*writer.clientDataExpectedPos) +
            " reset_required=" + std::to_string(static_cast<unsigned>(*writer.serverResetPosRequired)) +
            " bridge_running=" + std::to_string(static_cast<unsigned>(gbBridgeRunning)));
        };
        size_t ipc1S2UID = ClientMessage::get_uid();
        ipc1S2CreditSample("BEFORE_CTOR_CANDIDATE", ipc1S2UID);
        {
          ClientMessage c(UnlockCmd, getId(), cmdFlags);
          ipc1S2UID = c.get_uid();
          ipc1S2CreditSample("AFTER_CTOR", ipc1S2UID);
          c.send_many(offset, size, lockInfo.flags);
          if (m_bUseSharedHeap) {
            c.send_data(lockInfo.bufferId);
          } else if (m_optimizedLock) {
            const uint32_t dataOffset = static_cast<uint32_t*>(ptr) -
              DeviceBridge::getWriterChannel().get_data_ptr();
            c.send_data(dataOffset);
          } else {
            ipc1S2CreditSample("BEFORE_BLOB", ipc1S2UID);
            c.send_data(size, ptr);
            ipc1S2CreditSample("AFTER_BLOB", ipc1S2UID);
          }
        }
        // The genuine NVIDIA destructor has run; only an actual matching
        // Host Header/UID trace establishes successful physical reception.
        ipc1S2CreditSample("AFTER_DTOR", ipc1S2UID);"""

def stage(source):
    source=source.resolve()
    assert_bytes(source)
    file=source/SITE
    original=file.read_text(encoding="utf-8")
    if original.count(ORIGINAL)!=1 or "IPC1_S2_CLIENT_CREDIT" in original:
        raise ValueError("actual original outer Unlock serializer anchor drift")
    observed=original.replace(ORIGINAL,OBSERVED,1)
    file.write_text(observed,encoding="utf-8",newline="\n")
    assert_bytes(source)
    print("IPC1_S2_CLIENT_OUTER_CREDIT_OBSERVER_STAGED original_transport_unchanged=1 "
          "payload_and_original_lifetime_unchanged=1 diagnostic_dll_only=1 source_sha256="+
          hashlib.sha256(observed.encode("utf-8")).hexdigest(),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    stage(parser.parse_args().source)

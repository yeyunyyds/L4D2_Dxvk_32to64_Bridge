# SPDX-License-Identifier: MIT
# Copyright (c) 2026 yeyunyyds.
"""F03: restore outer VB/IB resource bookkeeping and backend checks.

Keep original IPC1 scalar reads, reserved-offset semantics and seven blobs.
This stage does not create IPC2 read pins or claim to fix queue liveness.
"""
from pathlib import Path
import argparse
import json
import re

from prepare_ipc1_nvidia_original import ROOT, prepare, assert_bytes
from prepare_ipc1_full_port_surface import stage as stage_surface, once, sha

HOST = "bridge/src/server/main.cpp"
CLIENT = "bridge/src/client/lockable_buffer.h"

def case_region(text, opcode):
    marker = "      case " + opcode + ":"
    if text.count(marker) != 1:
        raise ValueError("missing or duplicate case: " + opcode)
    a = text.index(marker)
    m = re.search(r"^      (?:case |default:)", text[a + len(marker):], re.M)
    if not m:
        raise ValueError("missing case terminator: " + opcode)
    return text[a:a + len(marker) + m.start()]

def destroy_case(body, resource):
    # Keep original destroy sequence; restore LDB's resource inventory cleanup.
    return once(body, "        gpD3DResources.erase(pHandle);",
                "        gpD3DResources.erase(pHandle);\n"
                "        gResourceInventory.erase(pHandle);\n"
                "        gColorParents.erase(pHandle);\n"
                "        gColorTextures.erase(pHandle);")

def unlock_case(body, resource, kind):
    # Exact scalar reads and three original source routes, with outer checks
    # before backend Lock. No get_packet, read pin, lease or wire change.
    begin = "        PULL_U(OffsetToLock);"
    end = "        break;"
    if body.count(begin) != 1 or body.count(end) != 1:
        raise ValueError("original unlock boundaries changed")
    old = body[body.index(begin):body.index(end)]
    for token in ("PULL_U(SizeToLock);", "PULL_D(Flags);", "PULL_D(DataOffset);",
                  "PULL_U(allocId);", "DeviceBridge::get_data(&data)",
                  "memcpy(pbData, data, SizeToLock);"):
        if old.count(token) != 1:
            raise ValueError("original wire token drift: " + token)
    new = f"""        PULL_U(OffsetToLock);
        PULL_U(SizeToLock);
        PULL_D(Flags);
        const auto resource = lookupHostHandle(gpD3DResources, pHandle);
        const auto buffer = resource && resource->GetType() == D3DRTYPE_{kind}
          ? static_cast<IDirect3D{resource}9*>(resource) : nullptr;
        if (!buffer) {{
          ipc1S2HostFault("host-buffer-handle", static_cast<uint32_t>(rpcHeader.command), currentUID);
          return;
        }}
        void* data = nullptr;
        if (Commands::IsDataReserved(rpcHeader.flags)) {{
          PULL_D(DataOffset);
          // Original IPC1 offset is in DataQueue words, not bytes.
          // Bounds check only: no IPC2 lease or lifetime guarantee is added.
          const auto& channel = DeviceBridge::getReaderChannel();
          const size_t capacity = channel.data->get_total_size();
          const size_t words = static_cast<size_t>(SizeToLock) / sizeof(uint32_t)
            + (SizeToLock % sizeof(uint32_t) != 0);
          if (static_cast<size_t>(DataOffset) > capacity ||
              words > capacity - static_cast<size_t>(DataOffset)) {{
            ipc1S2HostFault("host-buffer-reserved-range", static_cast<uint32_t>(rpcHeader.command), currentUID);
            return;
          }}
          data = channel.get_data_ptr() + DataOffset;
        }} else if (Commands::IsDataInSharedHeap(rpcHeader.flags)) {{
          PULL_U(allocId);
          auto* base = SharedHeap::getBuf(allocId);
          const size_t capacity = SharedHeap::getAllocationSize(allocId);
          if (!base || OffsetToLock > capacity || SizeToLock > capacity - OffsetToLock) {{
            ipc1S2HostFault("host-buffer-shared-allocation", static_cast<uint32_t>(rpcHeader.command), currentUID);
            return;
          }}
          data = base + OffsetToLock;
        }} else {{
          const auto size = DeviceBridge::get_data(&data);
          if (SizeToLock != size) {{
            ipc1S2HostFault("host-buffer-size", static_cast<uint32_t>(rpcHeader.command), currentUID);
            return;
          }}
        }}
        if (SizeToLock && !l4d2_upload::pointerSpan(data, SizeToLock)) {{
          ipc1S2HostFault("host-buffer-source", static_cast<uint32_t>(rpcHeader.command), currentUID);
          return;
        }}
        void* pbData = nullptr;
        const auto lockResult = l4d2_api_wait::backend([&]() {{ return buffer->Lock(OffsetToLock, SizeToLock, &pbData, Flags); }});
        l4d2_data::backend(static_cast<uint16_t>(rpcHeader.command), false, SizeToLock, lockResult);
        if (FAILED(lockResult)) {{
          ipc1S2HostFault("host-buffer-lock", static_cast<uint32_t>(rpcHeader.command), currentUID);
          return;
        }}
        const bool copied = l4d2_upload::copyBuffer(pbData, data, SizeToLock);
        const auto unlockResult = l4d2_api_wait::backend([&]() {{ return buffer->Unlock(); }});
        l4d2_data::backend(static_cast<uint16_t>(rpcHeader.command), true, 0, unlockResult);
        if (!copied || FAILED(unlockResult)) {{
          ipc1S2HostFault("host-buffer-upload", static_cast<uint32_t>(rpcHeader.command), currentUID);
          return;
        }}

"""
    return once(body, old, new)

def stage(source):
    source = source.resolve()
    assert_bytes(source)
    path = source / HOST
    original = path.read_text(encoding="utf-8")
    current = original
    changes = {}
    for name, kind in (("VertexBuffer", "VERTEXBUFFER"), ("IndexBuffer", "INDEXBUFFER")):
        for method in ("Destroy", "Unlock"):
            opcode = "IDirect3D" + name + "9_" + method
            before = case_region(current, opcode)
            after = destroy_case(before, name) if method == "Destroy" else unlock_case(before, name, kind)
            current = once(current, before, after)
            changes[opcode] = {"before": sha(before), "after": sha(after)}
    # Client mapped-shadow implementation is retained from LDB by S2;
    # confirm these are present, rather than importing a second allocator.
    client = (source / CLIENT).read_text(encoding="utf-8")
    for token in ("MappedBufferShadow", "m_mappedShadow->acquire()", "m_mappedShadow->release()",
                  "ClientMessage c(UnlockCmd, getId(), cmdFlags);",
                  "c.send_many(offset, size, lockInfo.flags);"):
        if token not in client:
            raise ValueError("missing retained Client feature: " + token)
    for token in ("DeviceBridge::get_packet<", "DeviceBridge::pinRead(", "DeviceBridge::unpinRead(",
                  "DeviceBridge::reservedData(", "DeviceBridge::destroyReadPins("):
        if token in current:
            raise ValueError("later transport API remains in Host: " + token)
    path.write_text(current, encoding="utf-8", newline="\n")
    assert_bytes(source)
    receipt = {"profile": "IPC1-full-port-F03-buffer-parity",
               "original_seven_unchanged": True, "host_cases": changes,
               "client_mapped_shadow_source_retained": True,
               "reserved_range_check_not_lifetime_proof": True,
               "original_liveness_negative_still_applies": True,
               "runtime_proven": False, "player_ready": False}
    out = ROOT / "work/ipc1-full-port-buffer-parity.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("IPC1_FULL_PORT_BUFFER_SOURCE_STAGED", json.dumps(receipt, sort_keys=True))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=ROOT / ".deps/ipc1-full-port-surface")
    a = p.parse_args()
    if a.source.exists():
        p.error("fresh source path required")
    prepare(a.source)
    stage_surface(a.source)
    stage(a.source)

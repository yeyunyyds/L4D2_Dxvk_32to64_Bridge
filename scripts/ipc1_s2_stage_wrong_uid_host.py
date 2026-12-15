# SPDX-License-Identifier: MIT
"""Isolated Host64 *application-level* wrong-UID response trial.

The genuine NVIDIA original transport/reverse Command wire remains untouched.
Only the first 48-byte CreateVertexBuffer Host HRESULT reply is assigned a
wrong UID. Client-side strict Bridge_Response verification must reject it.
Use ONLY for a native expected-negative test, never player distribution.
"""
import argparse
import hashlib
from pathlib import Path
from prepare_ipc1_nvidia_original import assert_bytes

FILE="bridge/src/server/main.cpp"
FIRST="case IDirect3DDevice9Ex_CreateVertexBuffer:"
NEXT="case IDirect3DDevice9Ex_CreateIndexBuffer:"
CALL="SEND_OPTIONAL_CREATE_FUNCTION_SERVER_RESPONSE(hresult, currentUID);"
MARKER="IPC1_S2_LAB_WRONG_UID_CREATEVB"

def stage(source:Path)->str:
    source=source.resolve()
    assert_bytes(source)
    file=source/FILE
    data=file.read_text(encoding="utf-8")
    if data.count(FIRST)!=1 or data.count(NEXT)!=1 or MARKER in data:
        raise ValueError("unexpected Host original CreateVB region or duplicate wrongUID injection")
    a=data.index(FIRST)
    z=data.index(NEXT,a)
    block=data[a:z]
    if block.count(CALL)!=1 or "PULL_U(Length);" not in block:
        raise ValueError("original CreateVB response semantics drift")
    injection="""if (Length == 48u) {
          const uint32_t wrongUID = currentUID + 1u;
          bridge_util::Logger::warn(format_string(
            "IPC1_S2_LAB_WRONG_UID_CREATEVB expected=%u sent=%u bytes=%u",
            currentUID, wrongUID, Length));
          SEND_OPTIONAL_CREATE_FUNCTION_SERVER_RESPONSE(hresult, wrongUID);
        } else {
          SEND_OPTIONAL_CREATE_FUNCTION_SERVER_RESPONSE(hresult, currentUID);
        }"""
    data=data[:a]+block.replace(CALL,injection,1)+data[z:]
    file.write_text(data,encoding="utf-8",newline="\n")
    assert_bytes(source)
    digest=hashlib.sha256(data.encode("utf-8")).hexdigest()
    print("IPC1_S2_TEST_ONLY_WRONG_UID_HOST_STAGE_PASS original_seven_unmodified=1 "
          "reversible_nontransport_only=1 case=CreateVertexBuffer bytes=48 "
          "original_reply_wire_and_command_unmodified=1 "
          "source_sha256="+digest,flush=True)
    return digest

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",required=True,type=Path)
    a=ap.parse_args()
    stage(a.source)

if __name__=="__main__":
    main()

# SPDX-License-Identifier: MIT
"""Test-only Host x64 D3D9 command stall after genuine IPC original dequeue.

Stage into the already observed non-transport Host main.cpp only. This is
a separate instrumented binary and never the game/native control binary.
Only stalls the first 256KiB (lab negative) OR 8MiB (default-profile\nrecovery) VB Unlock before Host pulls blob; only once per fresh process.
"""
from pathlib import Path
import argparse
import hashlib
from prepare_ipc1_nvidia_original import assert_bytes

SITE="bridge/src/server/main.cpp"
LAB_MARKER="IPC1_S2_LAB_HOST_STALL_BEGIN"
FIRST="case IDirect3DVertexBuffer9_Unlock:"
NEXT="case IDirect3DVertexBuffer9_GetDesc:"
AFTER="        PULL_D(Flags);"

def stage(source: Path, millis:int)->str:
    if not 100<=millis<=2000:
        raise ValueError("bounded test-only stall must be 100..2000ms")
    source=source.resolve()
    assert_bytes(source)
    f=source/SITE
    data=f.read_text(encoding="utf-8")
    if data.count(FIRST)!=1 or data.count(NEXT)!=1 or LAB_MARKER in data:
        raise ValueError("exact original Host VB Unlock region missing, duplicate or restaged")
    a=data.index(FIRST)
    e=data.index(NEXT,a)
    block=data[a:e]
    needed=("PULL_U(SizeToLock);", AFTER, "memcpy(pbData, data, SizeToLock);")
    if any(block.count(k)!=1 for k in needed):
        raise ValueError("original VB Unlock protocol/consumption drift")
    insert=(AFTER+"\n"
     "        // IPC1 S2 TEST-ONLY: stall Host BEFORE consuming original incoming blob.\n"
     "        if (SizeToLock == 262144u || SizeToLock == 8388608u) {\n"
     "          static bool ipc1S2Once = false;\n"
     "          if (!ipc1S2Once) {\n"
     "            ipc1S2Once = true;\n"
     "            bridge_util::Logger::warn(\"IPC1_S2_LAB_HOST_STALL_BEGIN ms="+str(millis)+"\");\n"
     "            Sleep("+str(millis)+");\n"
     "            bridge_util::Logger::warn(\"IPC1_S2_LAB_HOST_STALL_END ms="+str(millis)+"\");\n"
     "          }\n"
     "        }")
    block=block.replace(AFTER,insert,1)
    modified=data[:a]+block+data[e:]
    f.write_text(modified,encoding="utf-8",newline="\n")
    assert_bytes(source)
    proof=hashlib.sha256(modified.encode("utf-8")).hexdigest()
    print("IPC1_S2_STALLED_HOST_SOURCE_STAGE_PASS original_seven_unmodified=1 "
          "x64_nontransport_only=1 stall_ms="+str(millis)+
          " original_VB_Unlock_blob_consume_preserved=1 source_sha256="+proof,
          flush=True)
    return proof

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,required=True)
    ap.add_argument("--stall-ms",type=int,default=1500)
    args=ap.parse_args()
    stage(args.source,args.stall_ms)

if __name__=="__main__":
    main()

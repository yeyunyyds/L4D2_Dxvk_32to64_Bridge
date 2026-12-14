#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Extract byte-identical NVIDIA original Bridge::syncDataQueue method.

The test harness supplies only Bridge<...> static context and options. We do
not rewrite or patch the original method; extracted code retains its original
DECL_BRIDGE_FUNC macro header and literal contents until closing brace.
"""
import argparse, hashlib
from pathlib import Path
ORIGINAL="a3bed63a88cbff78b5db8b7213b4373ea50bc8ec"
START="DECL_BRIDGE_FUNC(void, syncDataQueue, size_t expectedMemUsage, bool posResetOnLastIndex) {"
NEXT="DECL_BRIDGE_FUNC(Header, pop_front) {"
def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def stage(src,out):
    raw=Path(src).read_bytes().replace(b"\r\n",b"\n")
    sha=blob(raw)
    if sha!=ORIGINAL:
        raise ValueError(f"ORIGINAL_NVIDIA_SYNC_METHOD_SOURCE_DRIFT wanted={ORIGINAL} actual={sha}")
    src_text=raw.decode("utf-8")
    if src_text.count(START)!=1 or src_text.count(NEXT)!=1:
        raise ValueError("ORIGINAL_NVIDIA_SYNC_METHOD_ANCHOR_DRIFT")
    i=src_text.index(START)
    j=src_text.index(NEXT,i)
    text=src_text[i:j].rstrip()
    if not text.endswith("}") or text.count("handleOverwriteCondition")!=3:
        raise ValueError("ORIGINAL_NVIDIA_SYNC_METHOD_BOUNDARY_DRIFT")
    if not text.startswith(START) or src_text[i:i+len(text)]!=text:
        raise ValueError("ORIGINAL_NVIDIA_SYNC_METHOD_MUTATED")
    path=Path(out);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text+"\n",encoding="utf-8",newline="\n")
    print("IPC1_S3_ORIGINAL_BRIDGECOMMAND_SYNC_VERBATIM_STAGE_PASS upstream_git_blob="+sha+
          " method_sha256="+hashlib.sha256(text.encode()).hexdigest()+
          " executable_method_untouched=1 source_only=1 game_abi=0")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original",required=True);p.add_argument("--out",required=True)
    a=p.parse_args();stage(a.original,a.out)

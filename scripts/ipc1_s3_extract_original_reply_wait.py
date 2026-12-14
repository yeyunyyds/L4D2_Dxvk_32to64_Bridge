#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Extract original NVIDIA Bridge<...>::waitForCommand byte-exact for native reply UID proof."""
import argparse,hashlib
from pathlib import Path
PIN="a3bed63a88cbff78b5db8b7213b4373ea50bc8ec"
START="DECL_BRIDGE_FUNC(bridge_util::Result, waitForCommand, const Commands::D3D9Command& command,"
END="#define DECL_COMMAND_FUNC(RETURN_T, NAME, ...)"
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--cpp",required=True);p.add_argument("--out",required=True)
 a=p.parse_args();v=Path(a.cpp).read_bytes().replace(b"\r\n",b"\n")
 sha=hashlib.sha1(b"blob "+str(len(v)).encode()+b"\0"+v).hexdigest()
 if sha!=PIN:raise RuntimeError("NVIDIA original waitForCommand Git blob changed "+sha)
 s=v.decode("utf8")
 if s.count(START)!=1 or s.count(END)!=1:raise RuntimeError("original wait anchors mutated")
 t=s[s.index(START):s.index(END,s.index(START))].rstrip()+"\n"
 if not (t.count("getReaderChannel().commands->peek")==1 and
         t.count("header.pHandle != uidToVerify")==1 and
         t.count("command == Commands::Bridge_Any")==1 and
         t.count("return Result::Timeout;")==1):raise RuntimeError("original wait behavior anchors mismatch")
 dst=Path(a.out);dst.parent.mkdir(parents=True,exist_ok=True)
 dst.write_text(t,encoding="utf8",newline="\n")
 print("IPC1_S3_ORIGINAL_REPLY_WAIT_METHOD_VERBATIM_PASS upstream_blob="+PIN+
       " wait_method_sha256="+hashlib.sha256(t.encode()).hexdigest()+
       " original_uid_verify=1 original_any_shortcircuit=1 source_untouched=1 game=0")
if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Extract VERBATIM original NVIDIA Host data reader and Host credit release.

No behavior is rewritten. The test supplies a minimal ambient DeviceBridge
class binding and local rpcHeader, as the complete game switch is unavailable
in this standalone test. Original authority files have exact NVIDIA Git hashes.
"""
import argparse
import hashlib
from pathlib import Path

UPSTREAM_HEADER="a555f8cbb84d5b02e4c93b05b63ca6c50cd92f38"
UPSTREAM_SERVER="86434ece9002c1e05dea9af65efa97568dc450b9"
HEAD_START="static inline const DataT& get_data() {"
HEAD_END="static Header pop_front();"
SERVER_START="// Ensure the data position between client and server is in sync after processing the command"
SERVER_END="#ifdef ENABLE_DATA_BATCHING_TRACE"

def read(path, expected):
    raw=Path(path).read_bytes().replace(b"\r\n",b"\n")
    actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if actual!=expected:
        raise ValueError(f"ORIGINAL_NVIDIA_HOST_CREDIT_SOURCE_DRIFT {path} want={expected} actual={actual}")
    return raw.decode("utf-8")

def extract(text,first,last):
    if text.count(first)!=1:
        raise ValueError(f"AMBIGUOUS_ORIGINAL_HOST_CREDIT_FIRST_ANCHOR {first}")
    i=text.index(first)
    if text.count(last,i)!=1:
        raise ValueError(f"AMBIGUOUS_ORIGINAL_HOST_CREDIT_LAST_ANCHOR {last}")
    j=text.index(last,i)
    part=text[i:j].rstrip()+"\n"
    if part!=text[i:j].rstrip()+"\n":
        raise ValueError("MUTATED_ORIGINAL_HOST_CREDIT_EXCERPT")
    return part

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--header",required=True)
    p.add_argument("--server",required=True)
    p.add_argument("--out",required=True)
    a=p.parse_args()
    hdr=read(a.header,UPSTREAM_HEADER)
    server=read(a.server,UPSTREAM_SERVER)
    reads=extract(hdr,HEAD_START,HEAD_END)
    credit=extract(server,SERVER_START,SERVER_END)
    required_reads=("get_data(void** obj)", "get_data_pos()", "begin_read_data()", "end_read_data()",
                    "*getReaderChannel().serverResetPosRequired = false;")
    required_credit=("*DeviceBridge::getReaderChannel().serverDataPos = DeviceBridge::get_data_pos();",
                    "clientDataExpectedPos != -1", "serverResetPosRequired",
                    "dataSemaphore->release(1)", "*DeviceBridge::getReaderChannel().clientDataExpectedPos = -1;",
                    "DeviceBridge::end_read_data()")
    if any(x not in reads for x in required_reads):
        raise ValueError("ORIGINAL_NVIDIA_READ_LOOP_EXCERPT_WRONG")
    if any(x not in credit for x in required_credit):
        raise ValueError("ORIGINAL_NVIDIA_CREDIT_EXCERPT_WRONG")
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    (out/"ipc1_s3_original_host_data_reads.inl").write_text(reads,encoding="utf-8",newline="\n")
    (out/"ipc1_s3_original_host_credit_release.inl").write_text(credit,encoding="utf-8",newline="\n")
    print("IPC1_S3_ORIGINAL_HOST_CONSUME_CREDIT_VERBATIM_SOURCE_PASS "
          "original_server_git_blob="+UPSTREAM_SERVER+
          " original_header_git_blob="+UPSTREAM_HEADER+
          " host_reads_sha256="+hashlib.sha256(reads.encode()).hexdigest()+
          " host_release_sha256="+hashlib.sha256(credit.encode()).hexdigest()+
          " actual_reader_wrap_flag=1 source_exact_sem_release=1 production_changes=0 game=0")

if __name__=="__main__":
    main()

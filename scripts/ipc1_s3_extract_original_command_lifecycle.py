#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Byte-exact extraction of the NVIDIA original Command ctor/dtor and inline upload.

Only the method owner is bound to the S3 test template by the compiler's
macro. The original extracted C++ tokens are not edited, nor are any pinned
NVIDIA transport source files changed.
"""
import argparse
import hashlib
from pathlib import Path

GIT_CPP="a3bed63a88cbff78b5db8b7213b4373ea50bc8ec"
GIT_HEADER="a555f8cbb84d5b02e4c93b05b63ca6c50cd92f38"
CTOR="DECL_COMMAND_FUNC(,Command,const Commands::D3D9Command command,"
DTOR="DECL_COMMAND_FUNC(,~Command) {"
END="template class Bridge<BridgeId::Module>;"
UPLOAD="inline void send_data(const DataT size, const void* obj) {"
NEXT="template<typename... Ts>"
def git_blob(content):
    return hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest()
def read(path,want):
    data=Path(path).read_bytes().replace(b"\r\n",b"\n")
    sha=git_blob(data)
    if sha!=want:raise RuntimeError(f"NVIDIA_UPSTREAM_PIN_DRIFT {path}: actual={sha} expected={want}")
    return data.decode("utf-8")
def cut(src,anchor,end):
    if src.count(anchor)!=1 or src.count(end)!=1:
        raise RuntimeError("NVIDIA_ORIGINAL_METHOD_BOUNDARY_MISSING_OR_AMBIGUOUS")
    i=src.index(anchor);j=src.index(end,i)
    text=src[i:j].rstrip()+"\n"
    if not text.startswith(anchor):raise RuntimeError("NVIDIA_ORIGINAL_METHOD_NOT_EXACT")
    return text
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cpp",required=True);p.add_argument("--header",required=True)
    p.add_argument("--out",required=True)
    a=p.parse_args()
    src=read(a.cpp,GIT_CPP);hdr=read(a.header,GIT_HEADER)
    lifecycle=cut(src,CTOR,END)
    if lifecycle.count(DTOR)!=1 or lifecycle.count(CTOR)!=1 or \
       lifecycle.count("s_pWriterChannel->commands->push")!=1 or \
       lifecycle.count("s_pWriterChannel->data->push((UINT)s_cmdUID)")!=1:
        raise RuntimeError("ORIGINAL_NVIDIA_CTOR_DTOR_TOKENS_MISMATCH")
    upload=cut(hdr,UPLOAD,NEXT)
    if upload.count("syncDataQueue(memUsed, true)")!=1 or \
       upload.count("data->push(size, obj)")!=1 or \
       not upload.endswith("}\n"):
        raise RuntimeError("ORIGINAL_NVIDIA_SEND_DATA_TOKENS_MISMATCH")
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    (out/"ipc1_s3_original_command_lifecycle.inl").write_text(lifecycle,encoding="utf-8",newline="\n")
    (out/"ipc1_s3_original_command_upload.inl").write_text(upload,encoding="utf-8",newline="\n")
    print("IPC1_S3_ORIGINAL_COMMAND_CTOR_DTOR_INLINE_UPLOAD_SOURCE_LOCK_PASS "+
          "original_cpp_git_blob="+GIT_CPP+" original_header_git_blob="+GIT_HEADER+
          " ctor_dtor_sha256="+hashlib.sha256(lifecycle.encode()).hexdigest()+
          " inline_send_data_sha256="+hashlib.sha256(upload.encode()).hexdigest()+
          " exact_source_unmodified=1 actual_two_pid=0 game=0")
if __name__=="__main__":main()

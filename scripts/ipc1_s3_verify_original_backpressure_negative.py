#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed parser for real ORIGINAL NVIDIA two-process pressure circular wait.

ONLY accepts actual source-locked PE32 Writer and PE32+ Host diagnostic stderr
showing Writer stalled before publishing next original Header while Host
already consumed all prior Headers but cannot cross the demanded reset.
EXPECTED NEGATIVE, never report as a successful upload or performance pass.
"""
import argparse
from pathlib import Path

WRITER="IPC1_S3_ORIGINAL_STRESS_WRITER_DIAG"
HOST="IPC1_S3_ORIGINAL_STRESS_HOST_DIAG"
HOST_BEFORE="IPC1_S3_STRESS_HOST_AFTER_READ"
CLIENT_BEFORE="IPC1_S3_STRESS_BEFORE_SEND"
def lines(blob,prefix):
    return [line.strip() for line in blob.splitlines() if line.strip().startswith(prefix+" ")]
def kv(row,prefix):
    if not row.startswith(prefix+" "):
        raise ValueError("unrecognized OS receipt")
    result={}
    for item in row.split()[1:]:
        if item.count("=")!=1:raise ValueError("invalid original machine receipt")
        k,v=item.split("=",1)
        if k in result:raise ValueError("duplicate source receipt field")
        result[k]=v
    return result
def verify(writer_stderr,host_stderr,writer_exit,host_exit,announce=True):
    w=Path(writer_stderr).read_text(encoding="utf-8",errors="replace")
    h=Path(host_stderr).read_text(encoding="utf-8",errors="replace")
    if writer_exit!=19 or host_exit!=19:
        raise ValueError("only expect actual source-original both real process exit19, not throughput exit0")
    wr=lines(w,WRITER);ho=lines(h,HOST)
    if len(wr)!=1 or len(ho)!=1:raise ValueError("missing or duplicate original physical Writer/Host failure marker")
    x=kv(wr[0],WRITER);y=kv(ho[0],HOST)
    idx=int(x.get("index","-1"))
    if idx<8 or idx>1199 or int(y.get("index","-1"))!=idx:
        raise ValueError("not the same original blocked in-flight Header ordinal")
    if int(x.get("next_uid","0"))!=idx+1:
        raise ValueError("original Command destructor sequence not synchronized")
    if int(x.get("exhausted","0"))<1 or int(x.get("warnings","0"))<1:
        raise ValueError("not a real original syncDataQueue finite retry failure")
    if int(y.get("result","-1"))!=2:
        raise ValueError("Host did not genuinely time out with no published next Header")
    if int(y.get("expected_pHandle","0"))!=0x700000+idx:
        raise ValueError("Host next expected original resource UID not proven")
    if int(y.get("observed_pHandle","-1"))!=0:
        raise ValueError("Host had an actual next published Header; not this circular wait")
    hostpos=int(y.get("reader_pos","-1"))
    protected=int(y.get("protected_pos","-1"))
    if hostpos<1 or protected!=hostpos-1:
        raise ValueError("Original Host did not consume all old commands up to wait marker")
    if int(y.get("needs_reset","-1"))!=1 or int(y.get("credit_releases","-1"))!=0:
        raise ValueError("Original Host source credit gate could release; wrong negative classification")
    if int(y.get("writer_read_pos","-1"))!=hostpos:
        raise ValueError("NVIDIA source shared Reader data cursor not actually published")
    all_reads=[kv(row,HOST_BEFORE) for row in lines(h,HOST_BEFORE)]
    if not any(int(a.get("index","-1"))==idx-1 and
               int(a.get("host_pos","-1"))==hostpos and
               int(a.get("protected","-1"))==protected and
               int(a.get("reset","0"))==1 for a in all_reads):
        raise ValueError("Host never attested reading last actually published original Header")
    befores=[kv(row,CLIENT_BEFORE) for row in lines(w,CLIENT_BEFORE)]
    if not any(int(a.get("index","-1"))==idx and
               int(a.get("writer_pos","-1"))==hostpos for a in befores):
        raise ValueError("Writer was not at original end-of-ring wrap when it blocked")
    if "IPC1_S3_ORIGINAL_COMMAND_1200_STRESS_FAIL original NVIDIA sender lost data credit / retry exhaustion" not in w:
        raise ValueError("Original Writer did not explicitly refuse to claim successful transport")
    if "IPC1_S3_ORIGINAL_COMMAND_1200_STRESS_FAIL original Host64 Header UID/order mismatch or queue timeout" not in h:
        raise ValueError("Original Host did not explicitly fail waiting for next Header")
    if announce:
        print("IPC1_S3_ORIGINAL_NVIDIA_CIRCULAR_WAIT_EXPECTED_NEGATIVE_AT_WRAP"
              f" original_real_os_writer32=1 original_real_os_host64=1 blocked_uid_index={idx}"
              f" host_last_processed={idx-1} original_host_pos={hostpos}"
              f" original_protected_pos={protected} pending_reset=1"
              " original_Host_credit_releases=0 source_exact_sync_wait_exhausted=1"
              " no_new_original_header_available_to_consume=1"
              " EXPECTED_NEGATIVE_NOT_THROUGHPUT_SUCCESS=1"
              " game_pixels=0 performance_record_eligible=0")
def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);w=p/"w";h=p/"h"
        w0=("IPC1_S3_STRESS_BEFORE_SEND index=30 size=326 writer_pos=1688 host_pos=8 expected=-1 reset=0 warnings=0\n"+
            "IPC1_S3_ORIGINAL_STRESS_WRITER_DIAG index=30 next_uid=31 warnings=1 exhausted=1 writer_pos=82 host_read_pos=1688 expected_pos=-1 reset_needed=0 command_running=0 bridge_running=1\n"+
            "IPC1_S3_ORIGINAL_COMMAND_1200_STRESS_FAIL original NVIDIA sender lost data credit / retry exhaustion\n")
        h0=("IPC1_S3_STRESS_HOST_AFTER_READ index=29 host_pos=1688 protected=1687 reset=1 releases=0\n"+
            "IPC1_S3_ORIGINAL_STRESS_HOST_DIAG index=30 result=2 expected_pHandle=7340062 observed_pHandle=0 observed_opcode=0 reader_pos=1688 writer_read_pos=1688 protected_pos=1687 needs_reset=1 credit_releases=0\n"+
            "IPC1_S3_ORIGINAL_COMMAND_1200_STRESS_FAIL original Host64 Header UID/order mismatch or queue timeout\n")
        w.write_text(w0);h.write_text(h0);verify(w,h,19,19,False)
        negatives=[
          (w,w0.replace("exhausted=1","exhausted=0")),
          (w,w0.replace("writer_pos=1688","writer_pos=1700")),
          (w,w0.replace("next_uid=31","next_uid=39")),
          (h,h0.replace("credit_releases=0","credit_releases=2")),
          (h,h0.replace("protected_pos=1687","protected_pos=1686")),
          (h,h0.replace("needs_reset=1","needs_reset=0")),
          (h,h0.replace("result=2","result=0")),
          (h,h0.replace("index=30 result=2","index=31 result=2")),
          (h,h0.replace("observed_pHandle=0","observed_pHandle=7340062"))]
        for file,changed in negatives:
            previous=file.read_text()
            file.write_text(changed)
            try:verify(w,h,19,19,False)
            except ValueError:pass
            else:raise AssertionError("accepted forged NVIDIA circular-wait physical counterexample")
            file.write_text(previous)
        for bad in ((0,19),(19,0),(0,0)):
            try:verify(w,h,*bad,announce=False)
            except ValueError:pass
            else:raise AssertionError("reclassified a successful transport exit as deadlock evidence")
        print("IPC1_S3_ORIGINAL_STRESS_DEADLOCK_ORACLE_NEGATIVES_PASS count=12 no_fake_green=1")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--writer-stderr",type=Path)
    p.add_argument("--host-stderr",type=Path)
    p.add_argument("--writer-exit",type=int)
    p.add_argument("--host-exit",type=int)
    a=p.parse_args()
    if a.self_test:selftest()
    elif None not in (a.writer_stderr,a.host_stderr,a.writer_exit,a.host_exit):
        verify(a.writer_stderr,a.host_stderr,a.writer_exit,a.host_exit)
    else:p.error("provide --self-test or complete REAL PE32/PE64 process evidence")
if __name__=="__main__":main()

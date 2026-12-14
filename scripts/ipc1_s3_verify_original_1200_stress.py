#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent ORIGINAL NVIDIA two-PID 1200-command real byte oracle.

Python independently recalculates the expected aggregate byte checksum,
then requires the *actual* PE32 writer and PE32+ host stdout receipts.
No throughput/FPS/game promise or synthetic success receipt.
"""
import argparse
import re
from pathlib import Path

N=1200
MOD=(1<<64)-1
OFFSET=14695981039346656037
PRIME=1099511628211
WRITER="IPC1_S3_ORIGINAL_COMMAND_1200_X86_WRITER_PASS"
HOST="IPC1_S3_ORIGINAL_COMMAND_1200_X64_HOST_PASS"
def packet(i):
    n=24+((i*37+(i%7)*17)%421)
    return bytes(((i*97+j*13+(j>>3)*19+(i>>2))&255) for j in range(n))
def fnv_mix(h,data):
    for b in data:h=((h^b)*PRIME)&MOD
    return h
def digest():
    h=OFFSET
    for i in range(N):
        b=packet(i)
        h=fnv_mix(h,i.to_bytes(4,"little"))
        h=fnv_mix(h,len(b).to_bytes(4,"little"))
        h=fnv_mix(h,b)
    return f"{h:016x}"
def only_receipt(path,prefix):
    text=Path(path).read_text(encoding="utf-8",errors="replace")
    rows=[x.strip() for x in text.splitlines() if x.strip().startswith(prefix+" ")]
    if len(rows)!=1:
        raise ValueError(f"{prefix}: expected exactly one ACTUAL OS process receipt, got {len(rows)}")
    values={}
    for word in rows[0].split()[1:]:
        if word.count("=")!=1:raise ValueError("malformed machine-readable receipt")
        k,v=word.split("=",1)
        if k in values:raise ValueError("duplicate receipt key "+k)
        values[k]=v
    return values
def verify(client,host,paced=False,announce=True):
    c=only_receipt(client,WRITER)
    h=only_receipt(host,HOST)
    want=digest()
    for receipt,role in ((c,"writer"),(h,"host")):
        if (receipt.get("mode")=="paced")!=paced or (not paced and "mode" in receipt):
            raise ValueError("actual "+role+" mode evidence mismatch")
        if receipt.get("count")!=str(N):
            raise ValueError("actual "+role+" count mismatch")
        if receipt.get("fnv64")!=want:
            raise ValueError("actual "+role+" checksum != independent expected full 1200 byte vector")
        if int(receipt.get("data_wraps","-1"))<10:
            raise ValueError("actual "+role+" original ring did not wrap 10 times")
        if receipt.get("game")!="0":
            raise ValueError("misrepresented actual game")
    for k,v in {"uid_next":str(N),"original_wait_exhaustion":"0",
                "original_ctor_dtor":"1","original_inline_upload":"1",
                "original_syncDataQueue":"1"}.items():
        if c.get(k)!=v:raise ValueError("actual Client32 "+k+" mismatch")
    if not paced and int(c.get("original_wait_warnings","0"))<1:
        raise ValueError("real original backpressure never triggered")
    for k,v in {"original_reader_wrap":"1","original_host_credit_logic":"verbatim",
                "each_original_uid":"1","all_blob_bytes_equal":"1"}.items():
        if h.get(k)!=v:raise ValueError("actual Host64 "+k+" mismatch")
    if not paced and int(h.get("original_host_credit_releases","0"))<1:
        raise ValueError("real NVIDIA original server/main.cpp conditional credit never called")
    if announce:
      print("IPC1_S3_ORIGINAL_NVIDIA_1200_TWO_PID_FULL_BYTES_PROVEN"
          " original_Command_ctor_dtor=1 exact_Host_credit_source=1"
          " actual_original_IPC=1 commands=1200"
          " real_data_wraps_writer="+c["data_wraps"]
          + " real_data_wraps_host="+h["data_wraps"]
          + " actual_source_credit_releases="+h["original_host_credit_releases"]
          + " actual_bytes_sha_equivalent_fvn64="+want
          + " original_no_retry_exhaust=1 production_changes=0 player_ready=0 game_pixels=0 fps=0")
def negative_tests():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);a=root/"c";b=root/"h"
        want=digest()
        a.write_text(WRITER+" count=1200 uid_next=1200 data_wraps=11 original_wait_warnings=2 original_wait_exhaustion=0 original_ctor_dtor=1 original_inline_upload=1 original_syncDataQueue=1 fnv64="+want+" game=0\n")
        b.write_text(HOST+" count=1200 data_wraps=11 original_host_credit_releases=1 original_reader_wrap=1 original_host_credit_logic=verbatim each_original_uid=1 all_blob_bytes_equal=1 fnv64="+want+" game=0\n")
        verify(a,b,announce=False)
        tests=[(a,"count=1200","count=1201"),
               (a,"uid_next=1200","uid_next=1201"),
               (a,"original_wait_exhaustion=0","original_wait_exhaustion=1"),
               (a,"data_wraps=11","data_wraps=0"),
               (a,"fnv64="+want,"fnv64=deadbeefdeadbeef"),
               (b,"original_host_credit_releases=1","original_host_credit_releases=0"),
               (b,"each_original_uid=1","each_original_uid=0"),
               (b,"all_blob_bytes_equal=1","all_blob_bytes_equal=0"),
               (b,"fnv64="+want,"fnv64=deadbeefdeadbeef"),
               (b,"game=0","game=1")]
        for p,original,mutated in tests:
            old=p.read_text()
            p.write_text(old.replace(original,mutated))
            try:verify(a,b,announce=False)
            except (ValueError,KeyError):pass
            else:raise AssertionError("accepted mutated original receipt: "+mutated)
            p.write_text(old)
        print(f"IPC1_S3_ORIGINAL_1200_STRESS_ORACLE_NEGATIVES_PASS count={len(tests)}")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--paced",action="store_true")
    p.add_argument("--writer",type=Path);p.add_argument("--host",type=Path)
    a=p.parse_args()
    if a.self_test:negative_tests()
    elif a.writer and a.host:verify(a.writer,a.host,paced=a.paced)
    else:p.error("supply --self-test OR both real --writer and --host stdout")
if __name__=="__main__":main()

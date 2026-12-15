#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage assertions in a COPY of the genuine official261 S3+Host V2 6-record
raster test. No original test fixture modified, no display/window IPC changes.
"""
import argparse
import hashlib
from pathlib import Path

FIXTURE_BLOB="f34d63924c68def993ef10abcfda343fa0edadfb"
LABEL="S1_M105_REAL_OFFICIAL261_UID_V2_DRAW_HRESULT_AND_PIXELS_PASS"
def gitblob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def once(src,old,new):
    if src.count(old)!=1:
        raise ValueError("source-locked original S3 + M105 V2 raster fixture changed "+old[:110])
    return src.replace(old,new,1)

def patch(src):
    if LABEL in src or "s1M105ReadActualDraw" in src:
        raise ValueError("duplicate S1 DXVK Draw receipt raster patch")
    src=once(src,'#include "m105_dxvk_uid_v2.h"',
           '#include "m105_dxvk_uid_v2.h"\n'
           '#include "s1_m105_dxvk_v2_draw_return_receipt.h"')
    anchor=('   const auto* recv=query(ldb_m105uid::NativeAbi,ldb_m105uid::Fingerprint);\n'
            '   require(ldb_m105uid::compatible(recv),"M105 UID receiver v2 ABI drift");')
    injected=(anchor+'\n'
       '   // Exactly the same custom official261 DXVK module and C53 Host thread.\n'
       '   auto* s1M105ReadActualDraw=reinterpret_cast<\n'
       '      ldb_s1_m105_draw_return::ReadThread>(\n'
       '      GetProcAddress(module,"LdbDxvkM105ReadThreadDrawResultV1"));\n'
       '   require(s1M105ReadActualDraw!=nullptr,\n'
       '           "same-module real official261 Draw return export absent");\n'
       '   ldb_s1_m105_draw_return::Snapshot s1M105Initial{};\n'
       '   require(s1M105ReadActualDraw(\n'
       '       ldb_s1_m105_draw_return::Abi,\n'
       '       ldb_s1_m105_draw_return::Fingerprint,\n'
       '       &s1M105Initial,sizeof(s1M105Initial)) &&\n'
       '       s1M105Initial.registryAdmittedV2SubmitCalls==0 &&\n'
       '       s1M105Initial.v2DrawCallsReturned==0 &&\n'
       '       s1M105Initial.v2DrawD3DOk==0,\n'
       '       "no phantom successful V2 Draw before any V2 submit");\n'
       '   require(!s1M105ReadActualDraw(\n'
       '       ldb_s1_m105_draw_return::Abi+1,\n'
       '       ldb_s1_m105_draw_return::Fingerprint,\n'
       '       &s1M105Initial,sizeof(s1M105Initial)) &&\n'
       '       !s1M105ReadActualDraw(\n'
       '       ldb_s1_m105_draw_return::Abi,\n'
       '       ldb_s1_m105_draw_return::Fingerprint,\n'
       '       &s1M105Initial,sizeof(s1M105Initial)-1),\n'
       '       "wrong S1 private telemetry ABI or size accepted");')
    src=once(src,anchor,injected)
    anchor=('     uint32_t executed=0;\n'
            '     auto status=recv->submit(d.p,packet.data(),uint32_t(packet.size()),')
    injected=(
       '     // A real ordinary D3D9 DrawIndexedPrimitive already produced\n'
       '     // pixels above; it MUST NOT affect private original UID V2 counts.\n'
       '     ldb_s1_m105_draw_return::Snapshot s1M105BeforeDirect{};\n'
       '     require(s1M105ReadActualDraw(\n'
       '        ldb_s1_m105_draw_return::Abi,\n'
       '        ldb_s1_m105_draw_return::Fingerprint,\n'
       '        &s1M105BeforeDirect,sizeof(s1M105BeforeDirect)) &&\n'
       '        s1M105BeforeDirect.registryAdmittedV2SubmitCalls==0 &&\n'
       '        s1M105BeforeDirect.v2DrawD3DOk==0,\n'
       '        "ordinary baseline Draw contaminated private V2 counters");\n'
       +anchor)
    src=once(src,anchor,injected)
    anchor='     require(status==Delivery::Accepted&&executed==6,"M103 real native apply");'
    injected=(anchor+'\n'
       '     ldb_s1_m105_draw_return::Snapshot s1M105AfterDirect{};\n'
       '     require(s1M105ReadActualDraw(\n'
       '        ldb_s1_m105_draw_return::Abi,\n'
       '        ldb_s1_m105_draw_return::Fingerprint,\n'
       '        &s1M105AfterDirect,sizeof(s1M105AfterDirect)) &&\n'
       '        s1M105AfterDirect.registryAdmittedV2SubmitCalls==1 &&\n'
       '        s1M105AfterDirect.v2DrawCallsReturned==1 &&\n'
       '        s1M105AfterDirect.v2DrawD3DOk==1 &&\n'
       '        s1M105AfterDirect.v2DrawOtherResult==0 &&\n'
       '        s1M105AfterDirect.lastVerifiedOriginalUid==505 &&\n'
       '        s1M105AfterDirect.lastVerifiedOriginalOrdinal==1005 &&\n'
       '        s1M105AfterDirect.lastReturnedHresult==uint32_t(D3D_OK),\n'
       '        "real DXVK261 V2 UID505 DrawIndexed returned D3D_OK exactly once");')
    src=once(src,anchor,injected)
    anchor='     const auto hostStatus=deliver();'
    injected=(anchor+'\n'
       '     ldb_s1_m105_draw_return::Snapshot s1M105AfterHost{};\n'
       '     require(s1M105ReadActualDraw(\n'
       '        ldb_s1_m105_draw_return::Abi,\n'
       '        ldb_s1_m105_draw_return::Fingerprint,\n'
       '        &s1M105AfterHost,sizeof(s1M105AfterHost)) &&\n'
       '        s1M105AfterHost.registryAdmittedV2SubmitCalls==2 &&\n'
       '        s1M105AfterHost.v2DrawCallsReturned==2 &&\n'
       '        s1M105AfterHost.v2DrawD3DOk==2 &&\n'
       '        s1M105AfterHost.v2DrawOtherResult==0 &&\n'
       '        s1M105AfterHost.lastVerifiedOriginalUid==505 &&\n'
       '        s1M105AfterHost.lastVerifiedOriginalOrdinal==1005,\n'
       '        "real original Host borrowed V2 submit did not execute one real DXVK Draw");')
    src=once(src,anchor,injected)
    anchor=('     require(deliver()==Delivery::StaleLease &&\n'
            '             ack.notifications==1 && host.deliveredBlocks==1,\n'
            '             "M105 duplicated original lease must never redraw/ack");')
    injected=(anchor+'\n'
       '     ldb_s1_m105_draw_return::Snapshot s1M105AfterDuplicate{};\n'
       '     require(s1M105ReadActualDraw(\n'
       '        ldb_s1_m105_draw_return::Abi,\n'
       '        ldb_s1_m105_draw_return::Fingerprint,\n'
       '        &s1M105AfterDuplicate,sizeof(s1M105AfterDuplicate)) &&\n'
       '        s1M105AfterDuplicate.v2DrawCallsReturned==\n'
       '        s1M105AfterHost.v2DrawCallsReturned &&\n'
       '        s1M105AfterDuplicate.v2DrawD3DOk==\n'
       '        s1M105AfterHost.v2DrawD3DOk,\n'
       '        "replayed duplicate stale original lease falsely counted as DXVK draw");\n'
       '     std::puts("'+LABEL+' calls=2 d3dok=2 last_original_uid=505"\n'
       '               " host_accepted=1 actual_full_raster_parity=1 game=0");')
    src=once(src,anchor,injected)
    for marker in (LABEL,"s1M105ReadActualDraw",
                   "s1M105AfterDirect.v2DrawD3DOk==1",
                   "s1M105AfterHost.v2DrawD3DOk==2",
                   "s1M105AfterDuplicate.v2DrawCallsReturned=="):
        if marker not in src:raise ValueError("missing real DXVK Draw raster evidence "+marker)
    return src

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--original",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args(argv)
    original=a.original.read_bytes().replace(b"\r\n",b"\n")
    if gitblob(original)!=FIXTURE_BLOB or a.output.exists():
        raise ValueError("canonical original DXVK261 real S3 raster source or target drift")
    a.output.write_text(patch(original.decode("utf-8")),encoding="utf-8")
    print("S1_M105_REAL_ORIGINAL_S3_HOST_DXVK261_DRAW_RESULT_RASTER_FIXTURE_STAGED_PASS")

if __name__=="__main__":
    main()

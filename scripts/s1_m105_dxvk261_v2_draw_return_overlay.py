#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Add an OPT-IN LOCAL receiver-internal same-thread Draw RESULT probe to
already staged official261 M103 source. Source-modifies disposable DXVK tree
only, fails closed on unrelated receiver changes or unknown official261.
"""
import argparse
import hashlib
import json
from pathlib import Path

RECEIVER_BLOB="df6e192533da2c312fc5c3e77afb6a24cc9b22b2"
RECEIPT="s1_m105_dxvk_v2_draw_return_receipt.h"
ABI="ldb.s1.m105.real-official261-v2-draw-return-source.v1"
OFFICIAL="2b1a284f8453baa2bd193709b67e5183074c74ba"

def gitblob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def sha(data):
    return hashlib.sha256(data).hexdigest()
def once(text,old,new,tag):
    if text.count(old)!=1:
        raise ValueError("source exact S1 DXVK real Draw receipt drift: "+tag)
    return text.replace(old,new,1)

def patch(src):
    if ("LdbDxvkM105ReadThreadDrawResultV1" in src or
        's1_m105_dxvk_v2_draw_return_receipt.h' in src):
        raise ValueError("source exact S1 DXVK receipt double-instrumentation")
    src=once(src,'#include "m105_dxvk_uid_v2.h"',
                 '#include "m105_dxvk_uid_v2.h"\n'
                 '#include "s1_m105_dxvk_v2_draw_return_receipt.h"',
                 "original M105 UID include")
    src=once(src,'using namespace ldb_s1m103;\nstruct Pinned {',
                 'using namespace ldb_s1m103;\n'
                 'thread_local ldb_s1_m105_draw_return::ThreadCounter '
                 's1M105DrawReturnedOnCurrentThread{};\n'
                 'struct Pinned {',"original anonymous namespace")
    draw=('        hr=device->DrawIndexedPrimitive(D3DPRIMITIVETYPE(d.primitiveType),\n'
          '                 d.baseVertex,d.minVertex,d.numVertices,\n'
          '                 d.startIndex,d.primitiveCount);break;')
    draw_new=(
          '        hr=device->DrawIndexedPrimitive(D3DPRIMITIVETYPE(d.primitiveType),\n'
          '                 d.baseVertex,d.minVertex,d.numVertices,\n'
          '                 d.startIndex,d.primitiveCount);\n'
          '        // Precisely the returning real DXVK261 D3D9 draw call.\n'
          '        // V1 diagnostic and ordinary D3D9 draw are never counted.\n'
          '        if(requireOriginalUid)\n'
          '          s1M105DrawReturnedOnCurrentThread.onVerifiedDrawReturned(\n'
          '            trusted->firstSequence+i,r.uid,uint32_t(hr),\n'
          '            uint32_t(D3D_OK),uint32_t(D3DERR_DEVICELOST));\n'
          '        break;')
    src=once(src,draw,draw_new,"actual public DXVK DrawIndexedPrimitive return")
    pre=('  if(!ldb_m105uid::valid(provider) ||\n'
         '     negotiatedCaps!=ldb_m105uid::RequiredCapabilities)\n'
         '    return Delivery::PreflightRejectedNoEffects;\n'
         '  return submitImpl(')
    aft=('  if(!ldb_m105uid::valid(provider) ||\n'
         '     negotiatedCaps!=ldb_m105uid::RequiredCapabilities)\n'
         '    return Delivery::PreflightRejectedNoEffects;\n'
         '  // Count valid-original-UID-oracle V2 entry, not completed Draws.\n'
         '  // submitImpl UID/decode/preflight can still reject with zero draw.\n'
         '  s1M105DrawReturnedOnCurrentThread.onRegistryAdmittedV2Submit();\n'
         '  return submitImpl(')
    src=once(src,pre,aft,"original V2 UID registry admission")
    terminal=('  return abi==ldb_m105uid::NativeAbi &&\n'
              '         fingerprint==ldb_m105uid::Fingerprint?&receiver:nullptr;\n'
              '}\n')
    if not src.endswith(terminal):
        raise ValueError("source exact S1 DXVK UID V2 export tail drift")
    src+=(
      '\n// PRIVATE x64 same-thread post-submit RESULT telemetry, NOT a third\n'
      '// receiver ABI and not M100. Original official261 V2 remains intact.\n'
      'extern "C" __declspec(dllexport) bool __cdecl\n'
      'LdbDxvkM105ReadThreadDrawResultV1(\n'
      '    uint32_t abi,uint32_t fingerprint,\n'
      '    ldb_s1_m105_draw_return::Snapshot* result,uint32_t size) {\n'
      '  return s1M105DrawReturnedOnCurrentThread.read(\n'
      '      abi,fingerprint,result,size);\n'
      '}\n')
    if (src.count('s1M105DrawReturnedOnCurrentThread.onRegistryAdmittedV2Submit()')!=1 or
        src.count('s1M105DrawReturnedOnCurrentThread.onVerifiedDrawReturned(')!=1 or
        src.count('LdbDxvkM105ReadThreadDrawResultV1(')!=1 or
        src.count('hr=device->DrawIndexedPrimitive(')!=1 or
        src.count('LdbDxvkM105QueryDirectSpanReceiverV2(')!=1):
        raise ValueError("source exact S1 DXVK counting paths drift")
    return src

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",required=True,type=Path)
    p.add_argument("--module",required=True,type=Path)
    p.add_argument("--m103-manifest",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args(argv)
    manifest=json.loads(args.m103_manifest.read_text("utf-8"))
    if (manifest.get("schema")!="ldb.s1.m103.source-lock.v1" or
        manifest.get("official_dxvk")!=OFFICIAL or
        manifest.get("runtime_default_enabled") is not False or
        manifest.get("m105_private_uid_v2_required") is not True):
        raise ValueError("real official261 M103 overlay manifest missing")
    src=args.module/"m103_dxvk_receiver.cpp"
    header=args.module/RECEIPT
    dest=args.dxvk/"src/d3d9/m103_dxvk_receiver.cpp"
    target=args.dxvk/"src/d3d9"/RECEIPT
    orig=src.read_bytes().replace(b"\r\n",b"\n")
    old=dest.read_bytes().replace(b"\r\n",b"\n")
    if gitblob(orig)!=RECEIVER_BLOB or old!=orig or target.exists():
        raise ValueError("real official261 original M103 source drift/duplicate")
    # M103 staging records the RAW checkout bytes; Git-for-Windows can
    # checkout CRLF. Compare that raw SHA with its authoritative manifest,
    # while the independent Git-blob equality above verifies canonical LF.
    if sha(dest.read_bytes())!=manifest["files"]["m103_dxvk_receiver.cpp"]:
        raise ValueError("M103 raw overlay staged hash changed")
    meson=(args.dxvk/"src/d3d9/meson.build").read_text("utf-8")
    if meson.count("'m103_dxvk_receiver.cpp'")!=1:
        raise ValueError("actual DXVK Meson receiver TU not included")
    raw_header=header.read_bytes().replace(b"\r\n",b"\n")
    patch_bytes=patch(orig.decode("utf-8")).encode("utf-8")
    if args.out.exists():
        raise ValueError("refuse overwriting previous S1 DXVK receipt")
    # Fail all source contracts before mutating the disposable DXVK tree.
    target.write_bytes(raw_header)
    dest.write_bytes(patch_bytes)
    args.out.write_text(json.dumps({
      "schema":ABI,
      "official_dxvk261":OFFICIAL,
      "original_m103_git_blob":RECEIVER_BLOB,
      "original_m103_sha256":sha(orig),
      "real_patched_m103_sha256":sha(patch_bytes),
      "new_local_header_sha256":sha(raw_header),
      "original_v2_uid_receiver_abi_unchanged":True,
      "original_m100_unchanged":True,
      "in_process_dxvk_tls_only":True,
      "v1_diagnostic_never_counted":True,
      "ordinary_d3d9_draws_never_counted":True,
      "counts_cpu_d3d9_draw_hr_only":True,
      "gpu_completion_or_compositor_pixels_proven":False,
      "real_game_executed":False,
      "new_ipc_or_com_or_gpu_operations":0,
      "stable_release_modified":False
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("S1_M105_ORIGINAL_UID_V2_OFFICIAL261_DXVK_DRAW_HRESULT_SOURCE_STAGED_PASS"
          " original_v2_abi_unchanged=1 game=0 displayed_pixels=0")

if __name__=="__main__":
    main()

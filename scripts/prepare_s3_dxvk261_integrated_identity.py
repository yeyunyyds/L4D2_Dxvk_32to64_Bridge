#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Last step, AFTER S1 v3/v4/v5+C62+M79 and both S3 V8/V9 overlays.

Produce a single explicit source-locked versioned identity export for M's
real x64 Host, with full exact manifest SHA + upstream + capabilities.
Never reuse old DXVK 3.x versions or only partial probe exports.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
PIN="2b1a284f8453baa2bd193709b67e5183074c74ba"
ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT/"experiments/ipc-3.0/dxvk261/s3_dxvk261_integration_contract.h"
EXPORT="LdbDxvkS3Integrated261IdentityV1"
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--c62",type=Path,required=True)
    p.add_argument("--m79",type=Path,required=True)
    p.add_argument("--v8",type=Path,required=True)
    p.add_argument("--v9",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args();root=a.dxvk.resolve()
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,
                                text=True).strip()
    if rev!=PIN:raise RuntimeError("S3 integration rejects nonofficial 2.6.1")
    c62=json.loads(a.c62.read_text(encoding="utf-8"))
    m79=json.loads(a.m79.read_text(encoding="utf-8"))
    v8=json.loads(a.v8.read_text(encoding="utf-8"))
    v9=json.loads(a.v9.read_text(encoding="utf-8"))
    if (c62.get("upstream")!=PIN or c62.get("abi")!=5 or
        m79.get("upstream")!=PIN or not v8.get("composed_after_attested_s1_c62_m79") or
        v8.get("public_upstream_commit")!=PIN or
        v9.get("upstream_commit")!=PIN or
        v8.get("default_enabled") or v9.get("default_enabled")):
        raise RuntimeError("S3 integration refuses missing or mixed overlay/source manifests")
    cpp=root/"src/d3d9/d3d9_device.cpp"
    dst=root/"src/d3d9"/HEADER.name
    old=cpp.read_text(encoding="utf-8")
    if sha(old.encode())!=v9.get("upstream_overlay_after_sha256"):
        raise RuntimeError("S3 composition original source differs from V9 attested output")
    for required in ("C62ApplyNativeBufferUploads","LdbDxvkS3StagingV261StatsV1",
                     "LdbDxvkS3UPPerDraw261StatsV1"):
        if old.count(required)!=1:
            raise RuntimeError("S3 full module missing upstream receiver/observer "+required)
    if dst.exists() or EXPORT in old:
        raise RuntimeError("S3 composition duplicate identity export refused")
    s1sha=c62["files"]["d3d9_device.cpp"]["after"]
    m79sha=sha(a.m79.read_bytes())
    if len(s1sha)!=64 or len(m79sha)!=64 or not HEADER.exists():
        raise RuntimeError("S3 incomplete C62/M79 source identity")
    const=(
      "static const ldb_s3_integrated261::Identity s3IntegrationBuildIdentity = {\n"
      "  sizeof(ldb_s3_integrated261::Identity),\n"
      "  ldb_s3_integrated261::Schema,\n"
      "  ldb_s3_integrated261::RequiredFeatures,0u,\n"
      f'  "{PIN}",\n'
      f'  "{s1sha}",\n'
      f'  "{m79sha}"\n'
      "};\n"
      "extern \"C\" __declspec(dllexport) uint32_t __cdecl "
      "LdbDxvkS3Integrated261IdentityV1(\n"
      "    ldb_s3_integrated261::Identity* out,uint32_t bytes) {\n"
      "  if(!out || bytes!=sizeof(ldb_s3_integrated261::Identity))return 0u;\n"
      "  *out=s3IntegrationBuildIdentity;\n"
      "  return 1u;\n"
      "}\n"
    )
    updated=old.replace('#include "s3_dxvk261_per_draw_up.h"',
              '#include "s3_dxvk261_per_draw_up.h"\n'
              '#include "s3_dxvk261_integration_contract.h"',1)
    if updated==old:raise RuntimeError("S3 integration identity include anchor drift")
    updated+="\n"+const
    # All original S1 receiver/Draw, S3 V8/V9, and Vulkan fence sources
    # remain untouched; only a read-only trivial export is appended.
    if (updated.count("m_dxvkDevice->waitForFence(")!=old.count("m_dxvkDevice->waitForFence(")
        or updated.count("auto upSlice = AllocUPBuffer(totalUpBufferSize);")!=1):
        raise RuntimeError("S3 integration has changed original source semantics")
    shutil.copyfile(HEADER,dst)
    cpp.write_text(updated,encoding="utf-8",newline="\n")
    manifest={"schema":"ldb.s3.dxvk261.composed.v1","upstream":PIN,
              "identity_export":EXPORT,
              "feature_mask":127,
              "source_c62_device_sha256":s1sha,
              "m79_manifest_sha256":m79sha,
              "last_stage_cpp_sha256":sha(updated.encode()),
              "identity_header_sha256":sha(HEADER.read_bytes()),
              "env":{"LDB_S3_DXVK261_OBSERVER":"0","LDB_S3_DXVK261_UPDRAW":"0"},
              "original_s1_abi_unchanged":True,
              "real_host_integration_approved":False,
              "real_game_measured":None}
    a.manifest.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("S3_DXVK261_S1_C62_M79_V8_V9_INTEGRATED_IDENTITY_PASS")
if __name__=="__main__":main()

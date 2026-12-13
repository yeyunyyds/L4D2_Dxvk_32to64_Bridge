#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 strict old-epoch owner callsite gate on pinned M and S3 source.
Read-only: reports BLOCKED instead of declaring prior CI runtime-ready.
"""
import argparse,hashlib,json,re
from pathlib import Path
M_OWNER="experiments/ipc-3.0/direct-span/m105_original_s3_device_binding.h"
S3_DEVICE="experiments/ipc-3.0/direct-span/m102_verified_device.h"
VERSION="ldb.s4.m105.strict-owner-source.v1"
def inspect(m_owner:bytes,s3_device:bytes):
    text_m=m_owner.decode("utf-8");text_s=s3_device.decode("utf-8")
    match=re.search(r'bool\s+proveOldEpochDrained\s*\([^)]*\)\s*noexcept\s*\{',text_m)
    if not match:
        return ["M original proveOldEpochDrained method absent"]
    # Match this method, not a comment or another reset call elsewhere.
    level=1;start=match.end();end=start
    while level and end<len(text_m):
        if text_m[end]=="{":level+=1
        elif text_m[end]=="}":level-=1
        end+=1
    if level:return ["M original proveOldEpochDrained body truncated"]
    body=text_m[start:end-1]
    faults=[]
    if "resetAfterRetirement(" not in text_s:
        faults.append("S3 strict resetAfterRetirement implementation missing")
    if re.search(r'\bverified_\s*\.\s*reset\s*\(',body):
        faults.append("M original owner still calls generic reset during old epoch teardown")
    if not re.search(r'\bverified_\s*\.\s*resetAfterRetirement\s*\(\s*identity_\s*,\s*next\s*\)',body):
        faults.append("M original owner does not invoke strict resetAfterRetirement(identity_,next)")
    if "binding_.quiescent()" not in body:
        faults.append("M owner lost pre-retirement original binding quiescence check")
    if "retiredEpoch_=true" not in body:
        faults.append("M owner fails to commit retired epoch after strict gate")
    return faults
def audit(m_root,s3_root, m_sha, s3_sha):
    for sha in (m_sha,s3_sha):
        if type(sha)!=str or len(sha)!=40 or set(sha)>set("0123456789abcdef"):
            raise ValueError("full pinned git commit SHA required")
    owner=(m_root/M_OWNER).read_bytes();device=(s3_root/S3_DEVICE).read_bytes()
    faults=inspect(owner,device)
    return {"schema":VERSION,"source_only":True,"m_commit":m_sha,"s3_commit":s3_sha,
       "m_owner_sha256":hashlib.sha256(owner).hexdigest(),
       "s3_device_sha256":hashlib.sha256(device).hexdigest(),
       "result":"SOURCE_READY_FOR_M_REBUILD" if not faults else "BLOCKED_M_IMPORT_REQUIRED",
       "blockers":faults,"original_game_tested":False,"real_reset_runtime_proven":False,
       "m106_approved":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--m-checkout",type=Path,required=True)
    p.add_argument("--s3-checkout",type=Path,required=True)
    p.add_argument("--m-commit",required=True);p.add_argument("--s3-commit",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:r=audit(a.m_checkout,a.s3_checkout,a.m_commit,a.s3_commit)
    except (OSError,ValueError,UnicodeError) as e:
        r={"schema":VERSION,"result":"AUDIT_ERROR","blockers":[str(e)],"m106_approved":False}
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(r["result"]);return 2 if r["result"]=="AUDIT_ERROR" else 0
if __name__=="__main__":raise SystemExit(main())

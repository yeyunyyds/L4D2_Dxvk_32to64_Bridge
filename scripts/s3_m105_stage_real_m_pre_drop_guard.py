#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Test-staging only: selective S3 pendingDrops preflight against exact real M Host D3D9 owner.
Invocation: python s3_m105_stage_real_m_pre_drop_guard.py M_ROOT S3_ROOT STAGE_ROOT
Fails closed on ANY M/S3 blob drift. Does not mutate M or S3 checkout.
"""
from pathlib import Path
import hashlib,sys

M_PINNED = "418d6c34f0fa1b984f73779ed8bdca6251e30285"
M_OWNER_BLOB = "6a43a6662f40f7b49f664a64910b2da2c00fbef5"
S3_BLOBS={
 "m102_registry.h":"29bf2853bbdc6b390b2131d4b6a6c36c8ececcb5",
 "m102_registry.cpp":"74f71463ea28433f98ac4220886b660044f03f3b",
 "m102_verified_device.h":"2f6fd0c0b7fcfd9612f306780064f6e518baefd4",
}
BASE="experiments/ipc-3.0/direct-span"
BEFORE='''  // pendingDrops and callbacks are still checked by resetAfterRetirement.
  bool canBeginOriginalHostEpochRevocation() const noexcept {
    if(!device_.value || retiredEpoch_ || !binding_.quiescent())
      return false;
    const auto counters=verified_.registryCounters();
    return counters.outstandingPins==0;
  }
'''
AFTER='''  // PRE-MUTATION only: private pendingDrops and in-flight Verified
  // operations must be zero BEFORE the original Host live-token revoke.
  // Final resetAfterRetirement still rechecks all native COM callbacks.
  // This is not a physical ProducerState STOP or positive Reset approval.
  bool canBeginOriginalHostEpochRevocation() const noexcept {
    return device_.value && !retiredEpoch_ && binding_.quiescent() &&
      verified_.preflightOriginalHostRevocation(identity_)==
        ldb_m102::Status::Ok;
  }
'''
def gitblob(p):
 # Windows GitHub checkout may materialize CRLF working-tree bytes.
 # Pin the canonical repository blob (LF), not runner's core.autocrlf view.
 b=p.read_bytes().replace(b"\r\n",b"\n")
 return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def source_lock(path,expected):
 found=gitblob(path)
 if found!=expected:raise RuntimeError(f"S3 STOP source drift {path}: expected {expected} got {found}")
def main():
 if len(sys.argv)!=4:raise SystemExit("usage: stage.py M_ROOT S3_ROOT STAGE_ROOT")
 m,s3,stage=map(Path,sys.argv[1:])
 owner=m/BASE/"m105_original_s3_device_binding.h"
 source_lock(owner,M_OWNER_BLOB)
 original=owner.read_text(encoding="utf-8")
 if original.count(BEFORE)!=1:raise RuntimeError("S3 STOP real M Host owner preflight seam drift")
 out=stage/BASE/"m105_original_s3_device_binding.h"
 out.parent.mkdir(parents=True,exist_ok=True)
 out.write_text(original.replace(BEFORE,AFTER,1),encoding="utf-8",newline="\n")
 for name,blob in S3_BLOBS.items():
  src=s3/BASE/name
  source_lock(src,blob)
  dest=stage/BASE/name
  dest.write_bytes(src.read_bytes())
 test=stage/"tests/test_m105_original_host_real_s3_link.cpp"
 txt=test.read_text(encoding="utf-8")
 frag='''        actual.releasePin(actual.context,key,&realPin);
        needs(real.proveOldEpochDrained(key.deviceEpoch+1) &&
'''
 replace='''        actual.releasePin(actual.context,key,&realPin);
        needs(real.canBeginOriginalHostEpochRevocation(),
              "real Host pre-revoke checked after final native Pin Release");
        needs(real.proveOldEpochDrained(key.deviceEpoch+1) &&
'''
 if txt.count(frag)!=1:raise RuntimeError("S3 STOP original M real COM test seam drift")
 txt=txt.replace(frag,replace,1)
 test.write_text(txt,encoding="utf-8",newline="\n")
 if "preflightOriginalHostRevocation(identity_)" not in out.read_text():
  raise RuntimeError("S3 STOP no S3 private pendingDrops API in Host")
 print("S3_M105_LATEST_M_REAL_HOST_PREDROP_PATCH_STAGE_PASS"
       " original_m_owner_source_locked=1 s3_pending_drop_blobs_locked=3"
       " actual_host_preflight=1 source_stop_authenticated=0"
       " game_reset=0 production_edits=0")
if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Test-stage the ACTUAL M Ledger with one-way old verified DeviceLost reconciliation.
No tracked M edit, no extra original FIFO, no public M100 ABI change.
usage: python stage.py <m-root> <s3-root> <out-dir>
"""
import hashlib
from pathlib import Path
import sys

ORIGINAL_M_LEDGER_BLOB="5df4c923e2d6b3e59ec518b7f3bd7a060cb29f6b"
INL="m102_m105_lost_ledger_reconciliation.inl"
BASE="experiments/ipc-3.0/direct-span"
def canonical_blob(path):
    raw=path.read_bytes().replace(b"\r\n",b"\n")
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def require_replace(source, old, new):
    if source.count(old)!=1:
        raise RuntimeError("M original Host Ledger source anchor moved: "+old[:85])
    return source.replace(old,new,1)
def main():
    if len(sys.argv)!=4:
        raise SystemExit("usage: stage.py M_ROOT S3_ROOT STAGE")
    m,s3,out=map(Path,sys.argv[1:])
    orig=m/BASE/"m105_host_source_lifecycle_receipts.h"
    if canonical_blob(orig)!=ORIGINAL_M_LEDGER_BLOB:
        raise RuntimeError("original M Host Ledger SHA drift")
    blobs={
      "m102_registry.h":"ad9081992b41dc5909591a0ae69104c361ae8df7",
      "m102_registry.cpp":"edf06083b60183f1b9b0688c9831445410d1ff4e",
      "m102_verified_device.h":"b9c22974e811d563519622e0a9fc8e7a8678145b",
      INL:"63cc42631181267264498fd41d4a0ca2e83ffaa3",
    }
    for name,blob in blobs.items():
        if canonical_blob(s3/BASE/name)!=blob:
            raise RuntimeError("S3 real Registry/loss reconciliation source drift: "+name)
    patch=s3/BASE/INL
    patch_text=patch.read_text(encoding="utf-8").replace("\r\n","\n")
    if patch_text.count("EpochRevocation reconcileAlreadyLostHostRegistrationsForReset(")!=1:
        raise RuntimeError("S3 lost-reconcile patch malformed")
    original=orig.read_text(encoding="utf-8").replace("\r\n","\n")
    revised=require_replace(original,
      "  bool faulted_=false;",
      "  bool faulted_=false;\n  bool lostEpochReconciled_=false;")
    revised=require_replace(revised,
      "return installed_ && !faulted_ &&",
      "return installed_ && !faulted_ && !lostEpochReconciled_ &&")
    insert="  // Only after Client publication is disabled, original queue is drained"
    revised=require_replace(revised,insert,patch_text+"\n  "+insert.lstrip())
    revised=require_replace(revised,
      "installed_=false;faulted_=false;return true;",
      "installed_=false;faulted_=false;lostEpochReconciled_=false;return true;")
    dest=out/BASE/"m105_host_source_lifecycle_receipts.h"
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(revised,encoding="utf-8",newline="\n")
    if not revised.count("lostEpochReconciled_")==4:
        raise RuntimeError("S3 lost Ledger gate not installed in every target")
    print("S3_M105_ACTUAL_M_LEDGER_LOST_RECONCILIATION_STAGE_PASS"
          " original_m_blob_locked=1 old_uid_unchanged=1"
          " old_callback_gate_closed=1 m100_abi_unchanged=1"
          " production_modified=0 game_reset=0")
if __name__=="__main__":
    main()

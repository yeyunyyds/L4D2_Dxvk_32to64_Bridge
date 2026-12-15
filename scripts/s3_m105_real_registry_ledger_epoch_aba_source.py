#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pin the real M Host Ledger + Client Receipts + actual S3 Registry composite."""
import hashlib
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
SOURCE={
 "experiments/ipc-3.0/direct-span/m105_host_source_lifecycle_receipts.h":"5df4c923e2d6b3e59ec518b7f3bd7a060cb29f6b",
 "experiments/ipc-3.0/direct-span/m105_source_resource_receipts.h":"0fbd65f81b7e232296d50e72c8cba4e3dc41f52d",
 "experiments/ipc-3.0/direct-span/m102_m105_original_host_loan_fence.h":"176374f3d28c1cbffde36ea4b5d091d632b43cf0",
 "experiments/ipc-3.0/direct-span/m102_m105_verified_adapter.h":"6191aac946b32e1373ab39f7301ebf0620ed5146",
 "experiments/ipc-3.0/direct-span/m102_verified_device.h":"1eff9f0b1ea60f26dfd8557aef805d7ab54099e8",
 "experiments/ipc-3.0/direct-span/m102_registry.cpp":"b28e6c0443dbd2af2f6ebf3da824535336d51cff",
 "experiments/ipc-3.0/direct-span/m102_registry.h":"29bf2853bbdc6b390b2131d4b6a6c36c8ececcb5",
}
def blob(data):
 data=data.replace(b"\r\n",b"\n")
 return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def check():
 for path,expected in SOURCE.items():
  actual=blob((BASE/path).read_bytes())
  if actual!=expected:raise RuntimeError(f"M actual source drift: {path}: {actual} != {expected}")
 print("S3_M105_REAL_LEDGER_EPOCH_ABA_SOURCE_LOCK_PASS pinned_actual_M_sources=7")
if __name__=="__main__":check()

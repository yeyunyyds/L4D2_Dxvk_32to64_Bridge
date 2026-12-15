#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Lock the real M105 source used by the cookie/COM/Reset race fixture."""
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BLOBS={
 "experiments/ipc-3.0/direct-span/m102_verified_device.h":"1eff9f0b1ea60f26dfd8557aef805d7ab54099e8",
 "experiments/ipc-3.0/direct-span/m102_registry.cpp":"b28e6c0443dbd2af2f6ebf3da824535336d51cff",
 "experiments/ipc-3.0/direct-span/m102_m105_verified_adapter.h":"6191aac946b32e1373ab39f7301ebf0620ed5146",
}
def git_blob(data):
    data=data.replace(b"\r\n",b"\n")
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def fail_closed():
    for file,expected in BLOBS.items():
        raw=(ROOT/file).read_bytes()
        actual=git_blob(raw)
        if actual!=expected:raise RuntimeError(f"real M source drift {file}: {actual} != {expected}")
    verified=(ROOT/"experiments/ipc-3.0/direct-span/m102_verified_device.h").read_text()
    adapter=(ROOT/"experiments/ipc-3.0/direct-span/m102_m105_verified_adapter.h").read_text()
    assert "return registry_.preflightHostEpochRevocation(expectedOld.deviceEpoch);" in verified
    assert "std::lock_guard<std::mutex> lock(mutex_);" in verified
    assert "++b->releasingPins;" in adapter and "--b->releasingPins;" in adapter
    assert "return inFlight.empty() && releasingPins==0;" in adapter
    assert "owned.reset();" in adapter and "b->inFlight.erase(it);" in adapter
    assert "resetAfterRetirement" in verified
    assert git_blob((ROOT/"experiments/ipc-3.0/direct-span/m102_registry.cpp").read_bytes())==BLOBS["experiments/ipc-3.0/direct-span/m102_registry.cpp"]
    print("S3_M105_ACTUAL_M_COOKIE_RELEASE_SOURCE_LOCK_PASS"
          " actual_m_sources=3 cookies=1 native_com=1"
          " source_pinned=1 original_game=0")
if __name__=="__main__":fail_closed()

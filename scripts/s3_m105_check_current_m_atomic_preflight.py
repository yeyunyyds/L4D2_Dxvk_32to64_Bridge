#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 source-only fail-closed guard for M's exact read-only Host preflight."""
from pathlib import Path
import sys

def validate(source: str) -> None:
    beg="  Status preflightOriginalHostRevocation("
    end="  void deviceLost() noexcept {"
    if source.count(beg)!=1 or source.count(end)!=1:
        raise ValueError("original M S3 Host preflight missing or ambiguous")
    section=source.split(beg,1)[1].split(end,1)[0]
    expected=[
        "std::lock_guard<std::mutex> lock(mutex_);",
        "if(closed_)return Status::Closed;",
        "if(resetting_||activeOperations_)return Status::Busy;",
        "if(!sameHostDevice(key_,expectedOld))return Status::Refusal;",
        "return registry_.preflightHostEpochRevocation(expectedOld.deviceEpoch);",
    ]
    pos=-1
    for fragment in expected:
        found=section.find(fragment,pos+1)
        if found<0 or section.count(fragment)!=1:
            raise ValueError("atomic original M preflight source drift: "+fragment)
        pos=found
    # An intervening scope close is the specific prior split-observation bug.
    between=section[section.index(expected[0]):section.index(expected[-1])]
    if "}" in between or "unlock()" in between:
        raise ValueError("wrapper mutex dropped before inner Registry preflight")
    if any(s in section for s in ("receiveOriginalResetDrain(", "S_OK", "ACK")):
        raise ValueError("non-mutating preflight mixed with Reset authority")

def main() -> None:
    path=Path(__file__).resolve().parents[1]/"experiments/ipc-3.0/direct-span/m102_verified_device.h"
    source=path.read_text("utf-8")
    validate(source)
    # Adversarial source mutants exercise the exact gap and skipped guards.
    needles=[
        "std::lock_guard<std::mutex> lock(mutex_);",
        "if(closed_)return Status::Closed;",
        "if(resetting_||activeOperations_)return Status::Busy;",
        "if(!sameHostDevice(key_,expectedOld))return Status::Refusal;",
        "return registry_.preflightHostEpochRevocation(expectedOld.deviceEpoch);",
    ]
    for token in needles:
        mutant=source.replace(token,token+"\n    }",1)
        try: validate(mutant)
        except ValueError: pass
        else: raise AssertionError("preflight source mutant passed "+token)
    print("S3_M105_CURRENT_M_ATOMIC_PREFLIGHT_SOURCE_PASS"
          " actual_m_header=1 read_only=1 split_lock_gap=closed"
          " adversarial_mutants=5 player_game=0")

if __name__=="__main__": main()

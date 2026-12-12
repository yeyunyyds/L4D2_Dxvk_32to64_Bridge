#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M88: execute genuine unchanged M85 triple paired receiver test and
fail if even ONE hot M74 Draw diagnostic entered the real game Host log.
Actual game FPS improvement must be measured separately on the user's PC.
"""
from pathlib import Path
import argparse,sys
import run_m85_paired_typed_s3 as prior

def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument("--out",type=Path,required=True)
    known,_=parser.parse_known_args()
    output=known.out.resolve()
    # Original source of truth retains full real processes, pixel/Reset/UID
    # gates for A, C-v4 and C-shader-v5.
    prior.main()
    checked=0
    for mode in prior.MODES:
        root=output/mode
        matches=[f for f in root.rglob("bridge-host-x64.log") if f.is_file()]
        prior.need(len(matches)==1,
                   "M88 missing exactly one original actual Host log "+mode)
        original=matches[0].read_text(encoding="utf-8",errors="replace")
        prior.need("M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
                       not in original and
                   "M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
                       not in original,
                   "M88 C receiver still generates a synchronous M74 log per Draw")
        prior.need("M85_NATIVE_RECEIVER_ROUTE_SESSION" in original and
                   "M75_ROUTE_SESSION" in original,
                   "M88 inadvertently removed bounded native execution proof")
        checked+=1
    print("M88_THREE_GENUINE_HOST_LOGS_ZERO_M74_PER_DRAW_AND_M85_TYPED_RECEIPTS_PASS",
          checked,flush=True)
if __name__=="__main__":
    try:main()
    except (ValueError,OSError) as e:
        print("M88 real paired receipt error:",e,file=sys.stderr)
        raise SystemExit(1)

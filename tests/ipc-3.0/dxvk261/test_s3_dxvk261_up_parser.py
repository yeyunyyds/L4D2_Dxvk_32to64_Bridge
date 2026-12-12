#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Strict original DXVK261 SWVP UP read-only synthetic receipt negatives."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"scripts"))
from run_s3_dxvk261_per_draw_up import parse_up
def make(enabled,swvp,**changes):
    data={
        "enabled":int(enabled),"swvp":int(swvp),
        "up_draws":int(enabled and swvp),
        "up_bytes":60 if enabled and swvp else 0,
        "vb_bytes":60 if enabled and swvp else 0,
        "ib_bytes":0,
        "swvp_up_draws":int(enabled and swvp),
        "vb_up_draws":int(enabled and swvp),
        "ib_up_draws":0,
    }
    data.update(changes)
    return "S3_REAL_DXVK261_UP_PER_DRAW_RECEIPT "+" ".join(
        f"{k}={v}" for k,v in data.items())+"\n"
def reject(fn):
    try:fn()
    except RuntimeError:return
    raise AssertionError("S3 DXVK261 invalid UP receipt unexpectedly accepted")
def main():
    sw=make(True,True)
    hw=make(True,False)
    off=make(False,True)
    assert parse_up(sw,True,True)["up_bytes"]==60
    assert parse_up(hw,True,False)["up_draws"]==0
    assert parse_up(off,False,True)["up_bytes"]==0
    reject(lambda:parse_up("",True,True))
    reject(lambda:parse_up(sw+sw,True,True))
    reject(lambda:parse_up(sw,False,True))
    reject(lambda:parse_up(sw,True,False))
    reject(lambda:parse_up(sw.replace("up_draws=1","up_draws=2"),True,True))
    reject(lambda:parse_up(sw.replace("up_bytes=60","up_bytes=120"),True,True))
    reject(lambda:parse_up(sw.replace("vb_bytes=60","vb_bytes=30"),True,True))
    reject(lambda:parse_up(sw.replace("swvp_up_draws=1","swvp_up_draws=0"),True,True))
    reject(lambda:parse_up(sw.replace("vb_up_draws=1","vb_up_draws=0"),True,True))
    reject(lambda:parse_up(sw.replace("ib_bytes=0","ib_bytes=12"),True,True))
    reject(lambda:parse_up(sw.replace("up_draws=1","unknown=1"),True,True))
    print("S3_DXVK261_SWVP_UP_DRAW_RECEIPT_NEGATIVE_CONTRACT_PASS")
if __name__=="__main__":main()

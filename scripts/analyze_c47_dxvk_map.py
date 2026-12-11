#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Identify the closest MSVC linker-map symbol for a DXVK x64 call-site RVA.
This is a diagnostic only; a closest public symbol does NOT prove instruction ownership.
"""
import argparse
import re
from pathlib import Path

def find(map_text, rva):
    m=re.search(r"Preferred load address is\s+([0-9A-Fa-f]+)",map_text,re.I)
    if not m:raise ValueError("MSVC preferred load address missing")
    base=int(m.group(1),16)
    symbols=[]
    for line in map_text.splitlines():
        q=re.match(r"^\s*([0-9A-Fa-f]{4}):([0-9A-Fa-f]{8,16})\s+(\S+)\s+([0-9A-Fa-f]{8,16})(?:\s|$)",line)
        if q:
            va=int(q.group(4),16)
            if va>=base:
                symbols.append((va-base,q.group(3),q.group(1)+":"+q.group(2)))
    symbols.sort()
    before=[x for x in symbols if x[0]<=rva][-12:]
    after=[x for x in symbols if x[0]>rva][:5]
    return base,before,after

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("map",type=Path)
    parser.add_argument("--rva",default="0x1E3FAE",type=lambda s:int(s,0))
    args=parser.parse_args()
    base,before,after=find(args.map.read_text(encoding="utf-8",errors="replace"),args.rva)
    print("C47_MAP_BASE",hex(base),"TARGET_RVA",hex(args.rva))
    for offset,name,segment in before:
        print("C47_MAP_BEFORE",hex(offset),hex(args.rva-offset),segment,name)
    for offset,name,segment in after:
        print("C47_MAP_AFTER",hex(offset),hex(offset-args.rva),segment,name)
    if not before:raise SystemExit("C47 map had no preceding symbol at target")
    print("C47_LINKER_SYMBOL_MAP_READ_PASS")

if __name__=="__main__":
    main()

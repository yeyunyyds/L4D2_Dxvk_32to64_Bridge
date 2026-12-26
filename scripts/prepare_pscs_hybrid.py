#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
from extract_pscs_production_pool import main as extract, ROOT, OUT
import hashlib
import json

def main():
    extract()
    src=ROOT/"experiments/ipc-3.0/fixed_stream.h"
    text=src.read_text(encoding="utf-8")
    old='#include "../ipc-v2/transport.h"'
    if text.count(old)!=1:raise RuntimeError("fixed include seam")
    p=OUT/"pscs_fixed_stream.h"
    p.write_text(text.replace(old,'#include "ipc_v2/transport.h"'),encoding="utf-8")
    receipt={x.relative_to(ROOT).as_posix():hashlib.sha256(x.read_bytes()).hexdigest()
             for x in (src,p,ROOT/"tests/ipc-3.0/hybrid_stream.cpp",OUT.parent/"source-manifest.json")}
    (OUT.parent/"hybrid-source-manifest.json").write_text(json.dumps(receipt,indent=2)+"\n")
if __name__=="__main__":main()

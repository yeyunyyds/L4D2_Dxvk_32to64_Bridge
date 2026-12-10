#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reuse previously passing Full IPC extraction, changing only fixture dispatch."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/ipc-full-native"
BASE="70bb218ddc62d4ec70d26ee6470884627195e7a5"
def main():
    subprocess.run(["git","diff","--exit-code",BASE,"HEAD","--","VERSION","patches/l4d2-bridge.patch"],cwd=ROOT,check=True)
    subprocess.run([sys.executable,str(ROOT/"scripts/generate_ipc_full_test.py")],cwd=ROOT,check=True)
    p=OUT/"ipc_transport.cpp"
    code=p.read_text(encoding="utf-8")
    old='#include "full_bridge_cases.cpp"'
    if code.count(old)!=1:raise RuntimeError("fixture dispatch seam changed")
    p.write_text(code.replace(old,'#include "matched_commands.h"'),encoding="utf-8")
    shutil.copy2(ROOT/"tests/ipc-3.0/matched_commands.h",OUT/"matched_commands.h")
    fixed=(ROOT/"experiments/ipc-3.0/fixed_stream.h").read_text(encoding="utf-8")
    if fixed.count('#include "../ipc-v2/transport.h"')!=1:raise RuntimeError("fixed include seam")
    fixed=fixed.replace('#include "../ipc-v2/transport.h"','#include "ipc_v2/transport.h"')
    # Disambiguate Bridge's Result in the combined fixture TU.
    fixed=re.sub(r'\bResult\b','ldb_ipc_v2::Result',fixed)
    (OUT/"pscs_fixed_stream.h").write_text(fixed,encoding="utf-8")
    manifest={name:hashlib.sha256((OUT/name).read_bytes()).hexdigest()for name in
        ("ipc_transport.cpp","matched_commands.h","pscs_fixed_stream.h","full-source-manifest.json")}
    (OUT/"matched-source-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Allow C16 in the isolated benchmark fixture; production gear remains unchanged."""
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
subprocess.run([sys.executable,str(ROOT/"scripts/prepare_pscs_native_hotpath.py"),"matched"],
               cwd=ROOT,check=True)
p=ROOT/"work/ipc-full-native/matched_commands.h"
s=p.read_text(encoding="utf-8")
old='(b==1||b==8||b==32),"limits"'
new='(b==1||b==8||b==16||b==32),"limits"'
if s.count(old)!=1:raise RuntimeError("matched gear limiter seam changed")
p.write_text(s.replace(old,new),encoding="utf-8")
print("PSCS_GEAR_C16_FIXTURE_ENABLED",flush=True)

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import hashlib
import json
import shutil
import subprocess
from extract_pscs_production_pool import main as extract, ROOT, OUT, BASE, PATCH

if __name__=="__main__":
    extract()
    subprocess.run(["git","diff","--exit-code",BASE,"HEAD","--",PATCH,"VERSION"],cwd=ROOT,check=True)
    source=ROOT/".deps/dxvk-remix/bridge/src/util/util_commands.h"
    if not source.is_file():raise RuntimeError("run scripts/prepare_bridge.py first")
    shutil.copy2(source,OUT/"util_commands.h")
    shutil.copytree(ROOT/"experiments/ipc-3.0/core",OUT/"pscs-core",dirs_exist_ok=True)
    receipt={p.relative_to(OUT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
      for p in sorted(OUT.rglob("*.h"))}
    (OUT.parent/"render-source-manifest.json").write_text(json.dumps(receipt,indent=2)+"\n")

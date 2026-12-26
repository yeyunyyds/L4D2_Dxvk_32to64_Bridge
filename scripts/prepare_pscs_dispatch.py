#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import hashlib
import json
import shutil
from extract_pscs_production_pool import main as extract, ROOT, OUT
if __name__=="__main__":
    extract()
    target=OUT/"pscs-core"
    shutil.copytree(ROOT/"experiments/ipc-3.0/core",target,dirs_exist_ok=True)
    manifest={p.relative_to(OUT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(target.glob("*.h"))}
    (OUT.parent/"dispatch-source-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")

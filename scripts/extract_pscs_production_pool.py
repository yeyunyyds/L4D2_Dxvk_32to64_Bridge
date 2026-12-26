#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Extract unchanged new-file hunks from the frozen production patch."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = "70bb218ddc62d4ec70d26ee6470884627195e7a5"
PATCH = "patches/l4d2-bridge.patch"
OUT = ROOT / "work/pscs-upload/include"
FILES = ("ipc_v2/platform.h", "ipc_v2/transport.h", "ipc_v2/ipc_v2_build.h", "ipc_full/upload_pool.h")

def main():
    frozen = subprocess.check_output(["git", "show", BASE + ":" + PATCH], cwd=ROOT)
    current = subprocess.check_output(["git", "show", "HEAD:" + PATCH], cwd=ROOT)
    if frozen != current:
        raise RuntimeError("production patch differs from frozen baseline")
    lines = frozen.decode("utf-8").splitlines()
    manifest = dict(baseline=BASE, patch_sha256=hashlib.sha256(frozen).hexdigest(), files={})
    for name in FILES:
        path = "bridge/src/util/" + name
        start = lines.index(f"diff --git a/{path} b/{path}")
        end = next((i for i in range(start+1, len(lines)) if lines[i].startswith("diff --git ")), len(lines))
        section = lines[start:end]
        if "--- /dev/null" not in section:
            raise RuntimeError(f"not a new file: {name}")
        hunk = next(i for i, line in enumerate(section) if line.startswith("@@ "))
        match = re.fullmatch(r"@@ -0,0 \+1,(\d+) @@", section[hunk])
        payload = section[hunk+1:]
        if not match or len(payload) != int(match[1]) or any(not line.startswith("+") for line in payload):
            raise RuntimeError(f"unexpected hunk: {name}")
        data = ("\n".join(line[1:] for line in payload) + "\n").encode()
        dest = OUT / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        # Verify Git blob prefix from the patch itself.
        expected = next(line for line in section if line.startswith("index ")).split()[1].split("..")[1]
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if not blob.startswith(expected):
            raise RuntimeError(f"blob identity mismatch: {name}")
        manifest["files"][name] = dict(sha256=hashlib.sha256(data).hexdigest(), git_blob=blob)
    (OUT.parent / "source-manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
if __name__ == "__main__":
    main()

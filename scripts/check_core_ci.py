# SPDX-License-Identifier: MIT
"""Pre-push sanity check for the experimental parallel CI; no network required."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
base = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
core = (ROOT / ".github/workflows/core-optimization.yml").read_text(encoding="utf-8")

def job(text, name):
    pattern = rf"(?m)^  {re.escape(name)}:\s*\n(.*?)(?=^  [\w-]+:\s*$|\Z)"
    match = re.search(pattern, text, re.S | re.M)
    if not match:
        raise AssertionError("missing job: " + name)
    return match.group(1)

def named_steps(text):
    pattern = r"(?m)^      - name: ([^\n]+)\n(.*?)(?=^      - (?:name|uses):|\Z)"
    return [(n, b.rstrip()) for n, b in re.findall(pattern, text, re.S | re.M)]

setup = {"Read project version", "Install build tools", "Download pinned upstream DXVK", "Prepare pinned Bridge sources"}
source = {n: b for n, b in named_steps(job(base, "windows-build")) if n not in setup}
jobs = ("build-candidate", "correctness", "ipc", "resources", "compatibility")
actual = {}
for j in jobs:
    for n, b in named_steps(job(core, j)):
        if n in setup:
            continue
        assert n not in actual, f"duplicate check: {n}"
        actual[n] = b
assert actual == source, "parallel CI is missing, duplicating or changing original build/test steps"
build = job(core, "build-candidate")
assert build.index("Build optional L4N") < build.index("native HUD loader contract")
assert build.index("Build x86 client") < build.index("Load the official x86 DXVK")
assert build.index("Build x86 client") < build.index("Package experimental PageBlock")
assert all(j in job(core, "full-gate") for j in ("preflight", *jobs))
assert "candidate-l4d2-bridge-patch-" in build
assert "codex/ldb-v1.4.0-core-optimization" not in base
assert "codex/ldb-v1.4.0-core-optimization" in core
subprocess.run(["git", "apply", "--numstat", str(ROOT / "patches/l4d2-bridge.patch")],
               cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
print(f"PRECHECK PASS: {len(source)} build/test steps, independent dependency groups, patch syntax")

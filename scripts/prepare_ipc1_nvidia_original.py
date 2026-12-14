# SPDX-License-Identifier: MIT
"""Prepare isolated IPC1 from exact NVIDIA upstream, with LDB non-IPC adaptation.

Never copies any PR #6 or later transport code. Strictly checks ORIGINAL
upstream Git blobs both before and AFTER LDB adaptation.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
REMOTE = "https://github.com/NVIDIAGameWorks/dxvk-remix.git"
BASE = "939bf4f102d5339fca0360f2f55a7267a64e2091"
PINNED = {
 "util_ipcchannel.h": "462334e4ff77762bab0aaf8c5841a3191bae3821",
 "util_atomiccircularqueue.h": "4be48dacb9e519919f7fe823e411584b656c52b5",
 "util_blockingcircularqueue.h": "3ed228a9889d109c7d867830406cfdc79ed0c542",
 "util_circularqueue.h": "e4a513ffb4c15e75cddcbeddaa5c3375474205c6",
 "util_circularbuffer.h": "79310b6cf624e11fb6974999622a545280fe2dd4",
 "util_bridgecommand.cpp": "a3bed63a88cbff78b5db8b7213b4373ea50bc8ec",
 "util_bridgecommand.h": "a555f8cbb84d5b02e4c93b05b63ca6c50cd92f38",
}
# git apply excludes exactly seven transport files, preserving LDB's
# other build/game fixes. Nothing from PR6 or another fork is introduced.
FILES = tuple("bridge/src/util/" + x for x in PINNED)
PATCH = ROOT / "patches/l4d2-bridge.patch"

def checked(*args: str, cwd: Path, capture: bool=False) -> str:
 p = subprocess.run(args, cwd=cwd, check=True, text=True,
                    stdout=subprocess.PIPE if capture else None)
 return p.stdout.strip() if capture else ""

def assert_bytes(source: Path) -> None:
 for name, expected in PINNED.items():
  path = source/"bridge/src/util"/name
  if not path.is_file():
   raise RuntimeError("Missing original NVIDIA IPC file " + str(path))
  actual = checked("git", "hash-object", str(path), cwd=source, capture=True)
  if actual != expected:
   raise RuntimeError(f"IPC1 source drift: {name}: {actual} != {expected}")

def prepare(source: Path, *, fetch: bool=True) -> dict:
 source = source.resolve()
 if not source.exists():
  source.parent.mkdir(parents=True, exist_ok=True)
  checked("git", "init", str(source), cwd=ROOT)
  checked("git", "config", "core.autocrlf", "false", cwd=source)
  checked("git", "remote", "add", "origin", REMOTE, cwd=source)
  checked("git", "fetch", "--depth=1", "origin", UPSTREAM, cwd=source)
  checked("git", "checkout", "--detach", "FETCH_HEAD", cwd=source)
 if checked("git", "rev-parse", "HEAD", cwd=source, capture=True) != UPSTREAM:
  raise RuntimeError("IPC1 requires exact NVIDIA 9aa74f8 upstream")
 assert_bytes(source)
 excludes = ["--exclude="+name for name in FILES]
 # Ensure this is an unpatched upstream source OR already this exact
 # adaptation, never rebase an unrelated modified worktree.
 clean = not checked("git", "status", "--porcelain", cwd=source, capture=True)
 if clean:
  checked("git", "apply", "--check", *excludes, str(PATCH), cwd=source)
  checked("git", "apply", *excludes, str(PATCH), cwd=source)
 else:
  checked("git", "apply", "--reverse", "--check", *excludes,
          str(PATCH), cwd=source)
 assert_bytes(source)
 # First phase deliberately does not create a player build or modify any
 # original transport algorithm; record ALL changed LDB overlay inputs.
 modified = checked("git", "diff", "--name-only", "--", cwd=source, capture=True).splitlines()
 added = checked("git", "ls-files", "--others", "--exclude-standard", cwd=source, capture=True).splitlines()
 if any(x in FILES for x in modified+added):
  raise RuntimeError("IPC1 transport source was touched by LDB adaptation")
 receipt = {
  "experiment":"IPC1-pristine-NVIDIA", "source_commit":UPSTREAM,
  "ldb_base":BASE,
  "patch_sha256":hashlib.sha256(PATCH.read_bytes()).hexdigest(),
  "ipc_blobs":PINNED,
  "ldb_modified_files":sorted(modified),
  "ldb_new_files":sorted(added),
  "ldb_modified_count":len(modified),
  "ldb_new_count":len(added),
  "applied_patch":"LDB non-transport hunks only, exact seven transport paths excluded",
  "runtime_correctness_verified":False,
  "game_approved":False,
 }
 path = ROOT/"work/ipc1-s2-source-receipt.json"
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print("IPC1_S2_PINNED_UPSTREAM_TRANSPORT_PASS",len(PINNED),
       "sha=",UPSTREAM,"receipt=",path,flush=True)
 return receipt

if __name__=="__main__":
 a=argparse.ArgumentParser()
 a.add_argument("--source",type=Path,default=ROOT/".deps/ipc1-nvidia-original")
 args=a.parse_args()
 prepare(args.source)

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 C72: real x86 Client -> x64 Host -> modified DXVK v5 Reset/pixel parity.

No C66/C68/M71 timing or preflight claim is borrowed from the C64 runner.
Only the actual C72-exclusive Host mode may produce S2 fusion receipts.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

PIXEL = re.compile(
    r"C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=(\d+) "
    r"indexed=([01]) uploads=(\d+) colored=(\d+) hash=([0-9a-f]{16})"
)
SUMMARY = re.compile(
    r"C72_S2_REAL_HOST_FUSION_SUMMARY original_writes=(\d+) "
    r"actual_writes=(\d+) original_bytes=(\d+) actual_bytes=(\d+) "
    r"merged_batches=(\d+) fallback_batches=(\d+)"
)
MODES = ("ordinary-host", "upload-v5", "adjacent-v5")
PRE = "C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS"
POST = "C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS"


def read_logs(root):
    result = {}
    for file in root.rglob("*"):
        if file.is_file() and file.suffix.lower() in (".log", ".txt"):
            if file.stat().st_size < 10 * 1024 * 1024:
                result[str(file.relative_to(root)).replace("\\", "/")] = (
                    file.read_text(encoding="utf-8", errors="replace")
                )
    return result


def real_mode(files, dest, mode):
    enabled = mode != "ordinary-host"
    fusion = mode == "adjacent-v5"
    root = dest / mode / "game"
    bindir = root / "bin"
    hostdir = bindir / ".l4d2bridge"
    hostdir.mkdir(parents=True, exist_ok=True)
    copied = (
        ("client", bindir / "c64_game_client32.exe"),
        ("bridge", bindir / "dxvk_d3d9.dll"),
        ("host", hostdir / "L4D2Bridge64.exe"),
        ("dxvk", hostdir / "d3d9vk_x64.dll"),
        ("config", hostdir / "bridge.conf"),
    )
    for key, destination in copied:
        shutil.copy2(files[key], destination)
    env = dict(
        os.environ,
        LDB_C51_DXVK_RESOURCES="0",
        LDB_C63_BUFFER_UPLOAD_V5="1" if enabled else "0",
        LDB_C63_HOST_PROOF="1",
        LDB_C66_MERGE_UPLOAD_V5="0",
        LDB_C68_INPLACE_UPLOAD_V5="0",
        LDB_C72_ADJACENT_FUSE_V5="1" if fusion else "0",
    )
    proc = subprocess.run(
        [str(bindir / "c64_game_client32.exe"),
         str(bindir / "dxvk_d3d9.dll")],
        cwd=bindir, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, timeout=90, check=False,
    )
    if proc.returncode:
        raise RuntimeError(f"{mode}: real x86 Bridge Client failed "
                           f"{proc.returncode}: {proc.stdout[-3000:]}")
    cycles = {}
    for raw_cycle, indexed, uploads, colored, hash_value in PIXEL.findall(
        proc.stdout
    ):
        cycle = int(raw_cycle)
        if cycle in cycles or int(indexed) != (cycle & 1) or (
            int(uploads), int(colored)
        ) != (19, 4753):
            raise RuntimeError(f"{mode}: incorrect C64 cycle {cycle}")
        cycles[cycle] = hash_value
    if set(cycles) != set(range(8)):
        raise RuntimeError(f"{mode}: missing real Reset-spanning readbacks")
    if ("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS"
        not in proc.stdout or
        "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS"
        not in proc.stdout):
        raise RuntimeError(f"{mode}: real D3D9 Reset/recreate missing")
    logs = read_logs(root)
    host_logs = [body for path, body in logs.items()
                 if path.lower().endswith("/bridge-host-x64.log")]
    session_logs = [body for path, body in logs.items()
                    if path.lower().endswith("/session-info.txt")]
    if len(host_logs) != 1 or len(session_logs) != 1 or (
        "role=host-x64 " not in session_logs[0] or
        "bits=64" not in session_logs[0]
    ):
        raise RuntimeError(f"{mode}: no unique authentic x64 Host")
    host = host_logs[0]
    if ("Non-RTX standard d3d9vk_x64.dll loaded" not in host or
        "L4D2 backend:" not in host):
        raise RuntimeError(f"{mode}: customized DXVK x64 not loaded")
    if ((PRE in host) != enabled or (POST in host) != enabled):
        raise RuntimeError(f"{mode}: wrong actual v5 pre/post-Reset proof")
    aggregate = re.search(
        r"C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=(\d+) "
        r"updates=(\d+) bytes=(\d+) multi=(\d+) singleton=(\d+) "
        r"max_batch=(\d+)", host
    )
    if enabled and (not aggregate or
        int(aggregate.group(2)) != 152 or
        int(aggregate.group(3)) != 736 or
        int(aggregate.group(4)) < 1):
        raise RuntimeError(f"{mode}: missing actual v5 152-logical-update Host aggregate")
    if not enabled and aggregate:
        raise RuntimeError("ordinary replay unexpectedly used v5 Host")
    match = SUMMARY.search(host)
    pre = "C72_S2_REAL_HOST_PRE_RESET_ADJACENT_V5_PASS" in host
    post = "C72_S2_REAL_HOST_POST_RESET_ADJACENT_V5_PASS" in host
    record = {
        "mode": mode, "hashes": cycles, "host_verified": True,
        "c72_pre_reset": pre, "c72_post_reset": post,
    }
    if fusion:
        if not (match and pre and post):
            raise RuntimeError("C72 required actual pre/post Reset Host fusion receipts")
        orig, actual, source_bytes, actual_bytes, merged, fallback = (
            int(x) for x in match.groups()
        )
        if (orig != 152 or source_bytes != 736 or
            actual_bytes != source_bytes or actual >= orig or
            merged < 2):
            raise RuntimeError(
                "C72 actual v5 physical write reduction or byte preservation absent "
                f"{match.groups()}"
            )
        record.update(original_writes=orig, actual_writes=actual,
                      original_bytes=source_bytes, actual_bytes=actual_bytes,
                      merged_batches=merged, fallback_batches=fallback)
    elif match or pre or post:
        raise RuntimeError(f"{mode}: C72 executed without explicit opt-in")
    print("C72_S2_VERIFIED_REAL_PROCESS_MODE", mode,
          "frames=8", "pre=", pre, "post=", post, flush=True)
    if fusion:
        print("C72_S2_REAL_HOST_WRITES", record["original_writes"],
              "->", record["actual_writes"], flush=True)
    return record


def main():
    parser = argparse.ArgumentParser()
    for key in ("client", "bridge", "host", "dxvk", "config", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    files = {key: getattr(args, key).resolve()
             for key in ("client", "bridge", "host", "dxvk", "config")}
    if not all(path.is_file() for path in files.values()):
        raise RuntimeError("C72 refuses missing real x86/x64 Bridge or DXVK build")
    configured = re.findall(
        r"(?m)^\s*client\.targetProcess\s*=\s*(\S+)\s*$",
        files["config"].read_text(encoding="utf-8")
    )
    if configured != ["c64_game_client32.exe"]:
        raise RuntimeError("C72 Bridge target mismatch; would give false parity")
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    rows = [real_mode(files, output, mode) for mode in MODES]
    expected = rows[0]["hashes"]
    if any(row["hashes"] != expected for row in rows):
        raise RuntimeError("C72 real full-frame hashes differ after Reset")
    (output / "c72-s2-results.json").write_text(
        json.dumps({"modes": rows, "result": "PASS"}, indent=2) + "\n",
        encoding="utf-8",
    )
    print("C72_S2_ACTUAL_X86_X64_DXVK_RESET_PIXEL_AND_WRITE_PARITY_PASS",
          flush=True)


if __name__ == "__main__":
    main()

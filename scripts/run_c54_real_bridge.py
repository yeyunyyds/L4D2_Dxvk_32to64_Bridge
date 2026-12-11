#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C54 synthetic x86 D3D9 API program drives the actual paired Bridge
Client/Host binaries and the exact custom DXVK v3 DLL. No game installation.
Reject any path that renders only through the old Host replay fallback.
"""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path


def read_logs(root):
    files = [
        p for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in (".log", ".txt")
        and p.stat().st_size <= 10*1024*1024
    ]
    logs = {}
    for path in files:
        try:
            logs[str(path.relative_to(root))] = path.read_text(
                encoding="utf-8", errors="replace")
        except (OSError, UnicodeError):
            continue
    return logs


def main():
    p = argparse.ArgumentParser()
    for key in ("client", "bridge", "host", "dxvk", "config", "out"):
        p.add_argument("--"+key, type=Path, required=True)
    args = p.parse_args()
    source = {k: getattr(args, k).resolve() for k in
              ("client", "bridge", "host", "dxvk", "config")}
    if not all(p.is_file() for p in source.values()):
        raise RuntimeError("missing exact C53 Client/Host/DXVK input")

    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for enabled in (False, True):
        name = "direct-v3" if enabled else "ordinary-host"
        scene = output / name / "game"
        bin_dir = scene / "bin"
        bridge_dir = bin_dir / ".l4d2bridge"
        bridge_dir.mkdir(parents=True, exist_ok=True)
        executable = bin_dir / "c54_game_client32.exe"
        wrapper = bin_dir / "dxvk_d3d9.dll"
        server = bridge_dir / "L4D2Bridge64.exe"
        dxvk = bridge_dir / "d3d9vk_x64.dll"
        shutil.copy2(source["client"], executable)
        shutil.copy2(source["bridge"], wrapper)
        shutil.copy2(source["host"], server)
        shutil.copy2(source["dxvk"], dxvk)
        shutil.copy2(source["config"], bridge_dir / "bridge.conf")
        row = {"mode": name, "success": False,
               "client": str(executable), "host": str(server),
               "dxvk": str(dxvk), "server_log_paths": []}
        env = dict(os.environ)
        env.update(LDB_C51_DXVK_RESOURCES="1" if enabled else "0",
                   LDB_C54_HOST_PROOF="1")
        try:
            proc = subprocess.run(
                [str(executable), str(wrapper)], cwd=bin_dir, env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                timeout=80, check=False)
            row["client_exit"] = proc.returncode
            row["client_log"] = proc.stdout
            print(f"C54_MODE={name} exit={proc.returncode}", flush=True)
            print(proc.stdout, flush=True)
            if proc.returncode != 0:
                raise RuntimeError("real Bridge Client x86 failed")
            for i in range(4):
                if f"C54_REAL_BRIDGE_PIXEL_PASS cycle={i} indexed={i%2} " not in proc.stdout:
                    raise RuntimeError(f"actual Client/Host missing pixel result {i}")
            if "C54_REAL_BRIDGE_DEVICE_RESOURCE_DRAW_READBACK_PASS" not in proc.stdout:
                raise RuntimeError("real Bridge pipeline missing completion proof")
            logs = read_logs(scene)
            row["server_log_paths"] = list(logs)
            combined = "\n".join(logs.values())
            token = "C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS"
            found = token in combined
            row["direct_host_executed"] = found
            if found != enabled:
                raise RuntimeError(
                    f"Host direct DXVK execution mismatch mode={name} actual={found} logs={list(logs)}")
            if not logs:
                raise RuntimeError("Host logs not found; cannot attest real process")
            row["success"] = True
        except (subprocess.TimeoutExpired, OSError, RuntimeError) as e:
            row["error"] = str(e)
            print(f"C54_REAL_BRIDGE_MODE_FAIL {name} {e}", flush=True)
        finally:
            rows.append(row)
            (output/"c54-results.json").write_text(
                json.dumps(rows, indent=2)+"\n", encoding="utf-8")
        if not row["success"]:
            raise RuntimeError("C54 real paired Bridge Client/Host failure " + name)
    print("C54_ACTUAL_BRIDGE_X86_X64_DXVK_DIRECT_AND_FALLBACK_PASS", flush=True)


if __name__ == "__main__":
    main()

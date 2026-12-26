#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C52: actual separate x86 Client and x64 Host processes using the PSCS
shared-memory channel and an exact patched x64 DXVK D3D9 DLL. No game claim.
"""
import argparse
import json
import re
import subprocess
import uuid
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    for key in ("client", "host", "dxvk", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    client = args.client.resolve()
    host = args.host.resolve()
    dll = args.dxvk.resolve()
    if not all(x.is_file() for x in (client, host, dll)):
        raise RuntimeError("C52 exact binaries or DXVK DLL are absent")
    rows = []
    for iteration in range(2):
        session = uuid.uuid4().hex
        procs = {}
        row = {"iteration": iteration, "session": session, "valid": False}
        try:
            procs["host"] = subprocess.Popen(
                [str(host), "host", session, str(dll)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            procs["client"] = subprocess.Popen(
                [str(client), "client", session, str(dll)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for role in ("client", "host"):
                proc = procs[role]
                log, _ = proc.communicate(timeout=40)
                row[role] = {"returncode": proc.returncode, "output": log}
                print(log, flush=True)
                if proc.returncode != 0:
                    raise RuntimeError(role + " failed")
                if f"C52_CROSS_PROCESS_PASS role={role} bits={32 if role=='client' else 64}" not in log:
                    raise RuntimeError(role + " did not prove process architecture")
                for index in (0, 1):
                    proof = (f"C52_X86_CLIENT_UID_REPLY_PASS indexed={index} count=9"
                             if role == "client" else
                             f"C52_INTERPROCESS_DXVK_PIXEL_PARITY_PASS indexed={index} pixels=16384")
                    if proof not in log:
                        raise RuntimeError(role + " lacked proof " + proof)
            row["valid"] = True
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            row["error"] = str(exc)
        finally:
            for role, proc in procs.items():
                if proc.poll() is None:
                    proc.kill()
                if role not in row:
                    log, _ = proc.communicate(timeout=10)
                    row[role] = {"returncode": proc.returncode, "output": log}
                proc.wait(timeout=10)
            rows.append(row)
            (args.out / "c52-results.json").write_text(
                json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        if not row["valid"]:
            raise RuntimeError("C52 separate-process evidence failed: " + str(row))
    print("C52_X86_TO_X64_TO_DXVK_PROCESS_PARITY_PASS", len(rows), flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Measure the frozen production Full IPC fixture, not a generic v2 substitute."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/ipc-full-native"
RESULTS = ROOT / "work/pscs-production-baseline"
BASELINE = "70bb218ddc62d4ec70d26ee6470884627195e7a5"
MODES = ("stream", "mixed", "surface-small-generic", "surface-small-declared")
BATCHES = ("1", "8", "32")
STREAM = re.compile(r"C32_TIMING cycles=(\d+) commands=(\d+) wall_ns=(\d+) threaded=(\d+)")
SURFACE = re.compile(r"C32_SURFACE_TIMING declared=(\d+) cycles=(\d+) commands=(\d+) wall_ns=(\d+)")

def sample(mode, batch, iteration):
    guid = str(uuid.uuid4())
    env = dict(os.environ, LDB_TEST_IPC_BATCH=batch)
    row = dict(mode=mode, batch=batch, iteration=iteration, valid=False)
    children = []
    try:
        for role in ("host64", "client32"):
            children.append(subprocess.Popen([str(OUT / f"transport-{role}.exe"), guid, mode],
                env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
        for role, child in zip(("host", "client"), children):
            raw = child.communicate(timeout=45)[0]
            row[role + "_log"] = raw
            row[role + "_rc"] = child.returncode
            if child.returncode != 0 or "IPC_FULL_BRIDGE_PASS" not in raw:
                raise RuntimeError(f"{role} unsuccessful: {raw}")
            if mode.startswith("surface"):
                values = [(int(c), int(n), int(t)) for _, c, n, t in SURFACE.findall(raw)]
            else:
                values = [(int(c), int(n), int(t)) for c, n, t, _ in STREAM.findall(raw)]
            if len(values) != 2 or any(n != 12000 for _, n, _ in values):
                raise RuntimeError(f"{role} missing Device/Module timing: {raw}")
            total = sum(n for _, n, _ in values)
            row[role + "_cycles_per_command"] = sum(c for c, _, _ in values) / total
            row[role + "_wall_ns_per_command"] = sum(t for _, _, t in values) / total
        row["valid"] = True
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        row["error"] = str(exc)
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)
    return row

def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    result = dict(baseline=BASELINE, machine=platform.platform(), processor=platform.processor(),
        cpu_count=os.cpu_count(), current_production_transport=True,
        candidate_comparison=False, rows=[], hashes={})
    for name in ("transport-client32.exe", "transport-host64.exe", "full-source-manifest.json",
                 "full_bridge_cases.cpp", "ipc_transport.cpp"):
        result["hashes"][name] = hashlib.sha256((OUT / name).read_bytes()).hexdigest()
    result["source_manifest"] = json.loads((OUT / "full-source-manifest.json").read_text())
    def save():
        (RESULTS / "raw.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    for i in range(-1, 7):
        for batch in (BATCHES if i % 2 == 0 else BATCHES[::-1]):
            for mode in (MODES if i % 2 == 0 else MODES[::-1]):
                row = sample(mode, batch, i)
                result["rows"].append(row)
                save()
                if not row["valid"]:
                    raise RuntimeError(row)
                print(f"PSCS_PROD_PASS {i=} {mode=} {batch=}", flush=True)
    summary = []
    for batch in BATCHES:
        for mode in MODES:
            rows = [r for r in result["rows"] if r["iteration"] >= 0 and r["mode"] == mode and r["batch"] == batch]
            summary.append(dict(batch=batch, mode=mode, samples=len(rows),
                **{key: statistics.median(r[key] for r in rows)
                for role in ("client", "host")
                for key in (role + "_cycles_per_command", role + "_wall_ns_per_command")}))
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("PSCS_PRODUCTION_BASELINE_PASS; not a matched candidate benchmark")

if __name__ == "__main__":
    main()

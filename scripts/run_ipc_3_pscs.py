#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""P1 transport-only comparison. Historical production baselines are NOT used."""
import argparse
import hashlib
import json
import os
import platform
import statistics
import subprocess
import uuid
from pathlib import Path

VARIANTS = ("v2-lock", "fixed-lock", "fixed-spsc")
SCENARIOS = [(n, slots, batch) for n in (0, 16, 64, 256)
             for slots in (2, 64) for batch in (8, 32, 128)]

def sample(client, host, variant, count, size, slots, batch, full, iteration):
    common = [str(uuid.uuid4()), variant, str(count), str(size), str(slots),
              str(batch), str(int(full))]
    row = dict(variant=variant, count=count, size=size, slots=slots, batch=batch,
               full=full, iteration=iteration, valid=False)
    processes = []
    logs = []
    try:
        for exe, role in ((host, "host"), (client, "client")):
            processes.append(subprocess.Popen([str(exe.resolve()), role, *common],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
        for p in processes:
            logs.append(p.communicate(timeout=20)[0])
        if any(p.returncode for p in processes):
            raise RuntimeError("nonzero exit")
        metrics = [json.loads(line) for log in logs for line in log.splitlines() if line.startswith("{")]
        if len(metrics) != 2 or {m["role"] for m in metrics} != {"client", "host"}:
            raise RuntimeError("missing metrics")
        for m in metrics:
            expected = 32 if platform.system() == "Windows" and m["role"] == "client" else 64
            if m["bits"] != expected or m["count"] != count or m["bytes"] != size:
                raise RuntimeError("architecture/workload mismatch")
        row.update(valid=True, metrics=metrics)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        row.update(error=str(exc), logs=logs)
    finally:
        for p in processes:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)
    return row

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--client", required=True, type=Path)
    p.add_argument("--host", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--rounds", type=int, default=5)
    a = p.parse_args()
    if a.rounds < 1:
        p.error("rounds must be positive")
    a.out.mkdir(parents=True, exist_ok=True)
    result = dict(machine=platform.platform(), processor=platform.processor(), cpu_count=os.cpu_count(),
                  binary_hashes={r: hashlib.sha256(f.read_bytes()).hexdigest()
                                 for r, f in (("client", a.client), ("host", a.host))},
                  production_comparison=False, rows=[])
    def save():
        (a.out / "raw.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    # Full payload correctness and partial final blocks before timing.
    for v in VARIANTS:
        for size in (0, 16, 64, 256):
            row = sample(a.client, a.host, v, 8193, size, 2, 32, True, -2)
            result["rows"].append(row); save()
            if not row["valid"]:
                raise RuntimeError(row)
    for size, slots, batch in SCENARIOS:
        for i in range(-1, a.rounds):
            order = VARIANTS[i % 3:] + VARIANTS[:i % 3]
            if i % 2:
                order = order[::-1]
            for v in order:
                row = sample(a.client, a.host, v, 100003, size, slots, batch, False, i)
                result["rows"].append(row); save()
                if not row["valid"]:
                    raise RuntimeError(row)
    summary = []
    for size, slots, batch in SCENARIOS:
        item = dict(size=size, slots=slots, batch=batch, variants={})
        paired = {}
        for v in VARIANTS:
            selected = [r for r in result["rows"] if r["valid"] and r["iteration"] >= 0
                        and (r["size"], r["slots"], r["batch"], r["variant"]) == (size, slots, batch, v)]
            metrics = {}
            for role in ("client", "host"):
                for field in ("wall_ns", "cpu_ns", "complete_ns"):
                    values = [next(m for m in r["metrics"] if m["role"] == role)[field] / r["count"]
                              for r in selected]
                    metrics[f"{role}_{field}_per_command"] = statistics.median(values)
            item["variants"][v] = metrics
            paired[v] = {r["iteration"]: next(m for m in r["metrics"] if m["role"] == "client")["complete_ns"]
                         for r in selected}
        item["paired_end_to_end_speedup"] = {
            v: statistics.median(paired["v2-lock"][i] / paired[v][i] for i in paired[v])
            for v in VARIANTS[1:]}
        summary.append(item)
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"PSCS_P1_PASS {len(result['rows'])} samples; not a v1.3.7 comparison")

if __name__ == "__main__":
    main()

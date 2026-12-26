#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""CPU-affinity paired real PSCS x86 Client/x64 Host buffer upload microbenchmark.

The benchmark verifies matching original wire fields/bytes on Host. Synthetic,
not actual GPU or game FPS. Variants share the exact production transport.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import uuid

from profile_pscs_native_gears import CpuPlacement

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "work/ipc-full-native"
OUT = ROOT / "work/pscs-buffer-unlock"
COUNT = 12003
BATCHES = (8, 32)
SIZES = (16, 32, 64, 128, 256, 512, 1024, 4096)
VARIANTS = ("packed", "incremental")
PAIRS = 5

def run_one(placement, variant, byte_count, batch, iteration):
    assert variant in VARIANTS
    name = str(uuid.uuid4())
    args = [name, "buffer-unlock-bench"]
    environ = dict(os.environ,
        LDB_TEST_IPC_BATCH=str(batch),
        LDB_PSCS_BUFFER_BYTES=str(byte_count),
        LDB_PSCS_BUFFER_COUNT=str(COUNT),
        LDB_PSCS_BUFFER_PACKED=str(int(variant == "packed")))
    children = []
    result = dict(variant=variant, bytes=byte_count, batch=batch,
                  iteration=iteration, valid=False, session=name)
    try:
        for role, exe in (("host", "transport-host64.exe"), ("client", "transport-client32.exe")):
            p = subprocess.Popen([str(BIN / exe), *args],
                                 cwd=str(BIN), env=environ,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            children.append((role, p))
            placement.pin(p, role)
        metrics = {}
        for role, p in children:
            output = p.communicate(timeout=90)[0]
            if p.returncode:
                raise RuntimeError(f"{role} failed rc={p.returncode} output={output[-2500:]}")
            markers = [line.split("PSCS_BUFFER_BENCH ", 1)[1]
                       for line in output.splitlines()
                       if line.startswith("PSCS_BUFFER_BENCH ")]
            if len(markers) != 1:
                raise RuntimeError(f"{role} missing unique benchmark marker: {output[-1800:]}")
            record = json.loads(markers[0])
            if (record.get("role") != role or record.get("variant") != variant or
                record.get("count") != COUNT or record.get("payload_bytes") != byte_count or
                record.get("fingerprint") != (0xB28B00F ^ byte_count ^ COUNT) or
                min(record.get("thread_cycles", 0), record.get("submit_wall_ns", 0),
                    record.get("completion_wall_ns", 0)) <= 0):
                raise RuntimeError(f"{role} invalid metrics/wire proof: {record}")
            metrics[role] = record
        result.update(valid=True, metrics=metrics)
    except (subprocess.TimeoutExpired, OSError, ValueError, RuntimeError) as error:
        result["error"] = str(error)
    finally:
        for _, p in children:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)
    return result

def main():
    if sys.platform != "win32":
        raise RuntimeError("Matched two-process benchmark requires Windows")
    OUT.mkdir(parents=True, exist_ok=True)
    placement = CpuPlacement()
    source = json.loads((OUT / "source-manifest.json").read_text())
    if not source.get("unchanged_production_transport"):
        raise RuntimeError("Benchmark fixture is not the frozen production transport")
    hashes = {exe: hashlib.sha256((BIN / exe).read_bytes()).hexdigest()
              for exe in ("transport-client32.exe", "transport-host64.exe")}
    raw = dict(platform=platform.platform(), count=COUNT, batches=BATCHES,
               sizes=SIZES, variants=VARIANTS, pairs=PAIRS,
               cpu_isolated=placement.isolated, cpu_masks=placement.core_masks,
               binaries=hashes, fixture_manifest=source, trials=[])
    summaries = []
    for batch in BATCHES:
        for size in SIZES:
            pairs = []
            for i in range(-1, PAIRS):
                order = VARIANTS if i % 2 == 0 else VARIANTS[::-1]
                observed = {}
                for variant in order:
                    result = run_one(placement, variant, size, batch, i)
                    raw["trials"].append(result)
                    (OUT / "raw.json").write_text(json.dumps(raw, indent=2) + "\n")
                    if not result["valid"]:
                        raise RuntimeError(f"Benchmark failed; see raw.json: {result}")
                    observed[variant] = result
                if i >= 0:
                    pairs.append(observed)
            summary = dict(batch=batch, payload_bytes=size, measured_pairs=len(pairs),
                           cpu_isolated=placement.isolated)
            for role in ("client", "host"):
                for metric in ("submit_wall_ns", "thread_cycles", "completion_wall_ns"):
                    ratios = [
                        pair["incremental"]["metrics"][role][metric] /
                        pair["packed"]["metrics"][role][metric]
                        for pair in pairs
                    ]
                    key = role + "_" + metric + "_incremental_over_packed"
                    summary[key] = {
                        "median": statistics.median(ratios),
                        "min": min(ratios), "max": max(ratios)
                    }
            summaries.append(summary)
            (OUT / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
            print("PSCS_BUFFER_PAIRED", json.dumps(summary), flush=True)
    print("PSCS_BUFFER_BENCH_ALL_PASS groups=" + str(len(summaries)), flush=True)

if __name__ == "__main__":
    main()

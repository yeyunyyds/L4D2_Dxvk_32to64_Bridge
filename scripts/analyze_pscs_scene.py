#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline scene-window attribution from the existing opt-in API wait logs.

No new game/Host runtime probes. Results are accumulated thread-wall durations,
NOT GPU time, CPU utilization, unique frame cost, or IPC queue latency.
"""
import argparse
import csv
import json
import statistics
from pathlib import Path

import analyze_api_wait


def metric_ms(report, name):
    return round(report["metric_totals_us"].get(name, 0) / 1000.0, 3)


def top_apis(report, count=12):
    apis = {}
    for row in report["rows"]:
        if row["metric"] != "api":
            continue
        entry = apis.setdefault(row["api"], {"calls": 0, "wall_us": 0.0})
        entry["calls"] += row["calls"]
        entry["wall_us"] += row["total_us"]
    result = []
    for name, entry in sorted(apis.items(), key=lambda x: x[1]["wall_us"], reverse=True)[:count]:
        result.append({
            "api": name,
            "calls": entry["calls"],
            "summed_thread_wall_ms": round(entry["wall_us"] / 1000, 3),
            "mean_completed_call_us": round(entry["wall_us"] / entry["calls"], 3) if entry["calls"] else None
        })
    return result


def summarize(client, host, scene="unlabeled"):
    if client["role"] != "client" or host["role"] != "host":
        raise ValueError("Expected client and host API-wait log roles")
    left = max(client["begin_tick_ms"], host["begin_tick_ms"])
    right = min(client["end_tick_ms"], host["end_tick_ms"])
    if right <= left:
        raise ValueError("Client and Host have no overlapping complete-snapshot interval")

    warnings = [
        "Totals are accumulated wall durations from potentially concurrent threads; they may overlap.",
        "Client wait and Host backend time can overlap; never sum them as a frame budget.",
        "Host backend_call is D3D9/DXVK CPU-side call wall time, not GPU execution time.",
        "API-wait diagnostics and periodic snapshots are opt-in and may perturb performance; compare matched OFF runs.",
        "Queue submit-to-dispatch delay, per-frame p95/p99, GPU time and true CPU utilization are not measured.",
        "FPS gains/regressions need independent frame-time captures and repeated matched scenes."
    ]
    if abs(client["begin_tick_ms"] - host["begin_tick_ms"]) > 1000 or abs(client["end_tick_ms"] - host["end_tick_ms"]) > 1000:
        warnings.append("Client/Host snapshots differ by over 1 second at a boundary; align or shorten snapshot intervals.")
    if any(p["dropped_threads"] for p in (client, host)):
        warnings.append("Some diagnostic thread slots were dropped; observed API coverage is incomplete.")
    if not host["metric_totals_us"].get("backend_call", 0) and host["metric_totals_us"].get("api", 0):
        warnings.append("Host backend_call is zero/missing. This is not proof that backend work is zero; verify matched Native diagnostic coverage.")
    if any(p["inflight_at_begin"] != p["inflight_at_end"] for p in (client, host)):
        warnings.append("In-flight calls differ at the selected boundaries; phase totals may be incomplete.")

    def side(p, role):
        length = p["snapshot_wall_ms"]
        return {
            "role": role,
            "pid": p["pid"],
            "snapshots": [p["begin_snapshot"], p["end_snapshot"]],
            "window_tick_ms": [p["begin_tick_ms"], p["end_tick_ms"]],
            "window_ms": length,
            "boundary_error_ms": [p["begin_boundary_error_ms"], p["end_boundary_error_ms"]],
            "queued_commands": p["queued_commands_delta"],
            "queued_commands_per_second": round(p["queued_commands_delta"] * 1000 / length, 2),
            "observed_api_thread_wall_ms": metric_ms(p, "api"),
            "top_apis": top_apis(p),
            "dropped_threads": p["dropped_threads"],
            "metrics_thread_wall_ms": {
                name: metric_ms(p, name) for name in
                (("ipc_submit", "server_response_wait", "command_queue_full_wait",
                  "data_queue_full_wait", "command_mutex_wait", "present_semaphore_wait",
                  "resource_completion_wait", "data_serialize", "payload_copy",
                  "payload_copy_hash", "unattributed")
                 if role == "client" else
                 ("backend_call", "unattributed", "queue_drain", "server_response_wait"))
            }
        }

    return {
        "schema": "pscs-scene-attribution-1",
        "scene": scene,
        "overlap_window_tick_ms": [left, right],
        "client": side(client, "client"),
        "host": side(host, "host"),
        "warnings": warnings
    }


def process_cpu_window(path, begin_tick_ms, end_tick_ms):
    """Analyze two explicitly selected Windows processes in the overlapping scene window.

    CPU deltas are attributed only if the preceding/current sampling timestamps
    both fall inside the selected API-wait snapshot interval. They are not
    frame times, percentages of all system cores, or Bridge internal clocks.
    """
    if end_tick_ms <= begin_tick_ms:
        raise ValueError("Invalid external CPU scene interval")
    required = {"tick_ms", "role", "pid", "status", "cpu_cores",
                "private_bytes", "working_set_bytes", "sample"}
    summary = {role: [] for role in ("client", "host")}
    last = {}
    identities = {}
    observed_rows = {role: 0 for role in summary}
    bad_status = {role: 0 for role in summary}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        data = csv.DictReader(stream)
        if not required.issubset(set(data.fieldnames or ())):
            raise ValueError("Missing external process CSV fields")
        for item in data:
            role = item["role"]
            if role not in summary:
                raise ValueError("Unexpected external process role: " + role)
            tick = int(item["tick_ms"])
            pid = int(item["pid"])
            if pid <= 0 or tick < 0:
                raise ValueError("Invalid external process PID/tick")
            if role in identities and identities[role] != pid:
                raise ValueError("Mixed process PID in external scene CSV: " + role)
            identities[role] = pid
            previous = last.get(role)
            if previous is not None and tick <= previous:
                raise ValueError("Non-monotonic external CPU timestamps: " + role)
            last[role] = tick
            if not (begin_tick_ms <= tick <= end_tick_ms):
                continue
            observed_rows[role] += 1
            if item["status"] != "ok":
                bad_status[role] += 1
                continue
            if (previous is None or previous < begin_tick_ms
                    or not item["cpu_cores"]):
                continue
            value = float(item["cpu_cores"])
            if not (0 <= value < 1024):
                raise ValueError("Invalid external CPU core count")
            duration_s = (tick - previous) / 1000.0
            summary[role].append((value, duration_s, tick,
                                  int(item["private_bytes"]), int(item["working_set_bytes"])))
    if set(identities) != set(summary):
        raise ValueError("External CSV must contain both Client and Host process IDs")
    out = {}
    for role, samples in summary.items():
        coverage = sum(x[1] for x in samples)
        weighted = sum(x[0] * x[1] for x in samples) / coverage if coverage else None
        out[role] = {
            "pid": identities[role],
            "sample_rows_in_window": observed_rows[role],
            "complete_cpu_deltas": len(samples),
            "invalid_or_missing_rows": bad_status[role],
            "covered_seconds": round(coverage, 3),
            "window_coverage_ratio": round(coverage * 1000 / (end_tick_ms - begin_tick_ms), 3),
            "weighted_mean_cpu_cores": round(weighted, 4) if weighted is not None else None,
            "median_cpu_cores": round(statistics.median(x[0] for x in samples), 4) if samples else None,
            "end_private_bytes": samples[-1][3] if samples else None,
            "end_working_set_bytes": samples[-1][4] if samples else None,
        }
    return {
        "path": str(path),
        "window_tick_ms": [begin_tick_ms, end_tick_ms],
        "cpu_units": "average logical cores, 1.0 = one full core",
        "roles": out,
        "warnings": [
            "External low-frequency CPU samples are approximate and may perturb the process slightly.",
            "Time inside backend_call is wall time; it must not be subtracted from external CPU cores.",
            "Coverage less than 0.8 or any missing/status error limits CPU attribution."
        ] + (["Missing or partial CPU coverage for scene."]
             if any(x["window_coverage_ratio"] < 0.8 or x["invalid_or_missing_rows"]
                    for x in out.values()) else [])
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True, help="Existing l4d2-api-wait-client-<PID>.log")
    parser.add_argument("--host", required=True, help="Existing l4d2-api-wait-host64-<PID>.log")
    parser.add_argument("--begin-tick-ms", type=int, required=True, help="Actual GetTickCount64 scene start, same machine")
    parser.add_argument("--end-tick-ms", type=int, required=True, help="Actual GetTickCount64 scene end, same machine")
    parser.add_argument("--scene", default="unlabeled")
    parser.add_argument("--process-csv", help="Optional external Client/Host CSV from measure_pscs_processes.ps1")
    args = parser.parse_args()
    if args.begin_tick_ms < 0 or args.end_tick_ms <= args.begin_tick_ms:
        parser.error("end-tick-ms must be greater than nonnegative begin-tick-ms")
    client = analyze_api_wait.report(args.client, args.begin_tick_ms, args.end_tick_ms)
    host = analyze_api_wait.report(args.host, args.begin_tick_ms, args.end_tick_ms)
    result = summarize(client, host, args.scene)
    if args.process_csv:
        left, right = result["overlap_window_tick_ms"]
        result["external_process_cpu"] = process_cpu_window(args.process_csv, left, right)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

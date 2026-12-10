#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline scene-window attribution from the existing opt-in API wait logs.

No new game/Host runtime probes. Results are accumulated thread-wall durations,
NOT GPU time, CPU utilization, unique frame cost, or IPC queue latency.
"""
import argparse
import json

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True, help="Existing l4d2-api-wait-client-<PID>.log")
    parser.add_argument("--host", required=True, help="Existing l4d2-api-wait-host64-<PID>.log")
    parser.add_argument("--begin-tick-ms", type=int, required=True, help="Actual GetTickCount64 scene start, same machine")
    parser.add_argument("--end-tick-ms", type=int, required=True, help="Actual GetTickCount64 scene end, same machine")
    parser.add_argument("--scene", default="unlabeled")
    args = parser.parse_args()
    if args.begin_tick_ms < 0 or args.end_tick_ms <= args.begin_tick_ms:
        parser.error("end-tick-ms must be greater than nonnegative begin-tick-ms")
    client = analyze_api_wait.report(args.client, args.begin_tick_ms, args.end_tick_ms)
    host = analyze_api_wait.report(args.host, args.begin_tick_ms, args.end_tick_ms)
    print(json.dumps(summarize(client, host, args.scene), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

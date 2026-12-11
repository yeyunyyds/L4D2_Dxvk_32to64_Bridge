#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Split Client submission vs Host command handling using existing API-wait logs.

This is a diagnostic-ON cumulative thread-wall-time report, NOT a CPU/GPU
critical-path trace. Does not change either game process or the IPC protocol.
"""
import argparse
import json
import analyze_api_wait


def by_api(report):
    items = {}
    for row in report["rows"]:
        entries = items.setdefault(row["api"], {})
        entry = entries.setdefault(row["metric"], {"calls": 0, "exclusive_us": 0.0,
                                                    "inclusive_us": 0.0})
        entry["calls"] += row["calls"]
        entry["exclusive_us"] += row["total_us"]
        entry["inclusive_us"] += row["inclusive_us"]
    return items


def split(client, host, only=None):
    if client["role"] != "client" or host["role"] != "host":
        raise ValueError("Expected Client and Host diagnostic roles")
    left = max(client["begin_tick_ms"], host["begin_tick_ms"])
    right = min(client["end_tick_ms"], host["end_tick_ms"])
    if right <= left:
        raise ValueError("No shared interval between complete snapshots")
    c, h = by_api(client), by_api(host)
    names = sorted((set(c) | set(h)) if only is None else set(only))
    rows = []
    for name in names:
        cs, hs = c.get(name, {}), h.get(name, {})
        ct, ht = cs.get("api", {}), hs.get("api", {})
        client_calls, host_calls = ct.get("calls", 0), ht.get("calls", 0)
        if not client_calls and not host_calls:
            continue
        total = ht.get("exclusive_us", 0.0)
        backend = hs.get("backend_call", {})
        unattr = hs.get("unattributed", {}).get("exclusive_us", 0.0)
        rows.append({
            "api": name,
            "client_completed_calls": client_calls,
            "client_submit_exclusive_us": round(cs.get("ipc_submit", {}).get("exclusive_us", 0.0), 3),
            "client_response_wait_exclusive_us":
                round(cs.get("server_response_wait", {}).get("exclusive_us", 0.0), 3),
            "host_completed_calls": host_calls,
            "host_api_wall_us": round(total, 3),
            "host_backend_scoped_wall_us": round(backend.get("exclusive_us", 0.0), 3),
            "host_backend_scope_calls": backend.get("calls", 0),
            "host_unattributed_wall_us": round(unattr, 3),
            "host_resource_lookup_scoped_wall_us":
                round(hs.get("host_resource_lookup", {}).get("exclusive_us", 0.0), 3),
            "host_resource_lookup_scope_calls":
                hs.get("host_resource_lookup", {}).get("calls", 0),
            "host_buffer_copy_scoped_wall_us":
                round(hs.get("host_buffer_copy", {}).get("exclusive_us", 0.0), 3),
            "host_buffer_copy_scope_calls":
                hs.get("host_buffer_copy", {}).get("calls", 0),
            "host_buffer_prepare_wall_us":
                round(hs.get("host_buffer_prepare", {}).get("exclusive_us", 0.0), 3),
            "host_buffer_copy_wall_us":
                round(hs.get("host_buffer_copy", {}).get("exclusive_us", 0.0), 3),
            "host_backend_instrumentation": "observed" if backend.get("calls") else "unknown",
            "host_buffer_probe_instrumentation":
                "observed" if (hs.get("host_buffer_prepare", {}).get("calls") or
                               hs.get("host_buffer_copy", {}).get("calls")) else "unknown",
            "host_unattributed_fraction": round(unattr / total, 5) if total > 0 else None,
            "host_unattributed_mean_us_per_call":
                round(unattr / host_calls, 5) if host_calls else None,
        })
    rows.sort(key=lambda row: (-row["host_unattributed_wall_us"], row["api"]))
    warnings = [
        "Client/Host thread-wall durations overlap; never add across processes as frame time.",
        "backend_call is measured D3D9/DXVK CPU-side call wall time, NOT GPU execution.",
        "Unattributed Host wall time is residual non-nested phase wall duration, not measured memcpy or pure dispatch CPU; without new Host resource/copy scopes their cost is unseparated.",
        "If Host lookup/copy scopes exist, they are exclusive subphases of the Host API and no longer count toward unattributed; their durations must not be added to the Host API total.",
        "Missing backend_call instrumentation is UNKNOWN backend cost, not zero backend work.",
        "Missing Host buffer probe spans are UNKNOWN prepare/copy costs, not zero copy or zero bytes.",
        "Client and Host API category call counts need not correspond 1:1.",
        "Only completed calls appear; boundary-inflight and dropped thread slots can bias short windows.",
        "Diagnostics are ON: do not compare these raw durations directly with FPS from OFF runs.",
    ]
    if client["dropped_threads"] or host["dropped_threads"]:
        warnings.append("Some diagnostic thread slots were dropped.")
    if (abs(client["begin_tick_ms"] - host["begin_tick_ms"]) > 2000
            or abs(client["end_tick_ms"] - host["end_tick_ms"]) > 2000):
        warnings.append("Client/Host complete-snapshot boundaries differ by more than 2s.")
    return {
        "schema": "bridge-replay-costs-1",
        "overlap_tick_ms": [left, right],
        "client": {"pid": client["pid"],
                   "tick_ms": [client["begin_tick_ms"], client["end_tick_ms"]],
                   "queued_commands": client["queued_commands_delta"]},
        "host": {"pid": host["pid"],
                 "tick_ms": [host["begin_tick_ms"], host["end_tick_ms"]]},
        "host_buffer_uploads": host.get("host_buffer_uploads", []),
        "rows": rows, "limits": warnings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--begin-tick-ms", type=int)
    parser.add_argument("--end-tick-ms", type=int)
    parser.add_argument("--api", action="append", help="Optional API category; repeatable")
    args = parser.parse_args()
    client = analyze_api_wait.report(args.client, args.begin_tick_ms, args.end_tick_ms)
    host = analyze_api_wait.report(args.host, args.begin_tick_ms, args.end_tick_ms)
    print(json.dumps(split(client, host, args.api), indent=2))


if __name__ == "__main__":
    main()

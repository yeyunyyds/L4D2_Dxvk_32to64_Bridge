#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Candidate 31: per-Host-Present normalization of existing replay-cost logs.

No frame time, GPU time, or cross-process critical-path attribution is inferred.
All per-Present ratios divide aggregate counts by the number of completed Host
SwapChainPresent API calls in the same approximate snapshot interval.
"""
import argparse
import json

import analyze_api_wait
from analyze_bridge_replay_costs import split

HOST_CATEGORIES = (
    "DrawPrimitive", "DrawIndexedPrimitive", "DrawUP",
    "VertexUnlock", "IndexUnlock",
    "RenderTargetBinding", "TextureBinding", "ShaderConstant",
    "QueryGetData", "SwapChainPresent",
)
UPLOAD_BINS = ("b0", "b1_64", "b65_256", "b257_1024",
               "b1025_4096", "b4097_65536", "b65537_plus")


def pressure(client, host):
    result = split(client, host, HOST_CATEGORIES)
    apis = {row["api"]: row for row in result["rows"]}
    present = apis.get("SwapChainPresent", {}).get("host_completed_calls", 0)
    if present <= 0:
        raise ValueError("No completed Host SwapChainPresent calls; cannot normalize per Present")
    seconds = (result["overlap_tick_ms"][1] - result["overlap_tick_ms"][0]) / 1000
    if seconds <= 0:
        raise ValueError("No positive overlap interval")

    def norm(value):
        return round(value / present, 5)

    workloads = {}
    for kind in HOST_CATEGORIES:
        row = apis.get(kind)
        if not row:
            continue
        workloads[kind] = {
            "host_calls": row["host_completed_calls"],
            "host_calls_per_present": norm(row["host_completed_calls"]),
            "client_calls": row["client_completed_calls"],
            "host_completed_handler_wall_us_per_present":
                norm(row["host_api_wall_us"]),
            "host_backend_scoped_wall_us_per_present":
                norm(row["host_backend_scoped_wall_us"]) if
                row["host_backend_instrumentation"] == "observed" else None,
            "host_unattributed_wall_us_per_present": norm(row["host_unattributed_wall_us"]),
            "host_buffer_prepare_wall_us_per_present":
                norm(row["host_buffer_prepare_wall_us"]) if
                row["host_buffer_probe_instrumentation"] == "observed" else None,
            "host_buffer_copy_wall_us_per_present":
                norm(row["host_buffer_copy_wall_us"]) if
                row["host_buffer_probe_instrumentation"] == "observed" else None,
            "backend_instrumentation": row["host_backend_instrumentation"],
            "buffer_probe_instrumentation": row["host_buffer_probe_instrumentation"],
        }
    uploads = {}
    for rec in result.get("host_buffer_uploads", []):
        kind = rec["kind"]
        if kind not in ("vertex", "index"):
            raise ValueError("Unexpected buffer histogram kind: " + str(kind))
        entry = uploads.setdefault(kind, dict(successful_upload_calls=0, declared_bytes=0,
                                              bins={key: 0 for key in UPLOAD_BINS},
                                              approximate_snapshots=False))
        entry["successful_upload_calls"] += rec["calls"]
        entry["declared_bytes"] += rec["declared_bytes"]
        entry["approximate_snapshots"] |= bool(rec.get("approximate_snapshot", False))
        for key in UPLOAD_BINS:
            entry["bins"][key] += rec[key]
    histogram_available = bool(uploads) or bool(host.get("host_buffer_histogram_capable", False))
    if histogram_available:
        # Schema=3 explicitly records successful uploads. A missing per-kind row
        # in a complete snapshot interval means that kind had no successful
        # upload, unlike older logs where histogram instrumentation was absent.
        for kind in ("vertex", "index"):
            uploads.setdefault(kind, dict(successful_upload_calls=0, declared_bytes=0,
                                          bins={key: 0 for key in UPLOAD_BINS},
                                          approximate_snapshots=False))
    for row in uploads.values():
        row["successful_calls_per_present"] = norm(row["successful_upload_calls"])
        row["declared_bytes_per_present"] = norm(row["declared_bytes"])
        row["declared_mib_per_second"] = round(row["declared_bytes"] / seconds / (1024 * 1024), 4)
        if sum(row["bins"].values()) != row["successful_upload_calls"]:
            row["approximate_snapshots"] = True

    warnings = result["limits"] + [
        "Host SwapChainPresent count is a normalization denominator, NOT verified displayed frames, GPU submits, or true per-frame execution.",
        "Handler phase wall durations are accumulated across calls/threads; dividing by Present count does NOT reveal frame critical path.",
        "Host buffer histograms count only successful, declared-size Unlock uploads; no proof of actual GPU transfer bytes, native DXVK copy counts or sampled payload sizes.",
        "Native x86 DXVK and Bridge screenshots across unmatched tests do not establish a causal bridge overhead.",
        "Without schema=3 Host probe marker or histogram rows, missing byte counts are UNKNOWN, not zero; schema=3 with no rows is a measured zero successful uploads.",
    ]
    if any(x["approximate_snapshots"] for x in uploads.values()):
        warnings.append("Histogram cumulative snapshot counters were not exactly atomic; totals are approximate.")
    return {
        "schema": "bridge-replay-pressure-1",
        "window_overlap_tick_ms": result["overlap_tick_ms"],
        "overlap_seconds": round(seconds, 3),
        "host_present_count": present,
        "host_presents_per_second": round(present / seconds, 3),
        "host_categories": workloads,
        "host_successful_buffer_upload_histograms": uploads,
        "host_buffer_histogram_available": histogram_available,
        "host_buffer_histogram_status": (
            "unavailable" if not histogram_available else
            "measured_nonzero" if any(x["successful_upload_calls"] for x in uploads.values())
            else "measured_zero"
        ),
        "limitations": warnings,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client", required=True)
    p.add_argument("--host", required=True)
    p.add_argument("--begin-tick-ms", type=int)
    p.add_argument("--end-tick-ms", type=int)
    args = p.parse_args()
    c = analyze_api_wait.report(args.client, args.begin_tick_ms, args.end_tick_ms)
    h = analyze_api_wait.report(args.host, args.begin_tick_ms, args.end_tick_ms)
    print(json.dumps(pressure(c, h), indent=2))


if __name__ == "__main__":
    main()

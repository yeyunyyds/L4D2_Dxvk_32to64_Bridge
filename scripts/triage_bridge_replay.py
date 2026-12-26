#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Candidate34: one-command, fail-conservative Client/Host high-load triage.

Reads the existing C30-C33 API-wait logs. Reports signals and missing coverage,
NOT an inferred FPS bottleneck, CPU saturation, GPU execution or queue latency.
"""
import argparse
import json

import analyze_api_wait
from analyze_bridge_replay_pressure import pressure

STATE_FAMILIES = ("RenderTargetBinding", "TextureBinding", "ShaderConstant")
BUFFER_FAMILIES = ("VertexUnlock", "IndexUnlock")


def summarize(client, host):
    p = pressure(client, host)
    api = p["host_categories"]
    wait = p["client_wait_paths"]
    rx = p["host_receive_wait"]
    state_coverage = {
        name: api[name]["backend_instrumentation"] if name in api else "not_observed"
        for name in STATE_FAMILIES
    }
    buffer_coverage = {
        name: api[name]["buffer_probe_instrumentation"] if name in api else "not_observed"
        for name in BUFFER_FAMILIES
    }
    queue = {name: wait[name] for name in
             ("command_queue_full_wait", "data_queue_full_wait")}
    pressure_seen = any(x["completed_scope_calls"] > 0 for x in queue.values())
    response_seen = wait["server_response_wait"]["completed_scope_calls"] > 0
    symptoms = []
    if pressure_seen:
        symptoms.append({
            "kind": "observed_client_bounded_queue_pressure",
            "basis": "At least one completed bounded-queue full-wait scope.",
            "next_check": "Inspect Host queue drain, credits, Client submit and scheduling in the same window.",
        })
    if response_seen:
        symptoms.append({
            "kind": "observed_client_response_path_cost",
            "basis": "At least one completed Client server-response-wait scope.",
            "next_check": "Inspect D3D9 query/reply semantics; no assumption of kernel sleep or wasted work.",
        })
    if rx["instrumentation"] == "observed" and rx["completed_scope_calls"] > 0:
        symptoms.append({
            "kind": "observed_host_receive_path_wall",
            "basis": "Host waitForCommand scopes completed; duration includes spin, idle, scheduling and dequeue.",
            "next_check": "Compare receive-wall signal to Client queue pressure; do NOT equate it with CPU idle percent.",
        })
    if p["host_buffer_histogram_status"] == "measured_nonzero":
        symptoms.append({
            "kind": "observed_host_successful_buffer_upload_bytes",
            "basis": "Declared successful Host VB/IB Unlock size histogram was present.",
            "next_check": "Use per-kind declared bytes together with C30 copy/prepare spans, not as GPU transfer bytes.",
        })
    missing = []
    if rx["instrumentation"] != "observed":
        missing.append("Host receiver C33 diagnostic not available (legacy log or incomplete coverage).")
    if p["host_buffer_histogram_status"] == "unavailable":
        missing.append("Host successful upload byte histogram unavailable (cannot treat missing bytes as zero).")
    for family, coverage in state_coverage.items():
        if coverage != "observed":
            missing.append(f"{family} backend scope not observed; existing Host time may contain unmeasured DXVK calls.")
    for family, coverage in buffer_coverage.items():
        if coverage != "observed":
            missing.append(f"{family} C30 prepare/copy scope not observed; copy-vs-backend split unknown.")
    # A completed wait path is evidence, but a lack of such a row could mean
    # no full waits, missing instrumentation, or a boundary-crossing call.
    if not pressure_seen:
        missing.append("No completed bounded-queue full-wait scope observed; this is NOT proof of no blocking.")
    if not symptoms:
        symptoms.append({
            "kind": "no_specific_pressure_signal_in_observed_window",
            "basis": "No targeted completed scope contributed a positive signal.",
            "next_check": "Avoid choosing an IPC/Host optimization from this data alone.",
        })
    return {
        "schema": "bridge-replay-triage-1",
        "scene_window_tick_ms": p["window_overlap_tick_ms"],
        "host_present_count": p["host_present_count"],
        "host_presents_per_second": p["host_presents_per_second"],
        "client_wait_paths": wait,
        "host_receive_wait": rx,
        "host_backend_coverage": state_coverage,
        "host_buffer_phase_coverage": buffer_coverage,
        "host_upload_histogram_status": p["host_buffer_histogram_status"],
        "host_upload_histograms": p["host_successful_buffer_upload_histograms"],
        "observed_signals": symptoms,
        "missing_evidence": missing,
        "causal_root_cause": "unproven",
        "fps_gain_prediction": "unavailable",
        "warnings": p["limitations"] + [
            "This report does not compare against native x86 DXVK or identify GPU critical-path stalls.",
            "No optimization or IPC redesign should be selected solely from one diagnostic-ON window.",
        ],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client", required=True)
    ap.add_argument("--host", required=True)
    ap.add_argument("--begin-tick-ms", type=int)
    ap.add_argument("--end-tick-ms", type=int)
    args = ap.parse_args()
    client = analyze_api_wait.report(args.client, args.begin_tick_ms, args.end_tick_ms)
    host = analyze_api_wait.report(args.host, args.begin_tick_ms, args.end_tick_ms)
    print(json.dumps(summarize(client, host), indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 P1: read-only, single-session M90 Host route/Upload/DXVK cost attribution.

Only consumes already emitted quiescent Host logs. Never instruments Draw,
changes a Bridge executable, or estimates FPS from synthetic counters.
Unavailable observations remain JSON null, not zero.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

C62_SHA = "7cdb209d40315bdf89da330ba978b628a5f96fc55dba66342f9f9ea397122153"
M79_SHA = "ddf70c7600e9a26a1f659dfb05db3e1ffc6f81796d90d529f61a06c7ee72a5d5"
MARKERS = {
    "M75_ROUTE_SESSION ": ("m75", "ldb.m75.host-route.v1"),
    "M78_PROFILE_SESSION ": ("m78", "ldb.m78.conf-profile.v1"),
    "M85_NATIVE_RECEIVER_ROUTE_SESSION ": ("m85", "ldb.m85.native-version.v1"),
    "M84_S3_DXVK261_HOST ": ("s3", "ldb.s3.dxvk261.host.v1"),
}
C63 = "C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY "
HOTLOG = "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
HOTLOG_PRE = "M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
CAPTURE = re.compile(r"M84_S3_CAPTURE reason=(\S+) epoch=(\d+) result=(\d+)")
FIELDS = ("batches", "updates", "bytes", "multi", "singleton", "max_batch")
PAIR = re.compile(r"([a-z_]+)=([0-9.]+)")
JSON_DECODER = json.JSONDecoder()


class EvidenceError(ValueError):
    pass


def require(ok: bool, message: str) -> None:
    if not ok:
        raise EvidenceError("S3 M90 FAIL CLOSED: " + message)


def nonnegative(value, field):
    require(type(value) is int and value >= 0, "invalid " + field)
    return value


def session_token(value: str) -> int:
    # Exact M84 m84_guid_token: FNV-1a over the Host session identifier.
    h = 14695981039346656037
    for b in value.encode("utf-8"):
        h = ((h ^ b) * 1099511628211) & ((1 << 64) - 1)
    return h or 1


def scan(paths):
    data = {key: [] for key in ("m75", "m78", "m85", "s3", "c63", "capture")}
    hotlog = 0
    for path in paths:
        require(path.is_file(), "not a Host log: " + str(path))
        with path.open("r", encoding="utf-8", errors="replace") as stream:
            for line_no, line in enumerate(stream, 1):
                if HOTLOG in line or HOTLOG_PRE in line:
                    hotlog += 1
                for marker, (kind, schema) in MARKERS.items():
                    pos = line.find(marker)
                    if pos < 0:
                        continue
                    raw = line[pos + len(marker):].lstrip()
                    try:
                        payload, _ = JSON_DECODER.raw_decode(raw)
                    except (ValueError, TypeError) as exc:
                        raise EvidenceError(
                            f"S3 M90 FAIL CLOSED: bad {kind} JSON at {path}:{line_no}"
                        ) from exc
                    require(isinstance(payload, dict) and
                            payload.get("schema") == schema,
                            "wrong " + kind + " schema")
                    data[kind].append(payload)
                if C63 in line:
                    tail = line.split(C63, 1)[1]
                    pairs = dict(PAIR.findall(tail))
                    require(all(k in pairs for k in FIELDS) and
                            "native_submit_ms" in pairs,
                            "incomplete C63 summary")
                    summary = {k: nonnegative(int(pairs[k]), k) for k in FIELDS}
                    try:
                        summary["native_submit_ms"] = float(pairs["native_submit_ms"])
                    except ValueError as exc:
                        raise EvidenceError("S3 M90 FAIL CLOSED: invalid C63 ms") from exc
                    require(0 <= summary["native_submit_ms"] < float("inf"),
                            "invalid C63 duration")
                    data["c63"].append(summary)
                match = CAPTURE.search(line)
                if match:
                    data["capture"].append({
                        "reason": match[1], "device_epoch": int(match[2]),
                        "result": int(match[3])
                    })
    return data, hotlog


def one(data, name):
    require(len(data[name]) <= 1, "multiple " + name + " sessions mixed")
    return data[name][0] if data[name] else None


def review_logs(paths, expected_profile=None, expect_quiet=False):
    paths = [Path(p) for p in paths]
    require(bool(paths), "at least one actual Host log required")
    data, hotlog = scan(paths)
    if expect_quiet:
        require(hotlog == 0, "M90 quiet Host still has per-Draw M74 text")
    m75 = one(data, "m75")
    m78 = one(data, "m78")
    m85 = one(data, "m85")
    c63 = one(data, "c63")
    problems = []
    unknown = []
    if m75 is None:
        unknown.append("M75 successful Direct/Scalar Draw, UID and Reset counts")
    else:
        pid = nonnegative(m75.get("host_pid"), "M75 host_pid")
        route_names = ("direct", "native_scalar", "generic_scalar")
        routes = {k: nonnegative(m75.get(k), "M75 " + k) for k in route_names}
        require(sum(routes.values()) ==
                nonnegative(m75.get("executed_draws"), "M75 executed_draws"),
                "M75 routes do not sum to Draws")
        if m75.get("duplicate_uid_count") != 0 or \
                m75.get("different_device_draws") != 0:
            problems.append("M75 Draw identity/device invariant violated")
        resets = nonnegative(m75.get("reset_count"), "M75 reset_count")
        require(isinstance(m75.get("session_id"), str) and
                bool(m75["session_id"]), "missing session identity")
    if m78 is None:
        unknown.append("M78 actual Host profile and C63 enablement")
    else:
        require(m78.get("invalid_config") is False, "invalid M78 profile")
        if expected_profile is not None:
            require(m78.get("config_profile") == expected_profile,
                    "M78 profile differs from declared mode")
        if m75:
            require(m78.get("host_pid") == pid and
                    m78.get("session_id") == m75["session_id"] and
                    str(m78.get("device_id")) == str(m75.get("device_id")),
                    "M78 and M75 Host identity mismatch")
    if m85:
        if m75:
            require(m85.get("host_pid") == pid and
                    m85.get("session_id") == m75["session_id"],
                    "M85 and M75 Host identity mismatch")
        typed = {}
        for v in ("v3", "v4", "v5"):
            for phase in ("pre", "post"):
                k = v + "_" + phase
                typed[k] = nonnegative(m85.get(k), "M85 " + k)
        if m75:
            require(sum(typed.values()) <= routes["direct"],
                    "M85 executed subtype count exceeds Direct Draws")
    else:
        typed = None
        unknown.append("M85 bounded executed v3/v4/v5 subtype; Direct alone is not v5")
    if c63:
        require(c63["multi"] + c63["singleton"] == c63["batches"] and
                c63["updates"] >= c63["batches"],
                "C63 batch/update arithmetic mismatch")
        if c63["batches"] == 0:
            require(c63["updates"] == 0 and c63["bytes"] == 0,
                    "zero C63 batches with nonzero updates")
    else:
        unknown.append("C63 successful Host-owned native Upload-v5 batches")
    if m78 and m78.get("c63_upload_v5") is False and c63:
        problems.append("C63 summary exists despite M78 reporting profile C63 off")
    if m78 and m78.get("c63_upload_v5") is True and c63 is None:
        unknown.append("C63 enabled by profile but no successful-batch summary present")

    stage_fields = (
        "discard_map_calls", "discard_descriptor_bytes",
        "staging_alloc_requests", "staging_requested_bytes", "staging_checks",
        "staging_texture_checks", "staging_buffer_checks",
        "staging_other_checks", "soft_flush_requests",
        "explicit_flush_requests", "fence_wait_calls",
        "fence_wait_qpc_ticks"
    )
    up_fields = (
        "up_draw_calls", "up_requested_bytes", "up_vb_bytes",
        "up_ib_bytes", "swvp_up_calls"
    )
    s3 = data["s3"]
    s3_epochs = []
    if s3:
        if not m75:
            unknown.append("S3 export session hash uncorrelated: M75 receipt missing")
        expected_token = session_token(m75["session_id"]) if m75 else None
        seen = set()
        for row in s3:
            epoch = nonnegative(row.get("device_epoch"), "S3 device_epoch")
            require(epoch not in seen, "duplicate S3 epoch (double count)")
            seen.add(epoch)
            require(row.get("s1_c62_sha256") == C62_SHA and
                    row.get("s1_m79_manifest_sha256") == M79_SHA,
                    "mixed S1/C62/M79 DXVK identity")
            if m75:
                require(row.get("pid") == pid and
                        row.get("host_session") == expected_token,
                        "S3 loaded DXVK is not same M75 Host process/session")
                require(epoch <= resets, "S3 epoch beyond M75 Reset count")
            for key in stage_fields + up_fields + (
                    "qpc_frequency", "observer_stage_on", "observer_up_on"):
                nonnegative(row.get(key), "S3 " + key)
            require(row["observer_stage_on"] in (0, 1) and
                    row["observer_up_on"] in (0, 1), "invalid S3 observer flags")
            require(row["staging_checks"] ==
                    row["staging_texture_checks"] +
                    row["staging_buffer_checks"] +
                    row["staging_other_checks"], "S3 staging origin mismatch")
            require(row["up_requested_bytes"] ==
                    row["up_vb_bytes"] + row["up_ib_bytes"],
                    "S3 requested UP byte partition mismatch")
            require(row["swvp_up_calls"] <= row["up_draw_calls"],
                    "S3 SWVP UP attribution exceeds total")
            if row["observer_stage_on"]:
                require(row["qpc_frequency"] > 0, "S3 enabled but no QPC clock")
            s3_epochs.append(row)
        s3_epochs.sort(key=lambda x: x["device_epoch"])
        require([x["device_epoch"] for x in s3_epochs] ==
                list(range(s3_epochs[-1]["device_epoch"] + 1)),
                "gap in available S3 Reset epochs")
        if m75 and len(s3_epochs) != resets + 1:
            unknown.append("S3 incomplete Reset epoch coverage")
    else:
        unknown.append("S3 official 2.6.1 V8/V9 observer (usually OFF for timing)")
    for status in data["capture"]:
        if status["result"] != 0:
            problems.append("M84 quiescent capture returned non-OK")
    if s3_epochs and len(data["capture"]) != len(s3_epochs):
        unknown.append("M84 epoch-to-capture reason attribution incomplete")
    if s3_epochs and m75 and len(s3_epochs) == resets + 1:
        require(all(x["observer_stage_on"] == s3_epochs[0]["observer_stage_on"]
                    and x["observer_up_on"] == s3_epochs[0]["observer_up_on"]
                    for x in s3_epochs), "S3 observer switch changed across epochs")

    def aggregate(keys, toggle):
        if not s3_epochs or not all(row[toggle] == 1 for row in s3_epochs):
            return {k: None for k in keys}
        if m75 and len(s3_epochs) != resets + 1:
            return {k: None for k in keys}
        return {k: sum(row[k] for row in s3_epochs) for k in keys}

    stage = aggregate(stage_fields, "observer_stage_on")
    up = aggregate(up_fields, "observer_up_on")
    if stage["fence_wait_qpc_ticks"] is not None:
        frequencies = {x["qpc_frequency"] for x in s3_epochs}
        require(len(frequencies) == 1 and next(iter(frequencies)) > 0,
                "incompatible DXVK QPC clocks")
        fence_ms = 1000.0 * stage["fence_wait_qpc_ticks"] / next(iter(frequencies))
    else:
        fence_ms = None
    if stage["staging_alloc_requests"] is None:
        unknown.append("effective DXVK staging/DISCARD/fence requests and wait time")
    if up["up_draw_calls"] is None:
        unknown.append("SWVP per-Draw bound VB/IB UP CPU copy requests")
    unknown.extend([
        "actual Host CreateDevice BehaviorFlags (SWVP/HWVP/MT) not logged",
        "Host lookup/preflight/recording CPU nested wall time not logged",
        "Vulkan queue submit and GPU completion times not logged",
        "per-frame attribution, queue age and presented P99 not logged",
        "all Client API Unlocks and all scalar resource copies not covered by C63",
    ])
    return {
        "schema": "ldb.s3.m90.path-attribution.v1",
        "analysis_scope": "single Host session, quiescent counters; no FPS inference",
        "log_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        "profile": m78.get("config_profile") if m78 else None,
        "session_id": m75["session_id"] if m75 else None,
        "host_pid": pid if m75 else None,
        "route": ({
            **routes, "executed_draws": m75["executed_draws"],
            "resets": resets,
            "duplicate_uid_count": m75["duplicate_uid_count"],
            "different_device_draws": m75["different_device_draws"]
        } if m75 else None),
        "native_executed_subtypes": typed,
        "c63": {
            "enabled_by_m78": m78.get("c63_upload_v5") if m78 else None,
            "successful_batch_summary": c63,
            "zero_batches_scope": (
                "Only zero completed C63 Host-owned Upload-v5 batches; "
                "does NOT exclude scalar Lock/Unlock, DXVK staging, "
                "SWVP Draw UP copy, or synchronization."
                if c63 and c63["batches"] == 0 else None
            )
        },
        "dxvk261": {
            "reset_epoch_count_seen": len(s3_epochs),
            "stage_requests": stage,
            "bound_up_requests": up,
            "original_fence_wait_ms_cumulative": fence_ms,
            "original_fence_wait_ms_is_nested": True,
            "counters_are_not_gpu_completion_or_present": True,
        },
        "m74_hotpath_text_lines": hotlog,
        "problems": problems,
        "unknowns": unknown,
        "missing_nested_cpu_times_ms": {
            "host_resource_resolve": None,
            "host_preflight": None,
            "dxvk_apply": None,
            "vulkan_submit": None,
            "presented_p99": None,
        }
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-log", action="append", type=Path, required=True)
    parser.add_argument("--expected-profile", choices=("A", "B", "C"))
    parser.add_argument("--expect-quiet", action="store_true",
                        help="Reject M74 per-Draw log records in M90 field data.")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        report = review_logs(args.host_log, args.expected_profile,
                             args.expect_quiet)
    except (EvidenceError, OSError) as exc:
        parser.exit(2, str(exc) + "\n")
    content = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(content, encoding="utf-8")
    else:
        print(content, end="")


if __name__ == "__main__":
    main()

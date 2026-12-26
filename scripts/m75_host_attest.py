#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 independent parser of genuine x64 Host M75 shutdown route receipts.

A user-provided declared route or profile name is NOT proof of Host execution.
"""
import hashlib
import json
import re
from pathlib import Path

PATTERN = re.compile(r"\bM75_ROUTE_SESSION[ \t]+({[^\r\n]+})")
SCHEMA = "ldb.m75.host-route.v1"
REQUIRED = ("direct", "native_scalar", "generic_scalar", "executed_draws",
            "duplicate_uid_count", "different_device_draws", "reset_count")

class HostReceiptError(ValueError):
    pass

def demand(ok, msg):
    if not ok:
        raise HostReceiptError(msg)

def parse_raw_log(raw):
    matches = PATTERN.findall(raw)
    demand(len(matches) == 1, "must have exactly one graceful M75_ROUTE_SESSION receipt")
    try:
        payload = json.loads(matches[0])
    except json.JSONDecodeError as e:
        raise HostReceiptError("invalid raw M75 Host route JSON") from e
    demand(isinstance(payload, dict) and payload.get("schema") == SCHEMA and
           payload.get("source") == "bounded_session_summary",
           "wrong M75 real Host schema or provenance")
    mode = payload.get("observer_mode")
    demand(mode in ("off", "summary"), "missing M75 observer-mode identity")
    demand(isinstance(payload.get("session_id"), str) and
           payload["session_id"].strip(), "empty Host session GUID")
    demand(type(payload.get("host_pid")) is int and
           0 < payload["host_pid"] < 2**32, "invalid x64 Host PID")
    demand(isinstance(payload.get("device_id"), str) and
           payload["device_id"] not in ("", "0"), "invalid real D3D9 device")
    for key in REQUIRED:
        demand(type(payload.get(key)) is int and payload[key] >= 0,
               "invalid M75 counter: " + key)
    demand(payload["executed_draws"] > 0, "no executed Host Draws")
    count = sum(payload[x] for x in ("direct", "native_scalar", "generic_scalar"))
    demand(count == payload["executed_draws"], "Host Draw route totals do not reconcile")
    demand(payload["duplicate_uid_count"] == 0 and
           payload["different_device_draws"] == 0,
           "UID order or device identity conflict in real Host execution")
    count_reset = payload["reset_count"]
    demand(type(payload.get("reset_overflow")) is bool and
           payload["reset_overflow"] is False and
           count_reset <= 16 and
           payload.get("reset_epochs") == list(range(count_reset + 1)),
           "Host Reset epoch list malformed/overflowed")
    if mode == "summary":
        u0, u1 = payload.get("first_draw_uid"), payload.get("last_draw_uid")
        demand(type(u0) is int and type(u1) is int and 0 <= u0 <= u1,
               "expanded Host Draw UID range absent/out of order")
    else:
        demand("first_draw_uid" not in payload and
               "last_draw_uid" not in payload,
               "observer OFF unexpectedly emitted expanded fields")
    return payload

def validate_attested_route(run, host_log_path):
    path = Path(host_log_path)
    demand(path.is_file() and path.stat().st_size < 80_000_000,
           "missing, truncated or oversized original x64 Host log")
    original = path.read_bytes()
    raw = original.decode("utf-8", errors="replace")
    receipt = parse_raw_log(raw)
    demand(not re.search(r"\bM73_(?:SCALAR_ROUTE|DIRECT_ROUTE)_", raw),
           "per-Draw M73 text logging invalidates a performance capture")
    for field in ("session_id", "host_pid", "device_id", "observer_mode"):
        demand(run.get(field) == receipt.get(field),
               "M75 Host-log-to-capture identity mismatch: "+field)
    declared=run.get("route")
    demand(isinstance(declared,dict), "missing original route counters")
    for field in ("source", "direct", "native_scalar", "generic_scalar",
                  "executed_draws", "duplicate_uid_count", "reset_epochs"):
        demand(declared.get(field) == receipt.get(field),
               "real Host execution contradicts declared route: "+field)
    demand(receipt["different_device_draws"] == 0, "Host used multiple devices")
    profile = run.get("expected_profile")
    if profile is not None:
        demand(profile in ("scalar-v5", "direct-v3-v5", "compat"),
               "unrecognized M76 profile name")
        demand((receipt["direct"] == 0) if profile != "direct-v3-v5"
               else (receipt["direct"] > 0),
               "profile selection did not produce expected real Host route")
    return {"source": "raw_m75_host_log",
            "sha256": hashlib.sha256(original).hexdigest(),
            "session_id": receipt["session_id"],
            "host_pid": receipt["host_pid"],
            "device_id": receipt["device_id"],
            "observer_mode": receipt["observer_mode"],
            "executed_draws": receipt["executed_draws"],
            "direct": receipt["direct"],
            "native_scalar": receipt["native_scalar"],
            "generic_scalar": receipt["generic_scalar"],
            "reset_count": receipt["reset_count"],
            "first_draw_uid": receipt.get("first_draw_uid"),
            "last_draw_uid": receipt.get("last_draw_uid")}

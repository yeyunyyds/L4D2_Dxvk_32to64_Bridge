#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent S4 first-UID witness to actual pinned S2 native negative join.

The existing physical audit is the authority. New JSONL must be accompanied by
a separate capture receipt, both exact SHA bound to the original artifacts.
Does not claim game readiness or first-blocked causal root.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

from s4_ipc1_first_blocked_witness import SCHEMA as WITNESS_SCHEMA, classify
from s4_ipc1_s2_default96_unpaced_late_watchdog_gate import (
    SOURCE_COMMIT, SOURCE_RUN, audit as original_audit,
)
from s4_ipc1_s2_stalled_linked_negative_audit import one

SCHEMA = "ldb.s4.ipc1.actual-default96-first-uid-join.v1"

def require(condition, description):
    if not condition:
        raise ValueError(description)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def join(pair, logs, witness_path, capture_receipt_path):
    physical = original_audit(pair, logs)
    require(physical["status"] == "SOURCE_BOUND_REAL_DEFAULT96_UNPACED_LATE_105S_NONPROGRESS",
            "original S2 evidence was not physically authenticated")
    witness_raw = witness_path.read_bytes()
    capture_raw = capture_receipt_path.read_bytes()
    receipt = json.loads(capture_raw)
    require(type(receipt) is dict, "invalid capture receipt")
    required = {
        "schema": SCHEMA,
        "source_s2_run": SOURCE_RUN,
        "source_s2_commit": SOURCE_COMMIT,
        "session_guid_sha256": physical["actual_GUID_sha256"],
        "client_log_sha256": physical["actual_Client_log_sha256"],
        "host_log_sha256": physical["actual_Host_log_sha256"],
        "pristine_client32_sha256": physical["original_PE_sha256"]["client32"],
        "pristine_host64_sha256": physical["original_PE_sha256"]["host64"],
        "witness_jsonl_sha256": sha(witness_raw),
        "watchdog_seconds": 105,
        "player_ready": False,
        "fps_eligible": False,
    }
    for field, expected in required.items():
        require(receipt.get(field) == expected,
                "source-bound native capture receipt mismatch: " + field)
    require(receipt.get("original_transport_seven_unchanged") is True,
            "capture is not asserted to use pinned original transport")
    lines = witness_raw.decode("utf-8").splitlines()
    require(lines and all(line.strip() for line in lines),
            "empty or blank native witness lines")
    witnesses = [json.loads(line) for line in lines]
    result = classify(witnesses)
    guid = result["session_guid"].lower()
    require(re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}",guid) is not None,
            "invalid actual session GUID")
    require(sha(guid.encode("ascii")) == physical["actual_GUID_sha256"],
            "witness event GUID not the original S2 native run")
    require(result["external_watchdog_observed"] is True,
            "original S2 run was watchdog-killed: witness did not record boundary")
    # Refuse an unproven UID. Host log UIDs are only a positive subset; the first
    # blocked UID may not have reached the Host, and must not be invented.
    require(result["first_blocked_uid"] in physical["Host_seen_original_UIDs"] or
            receipt.get("unconsumed_uid_from_original_client_source_trace") ==
            result["first_blocked_uid"],
            "UID absent from Host source events and unproven by Client original trace")
    require(receipt.get("native_client_pid") == result["pid_client32"] and
            receipt.get("native_host_pid") == result["pid_host64"],
            "native PID receipt does not match first-UID records")
    # A capture receipt from S2/M still needs independent provenance review.
    # Joining JSON to original hashes is an internal identity check only:
    # no cryptographic proof that the new event JSON was produced by the DLL.
    return {
        "schema": SCHEMA,
        "status": "SOURCE_IDENTITY_JOINED_EVENT_CONTENT_UNATTESTED",
        "s2_run": SOURCE_RUN, "s2_commit": SOURCE_COMMIT,
        "original_source_status": physical["status"],
        "physical_client_sha256": physical["actual_Client_log_sha256"],
        "physical_host_sha256": physical["actual_Host_log_sha256"],
        "witness_sha256": sha(witness_raw),
        "capture_receipt_sha256": sha(capture_raw),
        "first_uid": result["first_blocked_uid"],
        "witness": result,
        "source_binary_log_identity_joined": True,
        "native_event_emission_independently_proven": False,
        "first_blocked_causal_root_proven": False,
        "transport_recovery_proven": False,
        "fps_eligible": False, "player_ready": False,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair-dir", type=Path, required=True)
    parser.add_argument("--logs-dir", type=Path, required=True)
    parser.add_argument("--witness-jsonl", type=Path, required=True)
    parser.add_argument("--capture-receipt", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    try:
        result = join(a.pair_dir, a.logs_dir, a.witness_jsonl, a.capture_receipt)
        rc = 0
    except (OSError, ValueError, KeyError, UnicodeDecodeError, TypeError) as exc:
        result = {"schema": SCHEMA, "status": "FAIL_CLOSED", "reason": str(exc),
                  "fps_eligible": False, "player_ready": False}
        rc = 2
    a.out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n",encoding="utf-8")
    print(result["status"])
    return rc

if __name__ == "__main__":
    raise SystemExit(main())

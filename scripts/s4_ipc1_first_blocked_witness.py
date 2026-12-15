#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4: conservative first-blocked-command witness classifier (diagnostics only).

Accepts independently captured JSONL emitted by Client32 and Host64.
It does NOT infer a causal deadlock from absent events or cross-PID clocks.
"""
import argparse
import json
from pathlib import Path

SCHEMA = "ldb.s4.ipc1.first-blocked-witness.v1"
CLIENT = ("CLIENT_DATA_WRITTEN", "CLIENT_HEADER_PUBLISHED", "CLIENT_CREDIT_RECEIVED")
HOST = ("HOST_HEADER_OBSERVED", "HOST_DATA_CONSUMED", "HOST_CREDIT_RELEASED")
STAGES = (
    "CLIENT_DATA_WRITTEN",
    "CLIENT_HEADER_PUBLISHED",
    "HOST_HEADER_OBSERVED",
    "HOST_DATA_CONSUMED",
    "HOST_CREDIT_RELEASED",
    "CLIENT_CREDIT_RECEIVED",
)
ROLES = {"client32": set(CLIENT), "host64": set(HOST)}
ORDER = {name: n for n, name in enumerate(STAGES)}

def fail(message):
    raise ValueError(message)

def classify(rows):
    if not rows:
        fail("no native witnesses")
    session = None
    pids = {}
    clocks = {}
    seen = set()
    uids = set()
    cursor = {}
    watchdog = False
    terminated_client = False
    last_stage_by_role = {}
    for row in rows:
        if not isinstance(row, dict):
            fail("non-object JSONL record")
        required = ("schema", "session_guid", "role", "pid", "uid", "event", "mono_ns", "data_pos")
        if any(k not in row for k in required):
            fail("missing required original-process witness field")
        if row["schema"] != SCHEMA:
            fail("wrong schema")
        if not isinstance(row["session_guid"], str) or not row["session_guid"].strip():
            fail("empty session")
        if session is None:
            session = row["session_guid"]
        if session != row["session_guid"]:
            fail("mixed native sessions")
        role, event = row["role"], row["event"]
        if role not in ROLES:
            fail("invalid process role")
        pid, uid, stamp, pos = (row[k] for k in ("pid", "uid", "mono_ns", "data_pos"))
        if any(type(x) is not int or x < 0 for x in (pid, uid, stamp, pos)) or pid == 0:
            fail("invalid native integer or cursor")
        if role in pids and pids[role] != pid:
            fail("role PID changed")
        pids[role] = pid
        if role in clocks and stamp <= clocks[role]:
            fail("non-monotonic per-PID native clock")
        clocks[role] = stamp
        if role == "client32" and terminated_client:
            fail("client event recorded after external watchdog")
        if event == "EXTERNAL_WATCHDOG":
            if watchdog or role != "client32":
                fail("invalid or duplicate watchdog")
            watchdog = True
            terminated_client = True
            continue
        if event not in ROLES[role]:
            fail("wrong event/role pairing")
        if role in last_stage_by_role and ORDER[event] <= last_stage_by_role[role]:
            fail("per-PID semantic event order reversed")
        last_stage_by_role[role] = ORDER[event]
        key = (role, uid, event)
        if key in seen:
            fail("replayed native witness")
        seen.add(key)
        uids.add(uid)
        if uid in cursor and cursor[uid] != pos:
            fail("same UID inconsistent data cursor")
        cursor[uid] = pos
    if len(pids) != 2 or pids["client32"] == pids["host64"]:
        fail("not a real two-PID evidence set")
    if len(uids) != 1:
        fail("multiple UID timelines: isolate the first blocked command")
    uid = next(iter(uids))
    stages = {event for _, u, event in seen if u == uid}
    # A later stage without its immediate predecessor means missing evidence.
    # Never fill holes from expectations of how transport 'must' operate.
    ordered = [stage for stage in STAGES if stage in stages]
    for stage in ordered:
        if ORDER[stage] and STAGES[ORDER[stage] - 1] not in stages:
            fail("missing causal predecessor witness: " + stage)
    last = ordered[-1] if ordered else "NONE"
    return {
        "schema": SCHEMA,
        "status": (
            "BOUNDED_WATCHDOG_EVENT_SET_COMPLETE_NOT_RECOVERY"
            if watchdog and last == STAGES[-1] else
            "BOUNDED_WATCHDOG_PARTIAL_NOT_CAUSAL_ROOT"
            if watchdog else
            "EVENT_SET_COMPLETE_NOT_TRANSPORT_PROOF"
            if last == STAGES[-1] else
            "PARTIAL_EVENT_SET_NOT_CAUSAL_ROOT"
        ),
        "session_guid": session, "first_blocked_uid": uid,
        "pid_client32": pids["client32"], "pid_host64": pids["host64"],
        "data_pos": cursor[uid], "last_proven_stage": last,
        "external_watchdog_observed": watchdog,
        "required_event_set_complete": last == STAGES[-1],
        "native_binary_log_sha_attested": False,
        "transport_recovery_proven": False,
        "permanent_deadlock_proven": False, "original_retry_exhaustion_proven": False,
        "header_publication_failure_proven": False,
        "fps_eligible": False, "player_ready": False,
        "cross_pid_clock_offsets_known": False,
    }

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--jsonl", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    try:
        lines = [line for line in args.jsonl.read_text(encoding="utf8").splitlines() if line.strip()]
        result = classify([json.loads(line) for line in lines])
        rc = 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        result = {"schema": SCHEMA, "status": "FAIL_CLOSED", "reason": str(exc),
                  "fps_eligible": False, "player_ready": False}
        rc = 2
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8")
    print(result["status"])
    return rc

if __name__ == "__main__":
    raise SystemExit(main())

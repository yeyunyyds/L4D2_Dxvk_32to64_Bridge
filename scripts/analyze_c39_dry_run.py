#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C40 conservative offline readout of C39 default-off, non-suppressing Client logs.

Require two cumulative snapshots from ONE Client log. Counts are syntactic
window-local repetitions, never safely removable commands or estimated FPS.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

MARKER = "LDB C39 native dry-run "
COUNTERS = ("attempts", "successful", "failed", "render_state",
            "same", "changed", "uid_gaps", "draw", "other",
            "capacity", "device_changes")
POLICY = ("all_responses", "redundant_switch")
FIELDS = COUNTERS + POLICY


def parse_line(line: str) -> dict[str, int] | None:
    if MARKER not in line:
        return None
    payload = line.split(MARKER, 1)[1]
    fields = {}
    for key, val in re.findall(r"\b([a-z_]+)=(\d+)\b", payload):
        if key in fields:
            raise ValueError("C40 duplicate field: " + key)
        fields[key] = int(val)
    missing = set(FIELDS) - set(fields)
    if missing:
        raise ValueError("C40 incomplete snapshot; missing: " + ",".join(sorted(missing)))
    if fields["successful"] + fields["failed"] != fields["attempts"]:
        raise ValueError("C40 attempted/successful/failed mismatch")
    if (fields["same"] + fields["changed"] > fields["render_state"] or
            fields["render_state"] + fields["draw"] + fields["other"] != fields["successful"]):
        raise ValueError("C40 inconsistent native action totals")
    if any(fields[k] not in (0, 1) for k in POLICY):
        raise ValueError("C40 invalid runtime policy")
    return {k: fields[k] for k in FIELDS}


def analyze(content: str) -> dict:
    rows = [item for line in content.splitlines() if (item := parse_line(line)) is not None]
    if len(rows) < 2:
        raise ValueError("C40 requires two complete C39 snapshots from one Client log")
    earlier, later = rows[-2:]
    if any(later[k] < earlier[k] for k in COUNTERS) or later["attempts"] == earlier["attempts"]:
        raise ValueError("C40 counter reset or mixed sessions; provide a single continuous Client log")
    if any(earlier[k] != later[k] for k in POLICY):
        raise ValueError("C40 policy changed inside comparison window")
    delta = {k: later[k] - earlier[k] for k in COUNTERS}
    if (delta["successful"] + delta["failed"] != delta["attempts"] or
            delta["same"] + delta["changed"] > delta["render_state"] or
            delta["render_state"] + delta["draw"] + delta["other"] != delta["successful"]):
        raise ValueError("C40 inconsistent snapshot delta; possible mixed processes")
    if delta["render_state"] == 0:
        ratio = None
    else:
        ratio = (delta["same"] + delta["changed"]) / delta["render_state"]
    if later["all_responses"]:
        reply = "Host per-command HRESULT responses enabled: dropping calls is prohibited"
    else:
        reply = "Host per-command HRESULT replies disabled in this interval; other safety gates remain unproven"
    return {
        "schema": "ldb-c40-c39-readout-v1",
        "source": "one Client log, last two complete cumulative diagnostic snapshots",
        "native_submissions_in_window": delta["attempts"],
        "counts": delta,
        "observed_window_local_repetition_fraction": ratio,
        "effective_options": {
            "sendAllServerResponses": bool(later["all_responses"]),
            "eliminateRedundantSetterCalls": bool(later["redundant_switch"]),
        },
        "reply_policy_interpretation": reply,
        "important_caveats": [
            "A repeated write is a syntactic opportunity, NOT a proven legal suppression.",
            "The observer only covers the eight native commands, not generic/uploader/getters.",
            "A generic/upload command without visibility can invalidate draw-boundary semantics.",
            "The existing redundant-setter switch may already suppress some same-value calls before sampling.",
            "Diagnostic-ON counters do not measure frame latency, CPU busy time, GPU cost or FPS gains.",
        ],
        "safe_elimination_proven": False,
        "commands_authorized_to_suppress": 0,
        "recommended_next_action": "validate reply/StateBlock/local validation and matched scene before any runtime suppression"
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("client_log", type=Path, help="one unmerged C39-enabled Client log")
    args = p.parse_args()
    print(json.dumps(analyze(args.client_log.read_text(encoding="utf-8", errors="replace")), indent=2))


if __name__ == "__main__":
    main()

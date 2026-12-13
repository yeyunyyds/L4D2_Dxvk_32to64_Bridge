#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M105 independent, fail-closed *source-only* production seam audit.

Checks exact M-owned source revision plus high-risk static ordering boundaries.
Not a proof of runtime behaviour, original resource registration, or FPS.
"""
import argparse
import hashlib
import json
from pathlib import Path

FILES = {
    "typed_client": "experiments/ipc-3.0/direct-span/m105_original_typed_bridge_methods.inl",
    "source_receipts": "experiments/ipc-3.0/direct-span/m105_source_resource_receipts.h",
    "host_dispatch": "experiments/ipc-3.0/direct-span/m105_host_original_queue_dxvk_dispatch.h",
    "uid_receipt": "experiments/ipc-3.0/direct-span/m105_pscs_original_uid_receipt.h",
}
# Only high-risk invariants; do not mistake syntactic presence for dynamic proof.
RULES = {
    "typed_client": [
        ("opt_in", "LDB_M105_EXPERIMENTAL_QUEUE_HOOK"),
        ("original_lock", "std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex)"),
        ("typed_preflight", "preflightBatch("),
        ("source_uid", "const uint64_t uidStart="),
        ("original_seq", "m105WriterQueueSequence()"),
        ("pool_reserve", "m105ReserveOriginal("),
        ("typed_append", "appendBatchAuthorized("),
        ("source_receipt", "writePrefix("),
        ("original_fifo_publish", "m105PublishOriginal("),
        ("uid_commit", "s_cmdUID+=count"),
    ],
    "source_receipts": [
        ("retirement_fence", "beginRetire("),
        ("confirmed_retirement", "confirmedRetire("),
        ("existing_resource_lookup", "resolveExisting("),
    ],
    "host_dispatch": [
        ("original_loan", "const ldb_m105_provenance::Borrowed& originalBorrowed"),
        ("uid_oracle", "originalUid("),
        ("v2_consume", "HostDxvkV2::consume("),
        ("no_second_queue", "no second CAS, queue, credit"),
    ],
    "uid_receipt": [
        ("lease_identity", "originalLeaseId("),
        ("physical_borrow", "inline bool borrow("),
        ("ordinal_uid_oracle", "inline bool originalUid("),
    ],
}
# Source-only check of key ordering: original writer lock -> preflight ->
# UID snapshot -> reserve -> encode -> publish -> UID commit.
ORDER = ("original_lock", "typed_preflight", "source_uid",
         "pool_reserve", "typed_append", "source_receipt",
         "original_fifo_publish", "uid_commit")

def audit(root: Path, expected: dict) -> dict:
    if not isinstance(expected, dict) or set(expected) != set(FILES):
        raise ValueError("must pin SHA256 of all four original source files")
    result = {"schema": "ldb.s4.m105-source-seam-audit.v1",
              "source_only": True, "actual_game_runtime_verified": False,
              "physical_display_p99_ms": None, "files": {}, "failures": []}
    for key, rel in FILES.items():
        path = root / rel
        try:
            raw = path.read_bytes()
        except OSError:
            result["failures"].append(key + ": source missing")
            continue
        digest = hashlib.sha256(raw).hexdigest()
        if not isinstance(expected[key], str) or len(expected[key]) != 64 or digest != expected[key]:
            result["failures"].append(key + ": unapproved source drift")
        txt = raw.decode("utf-8", errors="strict")
        positions = {}
        for label, needle in RULES[key]:
            where = txt.find(needle)
            if where < 0:
                result["failures"].append(key + ": absent " + label)
            positions[label] = where
        if key == "typed_client":
            located = [positions[k] for k in ORDER]
            if any(p < 0 for p in located) or located != sorted(located):
                result["failures"].append("typed_client: source step order changed")
            if "if(!originalBlock ||" in txt:
                result["failures"].append("typed_client: native seq0 rejected")
            if "if(originalBlock==UINT64_MAX)" not in txt:
                result["failures"].append("typed_client: seq wrap guard missing")
            if "firstUidOut=first" not in txt:
                result["failures"].append("typed_client: original uid handoff missing")
        result["files"][key] = {"path": rel, "sha256": digest,
                                "tokens": positions}
    result["status"] = "SOURCE_ONLY_PASS" if not result["failures"] else "FAIL_CLOSED"
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True,
                        help="exact M branch checkout, NOT game source runtime proof")
    parser.add_argument("--sha-manifest", type=Path, required=True,
                        help="JSON map of four file names to exact SHA256")
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    try:
        expected = json.loads(a.sha_manifest.read_text(encoding="utf-8"))
        report = audit(a.checkout, expected)
    except (OSError, ValueError, UnicodeError) as exc:
        report = {"schema": "ldb.s4.m105-source-seam-audit.v1",
                  "source_only": True, "status": "FAIL_CLOSED",
                  "failures": [str(exc)], "actual_game_runtime_verified": False,
                  "physical_display_p99_ms": None}
    a.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(report["status"], *report.get("failures", []), sep="\n")
    return 0 if report["status"] == "SOURCE_ONLY_PASS" else 2

if __name__ == "__main__":
    raise SystemExit(main())

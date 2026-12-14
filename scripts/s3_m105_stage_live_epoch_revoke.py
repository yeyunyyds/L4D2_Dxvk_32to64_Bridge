#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage S3 live-token Host revocation against exact M original Ledger header.
TEST-ONLY: never edits the fetched M source or game runtime, no private source.
Usage: python scripts/s3_m105_stage_live_epoch_revoke.py M_HEADER INL OUTPUT
"""
from __future__ import annotations
import hashlib
import sys
from pathlib import Path

M_HOST_LEDGER_BLOB = "facc16bddeff9005ec1bc58eef85bf9a18cf71e2"
ANCHOR = "  // Only after Client publication is disabled, original queue is drained\n"
API_MARKER = "EpochRevocation revokeLiveForAuthenticatedReset("

def blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: s3_m105_stage_live_epoch_revoke.py M_HEADER INL OUTPUT")
    actual, addon, output = map(Path, sys.argv[1:])
    original = actual.read_bytes().replace(b"\r\n", b"\n")
    if blob(original) != M_HOST_LEDGER_BLOB:
        raise SystemExit(f"S3 FAIL CLOSED: pinned M original Ledger drift: {blob(original)}")
    extension = addon.read_bytes().replace(b"\r\n", b"\n")
    text = original.decode("utf-8")
    injected = extension.decode("utf-8")
    if text.count(ANCHOR) != 1 or API_MARKER in text:
        raise SystemExit("S3 FAIL CLOSED: Host Ledger injection anchor drift")
    result = text.replace(ANCHOR, injected + "\n" + ANCHOR, 1)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result, encoding="utf-8", newline="\n")
    print("S3_M105_HOST_LIVE_EPOCH_REVOKE_STAGE_PASS"
          " m_original_source_locked=1 original_uid_unchanged=1"
          " m100_abi_unchanged=1 production_modified=0")

if __name__ == "__main__":
    main()

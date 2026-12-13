#!/usr/bin/env python3
"""S2 strict source-locked minimal original-game M105 Client resource HRESULT guard.

M owns original CreateDevice/source callbacks, ABI, old Writer lock, old UID,
and original Bridge_Response. This tool NEVER edits M's source in place, and
does not alter original command/wire/session/Host. M can choose to stage this
small correction into its own source-locked Native+C53 build.

The actual M-owned original source is imported by GitHub CI from the M
research branch, then checked against the exact original *git blob* hash.
Fail closed on upstream edits so this cannot silently patch a new structure.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

# M current authenticated old Client source, NOT S2's older frozen blob.
ORIGINAL_M_RESOURCE_BLOB = "ca68197cb82ccaba298c5373f84918dd774cdddc"
OLD_CREATE = """  if(FAILED(hr)) {
    OriginalBridge::pop_front();
    return hr;
  }
  void* raw=nullptr;"""
NEW_CREATE = """  if(hr!=S_OK) {
    OriginalBridge::pop_front();
    // A failed original Create legitimately returns its old HRESULT
    // without any ResourceToken. A non-S_OK *positive* response,
    // including S_FALSE, is an ambiguous Host registration and must
    // terminally fault this original Client epoch rather than creating
    // a token from a plausible-looking 64-byte receipt.
    if(SUCCEEDED(hr)) {
      poison();
      return D3DERR_DEVICELOST;
    }
    return hr;
  }
  void* raw=nullptr;"""
OLD_RETIRE = """  if(FAILED(hr)) {
    OriginalBridge::pop_front();poison();return false;
  }
  void* raw=nullptr;"""
NEW_RETIRE = """  if(hr!=S_OK) {
    // Retire is only verified by S_OK + the exact original 64-byte
    // token/UID/ordinal reply. Never release source tombstone for
    // S_FALSE or another non-S_OK success code.
    OriginalBridge::pop_front();poison();return false;
  }
  void* raw=nullptr;"""


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def overlay(raw: bytes) -> tuple[bytes, dict]:
    # All M source fingerprints on GitHub use Git object CRLF-normalization.
    # The returned bytes are canonical LF, suitable for CI's staged copy.
    raw = raw.replace(b"\r\n", b"\n")
    actual = git_blob(raw)
    if actual != ORIGINAL_M_RESOURCE_BLOB:
        raise ValueError(f"S2 M105 fail closed: original M source drift {actual}")
    src = raw.decode("utf-8")
    if src.count(OLD_CREATE) != 1 or src.count(OLD_RETIRE) != 1:
        raise ValueError("S2 M105 fail closed: expected exactly one original Create and Retire reply status gate")
    new = src.replace(OLD_CREATE, NEW_CREATE).replace(OLD_RETIRE, NEW_RETIRE)
    if "if(FAILED(hr)) {" in new:
        raise ValueError("S2 M105 fail closed: unexpected unconverted old successful HRESULT gate")
    if new.count("OriginalBridge::waitForCommand(") != src.count("OriginalBridge::waitForCommand("):
        raise ValueError("S2 M105 fail closed: old UID-correlated FIFO waits changed")
    if new.count("OriginalBridge::pop_front();") != src.count("OriginalBridge::pop_front();"):
        raise ValueError("S2 M105 fail closed: original reply ownership changed")
    if new.count("m105ApplyOriginalLifecycleReply(") != src.count("m105ApplyOriginalLifecycleReply("):
        raise ValueError("S2 M105 fail closed: changed original Host receipt apply points")
    if new.count("if(hr!=S_OK) {") != 2:
        raise ValueError("S2 M105 fail closed: not exactly two strict S_OK success gates")
    out = new.encode("utf-8")
    report = {
        "original_m_source_git_blob": actual,
        "staged_s2_source_git_blob": git_blob(out),
        "new_or_modified_ipc_queues": 0,
        "original_64B_reply_abi_unchanged": True,
        "old_UID_correlated_Fifo_waits_unchanged": True,
        "old_original_read_credit_pop_count_unchanged": True,
        "original_Create_legitimate_failed_hresult_preserved": True,
        "Create_positive_non_sok_forces_device_lost_and_poison": True,
        "Retire_positive_non_sok_blocks_tombstone_retirement": True,
        "original_game_installed": False,
    }
    return out, report


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    original = args.input.resolve()
    dest = args.output.resolve()
    if original == dest:
        raise ValueError("S2 refuses to mutate original M file in place")
    data, report = overlay(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("M105_S2_ORIGINAL_LIFECYCLE_STRICT_S_OK_OVERLAY_PASS")


if __name__ == "__main__":
    main()

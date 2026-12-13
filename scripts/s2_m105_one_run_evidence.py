#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 first-game-run evidence classifier; never asserts game frames from CI.

M owns original CreateDevice/S3/DXVK. S2 only summarizes already captured
original Client/Host logs from ONE unified player run, without requesting
separate tests. Strict marker-only evidence: no raw lines, private paths,
game commands or user identifiers are reproduced in JSON.

Usage:
  python scripts/s2_m105_one_run_evidence.py --input L4D2BridgeLogs.zip --output m105-evidence.json
  python scripts/s2_m105_one_run_evidence.py --input ./game-logs --output m105-evidence.json

Never automatically enable client.m105OriginalGameSession.
"""
from __future__ import annotations
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import re
import sys
import zipfile

# Source-locked names observed in M-owned original Client CreateDevice,
# Host handler and first genuinely accepted Host V2 block. Literal
# provenance markers, NOT an authenticated Host↔Client token proof.
EVENTS = {
    "host_offer_accepted": "M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED",
    "host_offer_declined": "M105_GAME_HOST_ORIGINAL_SESSION_DECLINED",
    "client_session_armed": "M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED",
    "client_legacy_declined": "M105_GAME_CLIENT_ORIGINAL_SESSION_DECLINED_LEGACY",
    "host_first_v2_accepted": "M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED",
}
RE = re.compile(r"(?<![A-Za-z0-9_])(?:" +
                "|".join(map(re.escape, EVENTS.values())) +
                r")(?![A-Za-z0-9_])")
INVERSE = {v: k for k, v in EVENTS.items()}
LOG_EXTENSIONS = {".log", ".txt", ".json", ".csv"}
MAX_SINGLE_BYTES = 24 * 1024 * 1024
MAX_TOTAL_BYTES = 160 * 1024 * 1024
MAX_ENTRIES = 1024
MAX_DEPTH = 1


class EvidenceError(ValueError):
    pass


def _readable(name: str) -> bool:
    return Path(name).suffix.lower() in LOG_EXTENSIONS and not (
        name.startswith("__MACOSX/") or "/__MACOSX/" in name
    )


def _decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    # Windows LDB logs may use UTF-8 BOM, UTF-8 or plain ASCII.
    return data.decode("utf-8-sig", errors="replace")


def _safe_label(index: int, name: str) -> str:
    # Do not place the original path or user's Windows username in JSON.
    return "entry_" + str(index) + "_" + Path(name).suffix.lower().lstrip(".")


def _iter_input(paths: list[Path]):
    seen = 0
    total = 0

    def add(data: bytes, name: str):
        nonlocal seen, total
        if not _readable(name):
            return None
        if len(data) > MAX_SINGLE_BYTES:
            raise EvidenceError("log entry exceeds size budget")
        seen += 1
        total += len(data)
        if seen > MAX_ENTRIES or total > MAX_TOTAL_BYTES:
            raise EvidenceError("unified log capture exceeds bounded budget")
        return _safe_label(seen, name), data

    def walk_zip(zipped: bytes | Path, depth: int):
        with zipfile.ZipFile(io.BytesIO(zipped) if isinstance(zipped, bytes)
                             else zipped) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = info.filename.replace("\\", "/")
                if info.file_size > MAX_SINGLE_BYTES:
                    if _readable(name):
                        raise EvidenceError("log entry exceeds size budget")
                    continue
                if name.lower().endswith(".zip"):
                    if depth >= MAX_DEPTH:
                        raise EvidenceError("nested ZIP depth exceeded")
                    raw = zf.read(info)
                    yield from walk_zip(raw, depth + 1)
                elif _readable(name):
                    result = add(zf.read(info), name)
                    if result is not None:
                        yield result

    for source in paths:
        if source.is_dir():
            for child in sorted(source.rglob("*")):
                if child.is_symlink() or not child.is_file():
                    continue
                if child.suffix.lower() == ".zip":
                    yield from walk_zip(child, 0)
                elif _readable(child.name):
                    if child.stat().st_size > MAX_SINGLE_BYTES:
                        raise EvidenceError("log entry exceeds size budget")
                    result = add(child.read_bytes(), child.name)
                    if result is not None:
                        yield result
        elif source.is_file():
            if source.suffix.lower() == ".zip":
                yield from walk_zip(source, 0)
            elif _readable(source.name):
                if source.stat().st_size > MAX_SINGLE_BYTES:
                    raise EvidenceError("log entry exceeds size budget")
                result = add(source.read_bytes(), source.name)
                if result is not None:
                    yield result
            else:
                raise EvidenceError("unsupported capture file type")
        else:
            raise EvidenceError("capture input not found")


def classify(capture: list[tuple[str, bytes]]) -> dict:
    total = Counter()
    per_file = []
    for label, raw in capture:
        counts = Counter(INVERSE[event.group()] for event in RE.finditer(_decode(raw)))
        if counts:
            total.update(counts)
            per_file.append({"log": label, "markers": {
                name: counts[name] for name in EVENTS if counts[name]
            }})
    has = lambda name: total[name] > 0
    evidence = [key for key in EVENTS if has(key)]
    missing = [key for key in (
        "host_offer_accepted", "client_session_armed", "host_first_v2_accepted"
    ) if not has(key)]
    concerns = []
    if has("client_session_armed") and not has("host_offer_accepted"):
        concerns.append("client_arm_without_captured_host_accept")
    if has("host_first_v2_accepted") and not has("client_session_armed"):
        concerns.append("host_v2_without_captured_client_arm")
    if (has("client_legacy_declined") and has("client_session_armed")) or (
        has("host_offer_declined") and has("host_offer_accepted")
    ):
        concerns.append("possibly_multiple_sessions_or_mixed_capture")
    if any(total[event] > 1 for event in (
        "host_offer_accepted", "client_session_armed", "host_first_v2_accepted"
    )):
        concerns.append("repeated_positive_markers_needs_session_correlation")
    if not evidence:
        tier = "no_m105_markers"
    elif has("host_offer_accepted") and has("client_session_armed") and (
            has("host_first_v2_accepted")):
        tier = "three_markers_present_not_proven_pixels"
    elif has("host_offer_accepted") and has("client_session_armed"):
        tier = "host_and_client_markers_no_first_v2"
    elif has("client_legacy_declined") and not (
            has("host_offer_accepted") or has("client_session_armed")):
        tier = "client_reported_legacy_decline"
    else:
        tier = "partial_marker_trace"

    return {
        "schema": "ldb.m105.s2.one-game-run-evidence.v1",
        "gameplay_proof": False,
        "pixel_equivalence_proof": False,
        "reset_recovery_proof": False,
        "fps_or_p99_proof": False,
        "note": ("Markers are non-cryptographic text evidence only. "
                 "Separate Client/Host files cannot establish global order "
                 "or identical build/session; never claim actual pixels."),
        "log_entries_examined": len(capture),
        "log_entries_with_m105_markers": len(per_file),
        "evidence_tier": tier,
        "counts": {key: total[key] for key in EVENTS},
        "missing_for_basic_marker_chain": missing,
        "review_flags": concerns,
        "per_log": per_file,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, action="append", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        if any(x.resolve() == args.output.resolve() for x in args.input):
            raise EvidenceError("refuse to replace input capture with report")
        report = classify(list(_iter_input(args.input)))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print("M105_S2_ONE_GAME_RUN_EVIDENCE_REPORT_WRITTEN " +
              report["evidence_tier"] +
              " marker_only=1 game_test_not_claimed=1")
        return 0
    except (OSError, EvidenceError, zipfile.BadZipFile) as e:
        print("M105_S2_ONE_GAME_RUN_EVIDENCE_FAIL " + type(e).__name__,
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

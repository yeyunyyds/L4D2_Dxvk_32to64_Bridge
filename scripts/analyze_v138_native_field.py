#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Paired, diagnostic-OFF real-game release gate. No inferred benchmarks."""
import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

SCENES = ("empty", "crowd-off", "crowd-on")
ARMS = ("stable", "rc")
FIELDS = ("mean_fps", "low1_fps", "p99_ms", "long50_per_min")
REQUIRED = ("pair", "arm", "scene", *FIELDS, "visual_ok", "live_crash")

def median(xs):
    return round(statistics.median(xs), 4)

def evaluate(rows):
    cells = defaultdict(dict)
    errors = []
    for row in rows:
        try:
            pair = str(row["pair"]).strip()
            arm = str(row["arm"]).strip()
            scene = str(row["scene"]).strip()
            if not pair or arm not in ARMS or scene not in SCENES:
                raise ValueError("bad pair, arm or scene")
            key = (scene, pair)
            if arm in cells[key]:
                raise ValueError("duplicate paired measurement")
            measurements = {k: float(row[k]) for k in FIELDS}
            if (any(not math.isfinite(v) or v < 0 for v in measurements.values())
                or measurements["mean_fps"] <= 0):
                raise ValueError("nonpositive FPS or negative measurement")
            measurements["visual_ok"] = row["visual_ok"].strip().lower() in ("true", "1", "yes")
            measurements["live_crash"] = row["live_crash"].strip().lower() in ("true", "1", "yes")
            measurements["exit_fault_recorded"] = row.get("exit_fault", "").strip().lower() in ("true", "1", "yes")
            cells[key][arm] = measurements
        except (KeyError, ValueError, TypeError) as exc:
            errors.append(f"invalid row: {exc}")
    reports = {}
    for scene in SCENES:
        pairs = [v for (s, _), v in cells.items() if s == scene]
        complete = [v for v in pairs if set(v) == set(ARMS)]
        if len(pairs) != len(complete):
            errors.append(f"{scene}: incomplete A/B pairing")
        if len(complete) < 3:
            errors.append(f"{scene}: need at least 3 paired runs, got {len(complete)}")
        ratios = [v["rc"]["mean_fps"] / v["stable"]["mean_fps"] - 1 for v in complete]
        p99_ratios = [v["rc"]["p99_ms"] / v["stable"]["p99_ms"]
                      for v in complete if v["stable"]["p99_ms"] > 0]
        low_ratios = [v["rc"]["low1_fps"] / v["stable"]["low1_fps"]
                      for v in complete if v["stable"]["low1_fps"] > 0]
        long_deltas = [v["rc"]["long50_per_min"] - v["stable"]["long50_per_min"]
                       for v in complete]
        if len(p99_ratios) != len(complete) or len(low_ratios) != len(complete):
            errors.append(f"{scene}: missing positive p99 or 1% Low baseline")
        if any(not v[a]["visual_ok"] or v[a]["live_crash"] for v in complete for a in ARMS):
            errors.append(f"{scene}: visual mismatch or live-session crash")
        reports[scene] = dict(
            paired_runs=len(complete),
            median_fps_gain_pct=round(100 * median(ratios), 2) if ratios else None,
            median_p99_ratio=median(p99_ratios) if p99_ratios else None,
            median_low1_ratio=median(low_ratios) if low_ratios else None,
            median_long50_delta_per_min=median(long_deltas) if long_deltas else None,
            positive_fps_pairs=sum(x > 0 for x in ratios),
            exit_fault_count=sum(v[a]["exit_fault_recorded"] for v in complete for a in ARMS),
        )
    heavy = reports["crowd-on"]
    if heavy["paired_runs"] >= 3:
        if heavy["median_fps_gain_pct"] is None or heavy["median_fps_gain_pct"] < 8:
            errors.append("high pressure: median FPS gain below +8% RC acceptance target")
        if heavy["positive_fps_pairs"] < (2 * heavy["paired_runs"] + 2) // 3:
            errors.append("high pressure: fewer than 2/3 of pairs improve mean FPS")
        if heavy["median_p99_ratio"] is None or heavy["median_p99_ratio"] > 1.0:
            errors.append("high pressure: median P99 frametime regresses")
        if heavy["median_low1_ratio"] is None or heavy["median_low1_ratio"] < 1.0:
            errors.append("high pressure: median 1% Low regresses")
    return dict(decision="FIELD_PASS" if not errors else "FIELD_NOT_APPROVED",
                high_pressure_primary=True, empty_scene_performance_secondary=True,
                exit_only_exception_nonblocking=True, scenes=reports, blockers=errors)

def selftest():
    data = []
    for scene in SCENES:
        for pair in range(3):
            for arm in ARMS:
                heavy = scene == "crowd-on"
                baseline = 30 if heavy else 100
                candidate = 35 if heavy else 90
                data.append(dict(pair=str(pair), arm=arm, scene=scene,
                                 mean_fps=str(baseline if arm == "stable" else candidate),
                                 low1_fps=str(25 if arm == "stable" else 28),
                                 p99_ms=str(46 if arm == "stable" else 40),
                                 long50_per_min="2", visual_ok="yes", live_crash="no"))
    assert evaluate(data)["decision"] == "FIELD_PASS"
    for row in data:
        if row["scene"] == "crowd-on" and row["arm"] == "rc":
            row["mean_fps"] = "30"
    assert evaluate(data)["decision"] == "FIELD_NOT_APPROVED"
    nan_case = [dict(row) for row in data]
    nan_case[0]["p99_ms"] = "NaN"
    assert evaluate(nan_case)["decision"] == "FIELD_NOT_APPROVED"
    infinity_case = [dict(row) for row in data]
    infinity_case[0]["long50_per_min"] = "Infinity"
    assert evaluate(infinity_case)["decision"] == "FIELD_NOT_APPROVED"
    print("V138_NATIVE_FIELD_GATE_SELFTEST_PASS synthetic_only=True")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv", nargs="?", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args()
    if args.self_test:
        selftest()
        return
    if not args.csv:
        p.error("CSV input is required")
    with args.csv.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not set(REQUIRED).issubset(set(reader.fieldnames or ())):
            raise SystemExit(f"missing columns: {set(REQUIRED) - set(reader.fieldnames or ())}")
        outcome = evaluate(reader)
    raw = json.dumps(outcome, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(raw, encoding="utf-8")
    print(raw)
    if outcome["decision"] != "FIELD_PASS":
        raise SystemExit(2)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4: independently validate paired Bridge evidence and quantify order bias.

Only consumes genuine runner artifacts; never manufactures timing, pixels or FPS.
Inconclusive performance is a successful evidence-analysis outcome.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

MODES = ("ordinary-host", "upload-v5", "merged-v5", "inplace-v5")
TIMED = MODES[1:]
DIRECT = "direct-draw-upload-v5"
MODES_M71 = MODES + (DIRECT,)
ORDERS = (list(MODES), list(reversed(MODES)), list(MODES))

class InvalidEvidence(ValueError):
    pass

def check(ok, message):
    if not ok:
        raise InvalidEvidence(message)

def finite(value, name, positive=False):
    check(type(value) in (float, int) and math.isfinite(value), name + " must be finite")
    check(value > 0 if positive else value >= 0, name + " out of range")
    return float(value)

def inspect_round(folder, reverse=False):
    raw_results = (folder / "c66-results.json").read_bytes()
    raw_perf = (folder / "c67-performance.json").read_bytes()
    rows, perf = json.loads(raw_results), json.loads(raw_perf)
    check(isinstance(rows, list) and len(rows) in (4, 5), "need four or five actual mode receipts")
    by_mode = {r.get("mode"): r for r in rows}
    modes = MODES_M71 if DIRECT in by_mode else MODES
    check(len(rows) == len(modes) and set(by_mode) == set(modes), "duplicate or absent mode receipt")
    expected_order = list(reversed(modes)) if reverse else list(modes)
    check(perf.get("execution_order") == expected_order, "unexpected mode order")
    check(perf.get("fps_claim") is False, "cannot interpret synthetic results as FPS")
    check(perf.get("valid_full_frame_parity") is True, "runner rejected pixel parity")
    check(perf.get("scheduling_diagnostic") is True, "missing C70 scheduling diagnostics")
    compare = perf.get("complete_host_flush_comparison")
    check(isinstance(compare, dict) and set(compare) == set(modes[1:]), "missing Host timing mode")
    hashes = []
    for mode in modes:
        r = by_mode[mode]
        check(r.get("success") is True and r.get("exit") == 0, mode + " failed")
        check(len(r.get("host_log_paths", [])) == 1 and
              len(r.get("host_session_paths", [])) == 1, mode + " not verified as Host process")
        enabled = mode != "ordinary-host"
        check(r.get("direct_pre_reset") is enabled and
              r.get("direct_post_reset") is enabled, mode + " v5 Reset receipt mismatch")
        merged = mode in ("merged-v5", "inplace-v5")
        check(r.get("c66_pre") is merged and r.get("c66_post") is merged,
              mode + " merge Reset receipt mismatch")
        inplace = mode == "inplace-v5"
        check(r.get("c68_pre") is inplace and r.get("c68_post") is inplace,
              mode + " in-place Reset receipt mismatch")
        # M71's fifth mode must really consume DXVK v3 resource Draws on both
        # sides of Reset. Old four-mode C70 artifacts carry no M71 field.
        if modes == MODES_M71:
            draw = r.get("m71_direct_draw")
            is_direct = mode == DIRECT
            check(isinstance(draw, dict) and draw.get("enabled") is is_direct,
                  mode + " missing M71 mode-gate receipt")
            if is_direct:
                check(type(draw.get("pre_reset_batches")) is int and
                      type(draw.get("post_reset_batches")) is int and
                      draw["pre_reset_batches"] >= 4 and draw["post_reset_batches"] >= 4 and
                      draw.get("c54_receiver") is True and
                      draw.get("c55_post_reset_receiver") is True,
                      "M71 real v3 Draw missing before/after Reset")
            else:
                check(draw.get("pre_reset_batches") == 0 and
                      draw.get("post_reset_batches") == 0 and
                      draw.get("c54_receiver") is False and
                      draw.get("c55_post_reset_receiver") is False,
                      "M71 direct Draw executed outside selected mode")
        frames = r.get("frames", {})
        check(isinstance(frames, dict) and set(frames) == set(map(str, range(8))),
              mode + " missing/duplicate cycle")
        frame_hashes = []
        for i in range(8):
            f = frames[str(i)]
            check(f.get("colored") == 4753 and f.get("uploads") == 19 and
                  isinstance(f.get("hash"), str) and len(f["hash"]) == 16 and
                  all(c in "0123456789abcdef" for c in f["hash"]),
                  mode + " invalid full-frame evidence")
            frame_hashes.append(f["hash"])
        hashes.append(frame_hashes)
        if enabled:
            batch = r.get("c63_summary")
            check(isinstance(batch, list) and len(batch) == 6 and
                  all(type(v) is int and v >= 0 for v in batch), mode + " invalid C63 summary")
            count, writes, size, multi, singleton, max_batch = batch
            check(writes == 152 and size == 736 and 8 <= count <= 24 and
                  multi + singleton == count and multi >= 4 and max_batch >= 2,
                  mode + " 152-write batch accounting failed")
            t = compare[mode]
            check(t.get("original_unlocks") == writes and t.get("host_batches") == count,
                  mode + " inconsistent C69 batch counts")
            total = finite(t.get("host_flush_total_ms"), mode + " complete Host ms")
            check(abs(total - finite(r.get("host_batch_total_ms"), mode + " receipt Host ms")) < 1e-5,
                  mode + " Host time disagrees with process receipt")
        else:
            check("c63_summary" not in r, "ordinary mode unexpectedly uses v5")
        if merged:
            m = r.get("c67_host_performance")
            pm = perf.get("host_c68" if inplace else "host")
            check(isinstance(m, dict) and m == pm, mode + " C67 process counters disagree")
            summary = r.get("c66_summary")
            check(isinstance(summary, list) and summary == [m.get(k) for k in
                ("original_writes", "actual_writes", "merged_batches", "fallback_batches")],
                mode + " C66 aggregation mismatch")
            check(m["original_writes"] == 152 and m["original_bytes"] == 736 and
                  16 <= m["actual_writes"] <= 36 and 0 < m["actual_bytes"] <= 736,
                  mode + " lost records or invalid actual writes/bytes")
            cpu = finite(m.get("merge_cpu_ms"), mode + " merge CPU ms")
            dxvk = finite(m.get("dxvk_submit_ms"), mode + " DXVK submit ms")
            check(abs(cpu + dxvk - finite(m.get("total_measured_ms"), mode + " measured ms")) < .001,
                  mode + " C67 inner measurement mismatch")
            if inplace:
                flags = r.get("c68_summary")
                check(isinstance(flags, list) and len(flags) == 2 and flags[0] >= 4 and
                      0 <= flags[1] <= 12, "C68 acceptance evidence missing")
        else:
            check("c67_host_performance" not in r, mode + " unexpected merge metrics")
    check(all(h == hashes[0] for h in hashes[1:]), "different full-frame pixels across modes")
    return {"order": expected_order, "mode_count": len(modes),
            "m71_draw": by_mode[DIRECT]["m71_direct_draw"] if modes == MODES_M71 else None,
            "hashes": hashes[0], "time_ms": {
        mode: finite(compare[mode]["host_flush_total_ms"], mode + " Host ms", True)
        for mode in TIMED}, "batches": {mode: compare[mode]["host_batches"] for mode in TIMED},
        "sha256": {"receipts": hashlib.sha256(raw_results).hexdigest(),
                   "performance": hashlib.sha256(raw_perf).hexdigest()},
        "physical_writes": {mode: by_mode[mode]["c67_host_performance"]["actual_writes"]
                            for mode in ("merged-v5", "inplace-v5")},
        "physical_bytes": {mode: by_mode[mode]["c67_host_performance"]["actual_bytes"]
                           for mode in ("merged-v5", "inplace-v5")}}

def analyze(folders):
    check(len(folders) == 3, "S4 requires forward/reverse/forward independent rounds")
    rounds = [inspect_round(folder, reverse=(i == 1)) for i, folder in enumerate(folders)]
    check(len({r["mode_count"] for r in rounds}) == 1,
          "mixed four-mode and five-mode M71 rounds are incomparable")
    check(all(r["hashes"] == rounds[0]["hashes"] for r in rounds[1:]),
          "different synthetic workload pixels across rounds")
    comparable = [i for i, r in enumerate(rounds) if len(set(r["batches"].values())) == 1]
    direction_bias, forward_drift, spread = {}, {}, {}
    for mode in TIMED:
        values = [r["time_ms"][mode] for r in rounds]
        reference = math.sqrt(values[0] * values[2])
        direction_bias[mode] = round(values[1] / reference, 6)
        forward_drift[mode] = round(values[2] / values[0], 6)
        spread[mode] = round(max(values) / min(values), 6)
    pairs = []
    for i in comparable:
        t = rounds[i]["time_ms"]
        pairs.append({"round": i + 1, "c68_over_c63": round(t["inplace-v5"] / t["upload-v5"], 6),
                      "c68_over_c66": round(t["inplace-v5"] / t["merged-v5"], 6),
                      "host_batches": rounds[i]["batches"]["upload-v5"]})
    # A performance signal is provisional even when all gates pass: 3 synthetic
    # runs are inadequate to certify gameplay gains or distinguish GPU from CPU.
    equal_batch_counts_across_rounds = len({tuple(r["batches"][m] for m in TIMED)
                                           for r in rounds}) == 1
    strict_control = (len(comparable) == 3 and equal_batch_counts_across_rounds and
                      all(spread[m] <= 2 for m in TIMED) and
                      all(.8 <= direction_bias[m] <= 1.25 for m in TIMED) and
                      all(.8 <= forward_drift[m] <= 1.25 for m in TIMED))
    clear_gain = len(pairs) == 3 and all(p["c68_over_c63"] < .9 for p in pairs)
    status = "candidate_signal" if strict_control and clear_gain else "inconclusive"
    reasons = []
    if len(comparable) != 3:
        reasons.append("unmatched Host batches between modes")
    if not equal_batch_counts_across_rounds:
        reasons.append("Host batch counts differ across rounds")
    if any(spread[m] > 2 for m in TIMED):
        reasons.append("greater than 2x total timing spread")
    if any(not (.8 <= direction_bias[m] <= 1.25) for m in TIMED):
        reasons.append("reversed order differs >20-25% from forward baseline")
    if any(not (.8 <= forward_drift[m] <= 1.25) for m in TIMED):
        reasons.append("forward-run drift exceeds 20-25%")
    if not clear_gain:
        reasons.append("no consistent >=10% C68 full Host cost reduction")
    return {"schema": "ldb.ipc3.s4-evidence.v1", "scope": "synthetic paired x86/x64 custom DXVK",
            "correctness": "pass", "performance": status, "fps_claim": False,
            "not_a_game_fps_measurement": True, "run_count": 3,
            "mode_count": rounds[0]["mode_count"],
            "m71_draw_reset_proven": rounds[0]["mode_count"] == 5,
            "rounds": rounds, "matched_batch_rounds": [i + 1 for i in comparable],
            "equal_batch_counts_across_rounds": equal_batch_counts_across_rounds,
            "relative_complete_host_cost": pairs,
            "reverse_order_bias_ratio": direction_bias,
            "forward_run_drift_ratio": forward_drift,
            "max_min_timing_spread": spread,
            "reasons": reasons}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--round", type=Path, action="append", required=True,
                    help="Folder with genuine c66-results.json and c67-performance.json")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    report = analyze(args.round)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("S4_REAL_EVIDENCE_CORRECTNESS_PASS", report["performance"],
          "matched_rounds=" + str(len(report["matched_batch_rounds"])))

if __name__ == "__main__":
    main()

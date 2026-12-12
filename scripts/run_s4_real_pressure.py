#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 actual x86 Client -> x64 Host -> modified DXVK pressure proxy.

No game FPS claim. Never substitutes fake Host or Vulkan events.
Unlike C70's 8x19 microfixture this issues 19 Unlocks AND a real Draw per
logical draw, changes resource/state bindings, and Resets in mid-session.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess

BASE = ("ordinary-host", "upload-v5", "direct-draw-upload-v5")
EXTRA = ("merged-v5", "inplace-v5")
FRAME_RE = re.compile(
    r"^S4_REAL_FRAME cycle=(\d+) draws=(\d+) colored=(\d+) hash=([0-9a-f]{16}) "
    r"wall_us=(\d+) client_cpu_us=(\d+) create_api_us=(\d+) upload_api_us=(\d+) "
    r"state_api_us=(\d+) draw_api_us=(\d+) readback_api_us=(\d+) "
    r"unlocks=(\d+) payload_bytes=(\d+) shader_mode=null$", re.M)
BEGIN_RE = re.compile(
    r"^S4_REAL_BEGIN cycles=(\d+) draws=(\d+) seed=(\d+) reset_after=(\d+) banks=(\d+)$", re.M)
HOST_AGG = re.compile(
    r"C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=(\d+) "
    r"updates=(\d+) bytes=(\d+) multi=(\d+) singleton=(\d+) max_batch=(\d+) "
    r"native_submit_ms=([0-9.]+)")
MERGE_AGG = re.compile(
    r"C66_REAL_HOST_MERGED_UPLOAD_SUMMARY original_writes=(\d+) "
    r"actual_writes=(\d+) merged_batches=(\d+) fallback_batches=(\d+)")
SESSION_MARKER = "role=host-x64 "
DXVK_MARKER = "Non-RTX standard d3d9vk_x64.dll loaded"
PRE_V5 = "C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS"
POST_V5 = "C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS"
M71_PRE = "M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED"
M71_POST = "M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED"


class EvidenceError(RuntimeError):
    pass


def require(test, message):
    if not test:
        raise EvidenceError(message)


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def percentile(values, p):
    require(values, "percentile requires actual nonempty measurements")
    vals = sorted(values)
    pos = (len(vals) - 1) * p / 100
    lo = math.floor(pos)
    high = math.ceil(pos)
    return round(vals[lo] + (vals[high] - vals[lo]) * (pos - lo), 3)


def summaries(frames, cycles):
    # Drop each epoch's first frame to avoid the most obvious initial resource
    # creation/recreation costs. Do not hide this filtering from the report.
    kept = [f for f in frames if f["cycle"] not in (0, cycles // 2)]
    basis = kept or frames
    result = {"sample_count": len(basis),
              "excluded_epoch_first_frames": len(frames) - len(basis),
              "included_cycles": [f["cycle"] for f in basis],
              "raw_sample_count": len(frames)}
    for key in ("wall_us", "client_cpu_us", "create_api_us", "upload_api_us",
                "state_api_us", "draw_api_us", "readback_api_us"):
        vals = [f[key] for f in basis]
        result[key] = {"p50": percentile(vals, 50), "p95": percentile(vals, 95),
                       "p99": percentile(vals, 99), "min": min(vals), "max": max(vals)}
    return result


def parse_client(stdout, cycles, draws, seed):
    begin = BEGIN_RE.findall(stdout)
    require(len(begin) == 1, "missing S4 actual x86 Client workload receipt")
    require(tuple(map(int, begin[0])) == (cycles, draws, seed, cycles // 2, 4),
            "actual x86 workload configuration mismatch")
    require(stdout.count("S4_REAL_RESET_PASS") == 1, "missing genuine x86 Reset")
    require(stdout.count("S4_REAL_COMPLETE cycles=") == 1, "client failed to complete")
    matches = FRAME_RE.findall(stdout)
    require(len(matches) == cycles, "missing/extra frame latency or pixel receipt")
    frames = []
    for parts in matches:
        f = {"cycle": int(parts[0]), "draws": int(parts[1]),
             "colored": int(parts[2]), "hash": parts[3]}
        metrics = ("wall_us", "client_cpu_us", "create_api_us", "upload_api_us",
                   "state_api_us", "draw_api_us", "readback_api_us",
                   "unlocks", "payload_bytes")
        f.update({key: int(value) for key, value in zip(metrics, parts[4:])})
        require(f["cycle"] == len(frames), "duplicate or out-of-order frame")
        require(f["draws"] == draws and f["unlocks"] == draws * 19 and
                f["payload_bytes"] == draws * 92, "missing logical VB/IB writes")
        require(f["colored"] == 4753 and f["wall_us"] > 0 and
                f["readback_api_us"] >= 0 and
                f["wall_us"] + 1500 >= sum(f[k] for k in (
                    "create_api_us", "upload_api_us", "state_api_us",
                    "draw_api_us", "readback_api_us")),
                "invalid pixel region or QPC phase accounting")
        frames.append(f)
    require(len({x["hash"] for x in frames}) == cycles,
            "stale per-cycle readbacks; cycle-dependent colors were not visible")
    return frames


def parse_host(text, session, mode, cycles, draws):
    require(DXVK_MARKER in text and "L4D2 backend:" in text,
            "actual x64 Host did not load customized DXVK")
    require(SESSION_MARKER in session and "bits=64" in session,
            "x64 Host process startup receipt missing")
    enabled = mode != "ordinary-host"
    direct = mode == "direct-draw-upload-v5"
    merged = mode in EXTRA
    inplace = mode == "inplace-v5"
    require((PRE_V5 in text) == enabled and (POST_V5 in text) == enabled,
            "Host v5 receipt leaked or missing across Reset")
    pre = text.count(M71_PRE)
    post = text.count(M71_POST)
    c54 = "C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS" in text
    c55 = "C55_REAL_HOST_POST_RESET_DXVK_RESOURCE_DRAW_BYPASS_PASS" in text
    # M73 observes the true Host routing branch, not a guessed pixel/UID
    # proxy: a successful DXVK v3 accept vs public D3D9 scalar Draw.
    route_direct_pre = text.count("M73_DIRECT_ROUTE_PRE_RESET_RESOURCE_DRAW_ACCEPTED")
    route_direct_post = text.count("M73_DIRECT_ROUTE_POST_RESET_RESOURCE_DRAW_ACCEPTED")
    route_scalar_pre = len(re.findall(
        r"\bM73_SCALAR_ROUTE_PRE_RESET_(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b",
        text))
    route_scalar_post = len(re.findall(
        r"\bM73_SCALAR_ROUTE_POST_RESET_(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b",
        text))
    route_scalar = route_scalar_pre + route_scalar_post
    if direct:
        require(pre >= cycles // 2 and post >= cycles // 2 and c54 and c55,
                "M71 real v3 resource-bound Draw was not consumed on both sides of Reset")
        require(route_direct_pre >= cycles // 2 and route_direct_post >= cycles // 2
                and route_scalar == 0,
                "M73 direct v3 route fell back into public D3D9 Draw or lacks Reset proof")
    else:
        require(pre == 0 and post == 0 and not c54 and not c55,
                "M71 direct Draw executed without opt-in")
        require(route_direct_pre == 0 and route_direct_post == 0 and
                route_scalar == cycles * draws,
                "M73 ordinary/v5 public D3D9 Draw route count is inconsistent")
    match = HOST_AGG.search(text)
    counters = None
    if enabled:
        require(match is not None, "actual Host v5 aggregate missing")
        batches, updates, payload, multi, single, largest = map(int, match.groups()[:6])
        native = float(match.group(7))
        require(math.isfinite(native) and native >= 0, "Host flush time non-finite")
        require(updates == cycles * draws * 19 and
                payload == cycles * draws * 92 and
                batches > 0 and multi + single == batches and largest >= 1,
                "Host batches do not account for original x86 VB/IB Unlocks")
        counters = {"host_batches": batches, "original_unlocks": updates,
                    "original_payload_bytes": payload, "multi_batches": multi,
                    "singleton_batches": single, "max_batch": largest,
                    "complete_host_upload_flush_ms": native,
                    "physical_dxvk_writes": None,
                    "dxvk_submitted_bytes": None, "ipc_wire_bytes": None}
    else:
        require(match is None, "ordinary Host accidentally used C63 batching")
    merge = MERGE_AGG.search(text)
    if merged:
        require(merge is not None, "C66/C68 merged Host receipt missing")
        original, actual, accepted, fallback = map(int, merge.groups())
        require(original == cycles * draws * 19 and
                actual <= original and actual > 0 and
                accepted + fallback > 0, "real Host merge lost logical writes")
        counters["physical_dxvk_writes"] = actual
        counters["merged_batches"] = accepted
        counters["merge_fallback_batches"] = fallback
        if inplace:
            require("C68_REAL_HOST_INPLACE_UPLOAD_SUMMARY" in text,
                    "C68 merged mode did not execute in-place receiver")
    else:
        require(merge is None, "unexpected merged DXVK writes without opt-in")
    return {"direct_draw_batches_before_reset": pre,
            "direct_draw_batches_after_reset": post,
            "route_audit": {
                "direct_accepted_pre_reset": route_direct_pre,
                "direct_accepted_post_reset": route_direct_post,
                "scalar_draws_pre_reset": route_scalar_pre,
                "scalar_draws_post_reset": route_scalar_post},
            "host_counters": counters}


def locate_one(root, basename):
    paths = [p for p in root.rglob("*") if p.is_file() and
             p.name.lower() == basename.lower() and p.stat().st_size < 20_000_000]
    require(len(paths) == 1, "missing or ambiguous real Host log: " + basename)
    return paths[0]


def mode_environment(mode):
    return {"LDB_C51_DXVK_RESOURCES": "1" if mode == "direct-draw-upload-v5" else "0",
            "LDB_C54_HOST_PROOF": "1" if mode == "direct-draw-upload-v5" else "0",
            "LDB_C55_HOST_RESET_PROOF": "1" if mode == "direct-draw-upload-v5" else "0",
            "LDB_M71_HOST_PROOF": "1" if mode == "direct-draw-upload-v5" else "0",
            "LDB_M73_ROUTE_PROOF": "1",
            "LDB_C63_BUFFER_UPLOAD_V5": "0" if mode == "ordinary-host" else "1",
            "LDB_C63_HOST_PROOF": "1",
            "LDB_C66_MERGE_UPLOAD_V5": "1" if mode in EXTRA else "0",
            "LDB_C68_INPLACE_UPLOAD_V5": "1" if mode == "inplace-v5" else "0",
            "LDB_C66_HOST_PROOF": "1"}


def run_process(files, out, mode, iteration, cycles, draws, seed, timeout):
    root = out / ("round-%d" % (iteration + 1)) / mode / "game"
    bin_dir = root / "bin"
    host_dir = bin_dir / ".l4d2bridge"
    host_dir.mkdir(parents=True)
    copied = {
        files["client"]: bin_dir / "s4_proxy_client32.exe",
        files["bridge"]: bin_dir / "dxvk_d3d9.dll",
        files["host"]: host_dir / "L4D2Bridge64.exe",
        files["dxvk"]: host_dir / "d3d9vk_x64.dll",
        files["config"]: host_dir / "bridge.conf"
    }
    for source, dest in copied.items():
        shutil.copy2(source, dest)
    env = os.environ.copy()
    env.update(mode_environment(mode))
    p = subprocess.run(
        [str(bin_dir / "s4_proxy_client32.exe"), str(bin_dir / "dxvk_d3d9.dll"),
         str(cycles), str(draws), str(seed)],
        cwd=bin_dir, env=env, capture_output=True, text=True,
        timeout=timeout, check=False)
    (root / "client-stdout.log").write_text(p.stdout + p.stderr, encoding="utf-8")
    require(p.returncode == 0, "actual x86 Client failed in " + mode)
    frames = parse_client(p.stdout, cycles, draws, seed)
    host_log = locate_one(root, "bridge-host-x64.log")
    session = locate_one(root, "session-info.txt")
    host = parse_host(host_log.read_text(encoding="utf-8", errors="replace"),
                      session.read_text(encoding="utf-8", errors="replace"),
                      mode, cycles, draws)
    return {"mode": mode, "round": iteration + 1, "frames": frames,
            "percentiles": summaries(frames, cycles),
            "host": host, "client_exit": p.returncode,
            "client_log_sha256": sha256_file(root / "client-stdout.log"),
            "host_log_sha256": sha256_file(host_log),
            "host_session_sha256": sha256_file(session)}


def compare_results(records, modes, cycles, rounds):
    for r in range(rounds):
        matched = [x for x in records if x["round"] == r + 1]
        require(len(matched) == len(modes), "missing measured Host mode in round")
        for c in range(cycles):
            ref = matched[0]["frames"][c]["hash"]
            require(all(x["frames"][c]["hash"] == ref for x in matched[1:]),
                    "cross-mode full-frame pixel mismatch after actual DXVK Draw")
    baseline = [x["frames"][c]["hash"] for c in range(cycles) for x in
                records if x["round"] == 1 and x["mode"] == modes[0]]
    require(all([x["frames"][c]["hash"] for c in range(cycles)] == baseline
                for x in records), "cross-round pixel instability")
    details = []
    mode_p95 = {mode: [] for mode in modes}
    count_series = {mode: [] for mode in modes if mode != "ordinary-host"}
    for n in range(1, rounds + 1):
        by_mode = {x["mode"]: x for x in records if x["round"] == n}
        for mode in modes:
            mode_p95[mode].append(by_mode[mode]["percentiles"]["wall_us"]["p95"])
            if mode in count_series:
                count_series[mode].append(by_mode[mode]["host"]["host_counters"]["host_batches"])
        if "direct-draw-upload-v5" in modes:
            baseline = mode_p95["upload-v5"][-1]
            direct = mode_p95["direct-draw-upload-v5"][-1]
            ordinary = mode_p95["ordinary-host"][-1]
            match = count_series["upload-v5"][-1] == count_series["direct-draw-upload-v5"][-1]
            details.append({"round": n,
                "wall_p95_direct_over_upload": round(direct / baseline, 6),
                "wall_p95_direct_over_ordinary_context_only": round(direct / ordinary, 6),
                "host_batches_matched_with_upload": match})
    # One comparison needs the SAME upload behavior and original workload.
    # Ordinary Host is a compatibility control, not a fair v3-only cost comparator.
    batch_matched = (rounds == 3 and all(
        count_series["upload-v5"][i] == count_series["direct-draw-upload-v5"][i]
        for i in range(rounds)))
    batch_stable = (rounds == 3 and all(
        len(set(count_series[mode])) == 1 for mode in
        ("upload-v5", "direct-draw-upload-v5")))
    direction_bias = {}
    forward_drift = {}
    if rounds == 3:
        for mode in modes:
            q = mode_p95[mode]
            direction_bias[mode] = round(q[1] / math.sqrt(q[0] * q[2]), 6)
            forward_drift[mode] = round(q[2] / q[0], 6)
    order_stable = (rounds == 3 and all(
        .8 <= value <= 1.25 for value in
        list(direction_bias.values()) + list(forward_drift.values())))
    gain = rounds == 3 and all(x["wall_p95_direct_over_upload"] < .9
                              for x in details)
    # Plan 2.0 M75: this runner ENABLES C54/C63/M71/M73 detailed route
    # proofs and log lines per Draw. It may also alter Host batching/route.
    # Therefore even perfect 3-round QPC ratios cannot be a performance
    # signal. Only separate low-overhead calibrated M75 captures may qualify.
    return {
        "status": "route_and_pixel_diagnostic_only",
        "timing_valid_for_performance": False,
        "ratios_diagnostic_only": details, "no_fps_claim": True,
        "would_have_passed_old_timing_heuristic": (
            batch_matched and batch_stable and order_stable and gain),
        "batch_counts_stable": batch_stable,
        "reverse_order_bias": direction_bias,
        "forward_run_drift": forward_drift,
        "diagnostic_flags": [
            "LDB_C63_HOST_PROOF", "LDB_C66_HOST_PROOF",
            "LDB_M71_HOST_PROOF", "LDB_M73_ROUTE_PROOF"],
        "reason": (
            "Plan 2.0 M75: per-Draw Host text route diagnostics may change "
            "the path and timing. This is a correctness/route test ONLY, "
            "not an admissible synthetic or gameplay speedup. Use the "
            "independent low-overhead calibrated M75 capture instead."
        )
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("client", "bridge", "host", "dxvk", "config", "out"):
        ap.add_argument("--" + key, type=Path, required=True)
    ap.add_argument("--cycles", type=int, default=8)
    ap.add_argument("--draws", type=int, default=64)
    ap.add_argument("--seed", type=int, default=217)
    ap.add_argument("--rounds", type=int, choices=[1, 3], default=1)
    ap.add_argument("--full-modes", action="store_true")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()
    require(2 <= args.cycles <= 32 and args.cycles % 2 == 0 and
            1 <= args.draws <= 256 and 1 <= args.seed <= 65535,
            "unsupported fixed-size workload args")
    paths = {key: getattr(args, key).resolve() for key in
             ("client", "bridge", "host", "dxvk", "config")}
    require(all(p.is_file() for p in paths.values()), "missing real paired Bridge binaries")
    conf = paths["config"].read_text(encoding="utf-8")
    target = re.findall(r"(?m)^\s*client\.targetProcess\s*=\s*(\S+)\s*$", conf)
    require(target == ["s4_proxy_client32.exe"],
            "Bridge targetProcess does not match actual S4 x86 executable")
    modes = BASE + EXTRA if args.full_modes else BASE
    workload_spec = {
        "cycles": args.cycles, "draws_per_cycle": args.draws, "seed": args.seed,
        "reset_after": args.cycles // 2, "bank_count": 4,
        "logical_unlocks_per_cycle": args.draws * 19,
        "api_payload_bytes_per_cycle": args.draws * 92,
        "shader_mode": "null", "draw_pattern": "alternating_indexed",
        "patch_pattern": "2_discard+17_interleaved_nooverwrite_per_draw",
        "color_pattern": "RGB_30_plus_seed_cycle_draw_mod_180",
        "geometry": "128x128_triangle_xy_rhw",
        "nonnull_shader_coverage": False
    }
    fixture_sha256 = hashlib.sha256(json.dumps(
        workload_spec, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    manifest = {"schema": "ldb.ipc3.s4-pressure.v1", "fps_claim": False,
                "workload": workload_spec, "fixture_sha256": fixture_sha256,
                "scope": "actual synthetic x86 Client/x64 Host/modified DXVK",
                "sources_sha256": {key: sha256_file(value) for key, value in paths.items()},
                "ipc_wire_bytes": None, "physical_gpu_submit_count": None,
                "rounds": args.rounds, "modes": list(modes),
                "execution_orders": [], "records": [], "status": "incomplete"}
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = out / "s4-pressure-evidence.json"
    def save():
        report.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    save()
    for i in range(args.rounds):
        order = tuple(reversed(modes)) if i == 1 else modes
        manifest["execution_orders"].append(list(order))
        for mode in order:
            print("S4_REAL_PROCESS", "round=" + str(i + 1), mode, flush=True)
            receipt = run_process(paths, out, mode, i, args.cycles,
                                  args.draws, args.seed, args.timeout)
            manifest["records"].append(receipt)
            save()
    manifest["comparison"] = compare_results(manifest["records"], modes,
                                              args.cycles, args.rounds)
    manifest["status"] = "correctness_pass"
    save()
    print("S4_REAL_PRESSURE_RESET_PIXEL_PARITY_PASS",
          "performance=" + manifest["comparison"]["status"], flush=True)


if __name__ == "__main__":
    main()

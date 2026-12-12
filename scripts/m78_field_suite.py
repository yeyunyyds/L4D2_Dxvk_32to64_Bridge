#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M78 first-stage, fail-closed matched-binary L4D2 field suite.

Do NOT infer gameplay performance or environment inheritance from a requested
mode. Only raw original display CSV + real Host shutdown logs are evidence.
A launcher is explicit and opt-in; this tool never installs game binaries.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from m75_host_attest import parse_raw_log
from m75_presentmon_import import convert

MODES = {"A": "scalar-v5", "B": "direct-v3-v5", "C": "texture-v4-v5"}
REQUIRED = (
    "bin/dxvk_d3d9.dll",
    "bin/.l4d2bridge/bridge.conf",
    "bin/.l4d2bridge/L4D2Bridge32.exe",
    "bin/.l4d2bridge/L4D2Bridge64.exe",
    "bin/.l4d2bridge/d3d9vk_x64.dll",
)
VALID_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}\Z")
SAFE_LOG_NAMES = ("host.log", "presentmon-original.csv",
                  "scene-boundaries.json", "client.log", "s3.log")


class InvalidSuite(ValueError):
    pass


def demand(ok, why):
    if not ok:
        raise InvalidSuite(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def safe_write(path, content):
    demand(not path.exists(), "refusing to overwrite field evidence: " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def candidate_metadata(path):
    path = Path(path)
    demand(path.is_file() and path.stat().st_size < 150_000_000,
           "missing/oversized real M77 candidate ZIP")
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        demand(len(names) == len(set(names)), "duplicate candidate zip members")
        demand(all(not x.startswith("/") and "\\" not in x and
                   ".." not in Path(x).parts for x in names),
               "unsafe candidate ZIP path")
        demand(all(x in names for x in (*REQUIRED, "M76-MODES.json", "BUILD-INFO.json",
                                        "M77-ROUTE-ATTESTATION.json")),
               "candidate missing actual M77 matched components or Host attestation")
        build = json.loads(z.read("BUILD-INFO.json"))
        modes = json.loads(z.read("M76-MODES.json"))
        demand(build.get("milestone") == "M77" and
               build.get("gameplay_validated") is False and
               build.get("fps_gain_claim") is False and
               build.get("m75_bounded_host_route_attested_in_real_paired_fixture") is True,
               "candidate lacks unmodified M77 provenance")
        sha = build.get("files_sha256")
        demand(isinstance(sha, dict) and all(x in sha for x in REQUIRED),
               "candidate missing real binary identity manifest")
        for filename, expected in sha.items():
            demand(filename in names and digest(z.read(filename)) == expected,
                   "candidate component mutated after genuine CI: " + filename)
        demand(digest(z.read("bin/.l4d2bridge/d3d9vk_x64.dll")) ==
               build.get("dxvk_sha256"), "DXVK manifest mismatch")
        demand(modes.get("same_binaries_and_config_all_modes") is True,
               "candidate modes do not share matched binary/config")
        profiles = modes.get("profiles", {})
        common = modes.get("common_environment", {})
        demand(isinstance(common, dict) and
               all(isinstance(k, str) and isinstance(v, str) for k, v in common.items()),
               "invalid shared mode controls")
        for letter, name in MODES.items():
            demand(name in profiles and isinstance(profiles[name].get("environment"), dict),
                   "missing M78 mode " + letter)
            environment = {**common, **profiles[name]["environment"]}
            demand(environment.get("LDB_M75_SUMMARY") == "1" and
                   environment.get("LDB_M73_ROUTE_PROOF") == "0" and
                   environment.get("LDB_C63_BUFFER_UPLOAD_V5") == "1",
                   "mode changes timing instrumentation or original common v5 input")
            expected_direct = "0" if letter == "A" else "1"
            demand(environment.get("LDB_C51_DXVK_RESOURCES") == expected_direct,
                   "mode does not route Draw as declared")
            demand(environment.get("LDB_M74_TEXTURE_V4") == ("1" if letter == "C" else "0"),
                   "v4 texture isolation has drifted")
        return {
            "schema": "ldb.m78.field-suite.v1",
            "candidate_zip_sha256": digest(path.read_bytes()),
            "build_sha": build["source_sha"],
            "dxvk_sha256": build["dxvk_sha256"],
            "component_sha256": {x: sha[x] for x in REQUIRED},
            "modes": {letter: {"profile": name,
                               "environment": {**common, **profiles[name]["environment"]}}
                      for letter, name in MODES.items()},
            "s1": {"texture_v4": "available_opt_in",
                   "shader_constant_v5": "not_integrated_in_M77"},
            "s2": {"actual_client_fr3": "not_integrated_in_M77"},
            "s3": {"actual_dxvk_stage_timers": "not_integrated_in_M77"},
            "s4": {"m75_host_route": "available",
                   "original_PresentMon": "external_capture_required"},
            "game_performance_validated": False,
            "actual_scene_capture": None,
        }


def load_suite(root):
    path = Path(root) / "suite.json"
    demand(path.is_file(), "M78 suite.json not found")
    obj = json.loads(path.read_text(encoding="utf-8"))
    demand(obj.get("schema") == "ldb.m78.field-suite.v1", "wrong M78 manifest")
    candidate = Path(root) / "candidate-m77.zip"
    demand(candidate.is_file() and digest(candidate.read_bytes()) ==
           obj.get("candidate_zip_sha256"),
           "M77 same-binary candidate ZIP changed after plan generation")
    checked = candidate_metadata(candidate)
    demand(checked["component_sha256"] == obj.get("component_sha256") and
           checked["modes"] == obj.get("modes"),
           "M78 source profile or component identities drifted")
    return obj


def prepare(candidate, directory):
    root = Path(directory)
    demand(not root.exists(), "refuse to overwrite existing M78 field suite")
    meta = candidate_metadata(candidate)
    root.mkdir(parents=True)
    shutil.copyfile(candidate, root / "candidate-m77.zip")
    safe_write(root / "suite.json", json_bytes(meta))
    (root / "runs").mkdir()
    return root, meta


def session_path(root, run_id):
    demand(VALID_ID.fullmatch(run_id) is not None,
           "unsafe/ambiguous field session identifier")
    return Path(root) / "runs" / run_id


def launch(root, run_id, mode, game_exe):
    suite = load_suite(root)
    demand(mode in MODES, "unrecognized M78 A/B/C mode")
    exe = Path(game_exe).resolve()
    demand(os.name == "nt", "M78 actual game launch supported only on Windows")
    demand(exe.name.lower() == "left4dead2.exe" and exe.is_file(),
           "must specify actual installed left4dead2.exe")
    out = session_path(root, run_id)
    demand(not out.exists(), "run identifier already used")
    out.mkdir(parents=True)
    env = os.environ.copy()
    settings = suite["modes"][mode]["environment"]
    env.update(settings)
    launch_info = {
        "schema": "ldb.m78.launch.v1",
        "id": run_id,
        "profile": suite["modes"][mode]["profile"],
        "requested_environment": settings,
        "game_executable": str(exe),
        "game_executable_sha256": digest(exe.read_bytes()),
        "source_candidate_sha256": suite["candidate_zip_sha256"],
        "actual_host_path_attested": False,
        "steam_handoff_or_other_process_inheritance_verified": False,
        "real_scene_frame_time_measured": False,
        "result": "launched_not_attested",
    }
    safe_write(out / "launch.json", json_bytes(launch_info))
    process = subprocess.Popen([str(exe)], cwd=str(exe.parent), env=env)
    process.wait()
    launch_info["launched_pid"] = process.pid
    launch_info["launch_return_code"] = process.returncode
    launch_info["result"] = "ended_awaiting_raw_game_and_host_receipts"
    (out / "launch.json").write_bytes(json_bytes(launch_info))
    print("M78_LAUNCH_NOT_PROOF mode=" + mode +
          " game_pid=" + str(process.pid) +
          " (Steam delegation may invalidate env inheritance)")
    return launch_info


def ingest(root, run_id, mode, host_log, presentmon_csv,
           boundaries, game_pid, client_log=None, s3_log=None, swapchain=None):
    suite = load_suite(root)
    demand(mode in MODES, "unrecognized M78 game mode")
    demand(type(game_pid) is int and game_pid > 0, "actual game PID required")
    out = session_path(root, run_id)
    demand(not (out / "capture.json").exists(),
           "original captured session already ingested")
    out.mkdir(parents=True, exist_ok=True)
    if (out / "launch.json").exists():
        original = json.loads((out / "launch.json").read_text(encoding="utf-8"))
        demand(original.get("profile") == suite["modes"][mode]["profile"],
               "captured mode differs from launch")
        if original.get("launched_pid") is not None:
            demand(original["launched_pid"] == game_pid,
                   "Steam delegated launch to different PID: environment unproven")
    inputs = (("host.log", host_log), ("presentmon-original.csv", presentmon_csv),
              ("scene-boundaries.json", boundaries),
              ("client.log", client_log), ("s3.log", s3_log))
    incoming = [(name, Path(source)) for name, source in inputs if source is not None]
    demand(all(path.is_file() and 0 < path.stat().st_size < 200_000_000
               for _, path in incoming), "missing/oversized original field evidence")
    demand(all(not (out / name).exists() for name, _ in incoming),
           "refuse to overwrite raw field evidence")
    raw = Path(host_log).read_bytes()
    host_text = raw.decode("utf-8", errors="replace")
    demand(not re.search(r"\bM73_(?:SCALAR_ROUTE|DIRECT_ROUTE)_", host_text),
           "per-Draw detailed logging invalidates M78 performance capture")
    host = parse_raw_log(host_text)
    demand(host["observer_mode"] == "summary",
           "M78 timed mode requires bounded M75 real Host summary")
    actual_direct = host["direct"]
    demand((actual_direct == 0) if mode == "A" else (actual_direct > 0),
           "actual Host Direct/Scalar contradicts requested mode")
    demand(host["host_pid"] != game_pid, "Host and x86 game PID identical")
    # Convert from a private staging directory; when raw CSV/scene clocks are
    # invalid, preserve the user's originals and allow corrected re-ingestion.
    # Never leave half-converted evidence that blocks the same game session.
    with tempfile.TemporaryDirectory(prefix="_m78_ingest_", dir=out) as directory:
        stage = Path(directory)
        for name, source in incoming:
            shutil.copyfile(source, stage / name)
        source_report = convert(stage / "presentmon-original.csv",
                                stage / "scene-boundaries.json",
                                stage / "displayed-frames.csv",
                                stage / "presentmon-provenance.json",
                                game_pid, swapchain=swapchain)
        staged_names = [name for name, _ in incoming] + [
            "displayed-frames.csv", "presentmon-provenance.json"]
        demand(all(not (out / name).exists() for name in staged_names),
               "refuse to overwrite existing original or derived evidence")
        for name in staged_names:
            os.replace(stage / name, out / name)
    evidence = {
        "schema": "ldb.m78.capture.v1",
        "mode": mode,
        "profile": suite["modes"][mode]["profile"],
        "candidate_zip_sha256": suite["candidate_zip_sha256"],
        "game_pid": game_pid,
        "host_pid": host["host_pid"],
        "session_id": host["session_id"],
        "host_device": host["device_id"],
        "host_observer": host["observer_mode"],
        "host_executed_draws": host["executed_draws"],
        "host_direct": host["direct"],
        "host_native_scalar": host["native_scalar"],
        "host_generic_scalar": host["generic_scalar"],
        "host_reset_epochs": host["reset_epochs"],
        "raw_host_sha256": digest(raw),
        "source_presentmon_sha256": source_report["input_original_sha256"],
        "derived_display_sha256": source_report["output_m75_csv_sha256"],
        "raw_sources": {name: digest((out / name).read_bytes()) for name, _ in incoming},
        "s1_route_receipt_present_but_game_session_link_unverified": True,
        "s1_route_and_v4_observed": False,
        "s1_shader_v5_observed": False,
        "s2_fr3_source_observed": False,
        "s3_dxvk_stage_latency_observed": False,
        "s2_client_raw_log_provided_but_unattested": client_log is not None,
        "s3_raw_log_provided_but_unattested": s3_log is not None,
        "s4_original_display_imported": True,
        "environment_inheritance_not_independently_verified": True,
        "game_performance_improvement_percent": None,
        "real_game_compatibility_established": False,
    }
    safe_write(out / "capture.json", json_bytes(evidence))
    return evidence


def archive(root, output):
    suite = load_suite(root)
    output = Path(output)
    demand(not output.exists(), "refuse to overwrite prior M78 original evidence ZIP")
    captures = sorted((Path(root) / "runs").glob("*/capture.json"))
    demand(captures, "no complete genuine M78 Host+PresentMon capture")
    receipts = [json.loads(p.read_text(encoding="utf-8")) for p in captures]
    report = {
        "schema": "ldb.m78.subnode-evidence-coverage.v1",
        "capture_count": len(receipts),
        "mode_counts": {mode: sum(r["mode"] == mode for r in receipts) for mode in MODES},
        "s1_draw_route_capture_count": sum(r["s1_route_and_v4_observed"] for r in receipts),
        "s1_unlinked_host_receipt_count": sum(r["s1_route_receipt_present_but_game_session_link_unverified"] for r in receipts),
        "s1_shader_constant_v5_capture_count": 0,
        "s2_fr3_instrumented_capture_count": 0,
        "s3_real_dxvk_stage_capture_count": 0,
        "s4_original_display_capture_count": len(receipts),
        "S2_S3_missing_not_treated_as_zero": True,
        "performance_verdict": "not_adjudicated_use_independent_M75_S4_reviewer",
        "candidate_zip_sha256": suite["candidate_zip_sha256"],
        "raw_source_sha256": {},
    }
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as z:
        for path in sorted(Path(root).rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            demand(".." not in Path(rel).parts and not path.is_symlink(),
                   "unsafe M78 collected file")
            data = path.read_bytes()
            report["raw_source_sha256"][rel] = digest(data)
            z.writestr(rel, data)
        z.writestr("M78-READOUT.json", json_bytes(report))
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="command", required=True)
    a = s.add_parser("prepare")
    a.add_argument("--candidate", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a = s.add_parser("launch")
    a.add_argument("--suite", type=Path, required=True)
    a.add_argument("--run-id", required=True)
    a.add_argument("--mode", choices=list(MODES), required=True)
    a.add_argument("--game-exe", type=Path, required=True)
    a = s.add_parser("ingest")
    a.add_argument("--suite", type=Path, required=True)
    a.add_argument("--run-id", required=True)
    a.add_argument("--mode", choices=list(MODES), required=True)
    a.add_argument("--host-log", type=Path, required=True)
    a.add_argument("--presentmon-csv", type=Path, required=True)
    a.add_argument("--boundaries", type=Path, required=True)
    a.add_argument("--game-pid", type=int, required=True)
    a.add_argument("--client-log", type=Path)
    a.add_argument("--s3-log", type=Path)
    a.add_argument("--swapchain")
    a = s.add_parser("archive")
    a.add_argument("--suite", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        if args.command == "prepare":
            root, info = prepare(args.candidate, args.out)
            print("M78_IMMUTABLE_CANDIDATE_PREPARED",
                  root, info["candidate_zip_sha256"], "game_test=false")
        elif args.command == "launch":
            launch(args.suite, args.run_id, args.mode, args.game_exe)
        elif args.command == "ingest":
            data = ingest(args.suite, args.run_id, args.mode, args.host_log,
                          args.presentmon_csv, args.boundaries, args.game_pid,
                          args.client_log, args.s3_log, args.swapchain)
            print("M78_REAL_HOST_AND_DISPLAY_IMPORTED_NOT_FPS_CLAIM",
                  data["session_id"], data["profile"])
        else:
            report = archive(args.suite, args.out)
            print("M78_ORIGINAL_EVIDENCE_ARCHIVED",
                  report["capture_count"], args.out,
                  "s2="+str(report["s2_fr3_instrumented_capture_count"]),
                  "s3="+str(report["s3_real_dxvk_stage_capture_count"]))
    except (InvalidSuite, ValueError, OSError, zipfile.BadZipFile) as exc:
        p.exit(2, "M78 FAIL CLOSED: " + str(exc) + "\n")


if __name__ == "__main__":
    main()

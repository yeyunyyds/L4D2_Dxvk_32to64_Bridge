#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M99 Windows field helper: verify, select original config, preserve ONE raw run ZIP.

This tool does not launch Steam/game, install binaries, modify any runtime path
other than the *selected* original bridge.conf, or pretend FPS measurements.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

MANIFEST = "M99-S1-S4-UNIFIED-FIELD.json"
CONF = "bin/.l4d2bridge/bridge.conf"
MODES = {"A": "measurement/configs/A.conf",
         "C": "measurement/configs/C.conf",
         "C-Shader-v5": "measurement/configs/C-Shader-v5.conf",
         "C-v4-evidence": "measurement/configs/C-v4-evidence.conf"}
RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}\Z")
MAX_SOURCE = 200_000_000


class Reject(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise Reject("M99 FAIL CLOSED: " + reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(root):
    root = Path(root).resolve()
    path = root / MANIFEST
    need(path.is_file(), "missing M99 complete game+nodes package manifest")
    m = json.loads(path.read_text(encoding="utf-8"))
    need(m.get("schema") == "ldb.ipc3.m99.unified-field.v1" and
         m.get("gameplay_tested") is False and
         m.get("performance_gain_confirmed") is False and
         m.get("official_dxvk261_sha256") ==
         "21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86",
         "ineligible binary source or unsupported gain claim")
    files = m.get("immutable_files_sha256")
    need(isinstance(files, dict) and len(files) >= 26,
         "missing entire source-locked payload manifest")
    for name,expected in files.items():
        p = root / name
        need(p.is_file() and not p.is_symlink(), "missing/linked member " + name)
        if name != CONF:
            need(digest(p.read_bytes()) == expected, "modified payload " + name)
    actual = (root / CONF).read_bytes()
    selected = [mode for mode, path in MODES.items()
                if (root / path).is_file() and
                (root / path).read_bytes() == actual]
    need(len(selected) == 1, "active config not one of the four exact original profiles")
    need(m["original_m90_files_sha256"][CONF] ==
         files[CONF] and digest((root / MODES["A"]).read_bytes()) == files[CONF],
         "original M90 default configuration identity drift")
    for name in ("bin/dxvk_d3d9.dll", "bin/.l4d2bridge/L4D2Bridge32.exe",
                 "bin/.l4d2bridge/L4D2Bridge64.exe",
                 "bin/.l4d2bridge/d3d9vk_x64.dll"):
        need(m["original_m90_files_sha256"][name] == files[name],
             "mixed game binary original M90 identity")
    return root, m, selected[0]


def closed_on_windows():
    if os.name != "nt":
        return
    p = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, timeout=15)
    need(p.returncode == 0, "could not check running game/Bridge processes")
    names = {r[0].casefold() for r in csv.reader(io.StringIO(p.stdout)) if r}
    for name in ("left4dead2.exe", "l4d2bridge32.exe", "l4d2bridge64.exe"):
        need(name not in names, "game or Bridge still running: " + name)


def select(root, mode):
    root,m,old = load(root)
    need(mode in MODES, "unknown mode")
    closed_on_windows()
    # Original default A is preserved in measurement/configs/A.conf. Refuse
    # any installed file drift beyond one exact, already-approved mode.
    target = root / CONF
    candidate = (root / MODES[mode]).read_bytes()
    if target.read_bytes() != candidate:
        temp = target.with_name("bridge.conf.m99-tmp")
        need(not temp.exists(), "stale attempted config update; inspect manually")
        try:
            temp.write_bytes(candidate)
            os.replace(temp, target)
        finally:
            if temp.exists():
                temp.unlink()
    need(load(root)[2] == mode, "selected config did not persist")
    return {"status": "SELECTED_GAME_NOT_LAUNCHED",
            "previous_mode": old, "selected_mode": mode,
            "actual_bridge_conf_sha256": digest(candidate),
            "must_restart_game_and_Bridge": True}


def attest(root, mode, run_id, host, original_csv, bounds, game_pid,
           output, client_log=None, extra_log=None):
    root,m,selected = load(root)
    need(mode == selected, "capture mode must match installed original bridge.conf")
    need(RUN_ID.fullmatch(run_id or "") is not None, "invalid run-id")
    need(type(game_pid) is int and game_pid > 0, "actual game client PID required")
    inputs = {"original-host.log":host,
              "presentmon-original.csv":original_csv,
              "scene-boundaries.json":bounds}
    if client_log:
        inputs["original-client.log"] = client_log
    if extra_log:
        inputs["original-other-diagnostics.log"] = extra_log
    data = {}
    for name, path in inputs.items():
        path = Path(path)
        need(path.is_file() and 0 < path.stat().st_size < MAX_SOURCE,
             "missing/oversized original capture: " + name)
        data[name] = path.read_bytes()
    need(not Path(output).exists(), "refuse to overwrite prior original capture")
    # Never confuse a diagnostic receiver subtype sample with a timed frame sample.
    timing_eligible = selected != "C-v4-evidence"
    provenance_error = None
    display = None
    with tempfile.TemporaryDirectory(prefix="m99_capture_") as tmp:
        base = Path(tmp)
        (base / "presentmon-original.csv").write_bytes(data["presentmon-original.csv"])
        (base / "scene-boundaries.json").write_bytes(data["scene-boundaries.json"])
        module = root / "measurement/m75_presentmon_import.py"
        need(module.is_file(), "source-locked S4 genuine display importer missing")
        spec = importlib.util.spec_from_file_location("m99_original_presentmon", module)
        imported = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(imported)
            display = imported.convert(
                base / "presentmon-original.csv",
                base / "scene-boundaries.json",
                base / "derived-displayed-frames.csv",
                base / "original-display-provenance.json",
                game_pid)
            data["derived-displayed-frames.csv"] = (
                base / "derived-displayed-frames.csv").read_bytes()
            data["original-display-provenance.json"] = (
                base / "original-display-provenance.json").read_bytes()
            if not display.get("etw_overflow_proven_zero", False):
                timing_eligible = False
                provenance_error = "ETW zero-loss unproven; remain INSUFFICIENT_EVIDENCE"
        except (ValueError, OSError, KeyError, TypeError) as ex:
            timing_eligible = False
            provenance_error = str(ex)
    # M90 real Host and display provenance still require independent S4
    # verification. This is a LOSSLESS raw collector, not a pass verdict.
    receipt = {
        "schema": "ldb.ipc3.m99.original-run-capture.v1",
        "package_source_sha": m["original_M88_sha"],
        "package_dxvk261_sha256": m["official_dxvk261_sha256"],
        "package_m90_binary_sha256": m["original_m90_files_sha256"],
        "run_id": run_id, "selected_mode": selected,
        "actual_profile_sha256": digest((root / CONF).read_bytes()),
        "reported_game_pid_unverified_by_client_log": game_pid,
        "original_raw_sha256": {k:digest(v) for k,v in data.items() if
                                k.startswith("original-") or
                                k=="presentmon-original.csv" or
                                k=="scene-boundaries.json"},
        "display_metric": display.get("frame_metric") if display else None,
        "display_etw_zero_loss_from_import": (
            display.get("etw_overflow_proven_zero") if display else None),
        "display_import_problem": provenance_error,
        "screen_measurement_preliminarily_eligible": timing_eligible,
        "independent_S4_real_Host_route_adjudication_done": False,
        "independent_S4_pair_noise_calibration_done": False,
        "real_game_fps_improvement_confirmed": False,
        "displayed_P99_ms": None,
        "high_pressure_over_50ms_per_min": None,
        "note": "Keep originals; S4 independently verifies actual Host+Client+PID and A/A versus A/v5 comparison",
    }
    data["M99-RUN-RECEIPT.json"] = (
        json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode()
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name,raw in sorted(data.items()):
            z.writestr(name, raw)
    return {"status": "ORIGINAL_HOST_AND_DISPLAY_RAW_ARCHIVED",
            "path": str(output), "raw_sha256": digest(Path(output).read_bytes()),
            "timing_eligible_preliminary": timing_eligible,
            "independent_game_performance_proven": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command", required=True)
    a=sub.add_parser("verify")
    a.add_argument("--root", type=Path, default=Path("."))
    a=sub.add_parser("mode")
    a.add_argument("--root", type=Path, default=Path("."))
    a.add_argument("--select", choices=tuple(MODES), required=True)
    a=sub.add_parser("collect")
    a.add_argument("--root", type=Path, default=Path("."))
    a.add_argument("--mode", choices=tuple(MODES), required=True)
    a.add_argument("--run-id", required=True)
    a.add_argument("--host-log", type=Path, required=True)
    a.add_argument("--presentmon", type=Path, required=True)
    a.add_argument("--boundaries", type=Path, required=True)
    a.add_argument("--game-pid", type=int, required=True)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--client-log", type=Path)
    a.add_argument("--extra-log", type=Path)
    a=p.parse_args()
    try:
        if a.command=="verify":
            root,m,selected=load(a.root)
            print(json.dumps({"status":"M99_ORIGINAL_MATCHED_BINARIES_VERIFIED",
                              "selected_mode":selected,
                              "frozen_m90_source":m["original_M88_sha"],
                              "display_performance_confirmed":False},indent=2))
        elif a.command=="mode":
            print(json.dumps(select(a.root,a.select),indent=2))
        else:
            print(json.dumps(attest(a.root,a.mode,a.run_id,a.host_log,
                                    a.presentmon,a.boundaries,a.game_pid,a.out,
                                    a.client_log,a.extra_log),indent=2))
    except (Reject,ValueError,OSError,KeyError,TypeError,ImportError,
            zipfile.BadZipFile,subprocess.TimeoutExpired) as ex:
        p.exit(2, str(ex) + "\n")


if __name__=="__main__":
    main()

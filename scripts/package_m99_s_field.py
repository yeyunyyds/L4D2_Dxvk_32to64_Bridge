#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M99: assemble one immutable real M90 executable bundle + approved S1-S4 tools.

Sources are already green CI artifacts.  No rebuild, binary mixing, runtime
optimization, or change to the original game's default bridge.conf is allowed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DXVK = "21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
M88 = "19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d"
M90_RUN = 48964711709
S4_RUN = 48970502021
M96_RUN = 48968985623
S3_RUN = 48970638994
MARKER = "M99-S1-S4-UNIFIED-FIELD.json"
GAME = ("bin/dxvk_d3d9.dll", "bin/.l4d2bridge/L4D2Bridge32.exe",
        "bin/.l4d2bridge/L4D2Bridge64.exe",
        "bin/.l4d2bridge/d3d9vk_x64.dll",
        "bin/.l4d2bridge/bridge.conf")
SKIP_OLDER_S4 = ("measurement/s4_m90.py",\n                 "measurement/S4-M90-DIRECT-FIELD.md",\n                 "measurement/configs/C-v4-evidence.conf")
MAX_BYTES = 200_000_000


class Rejected(ValueError):
    pass


def need(value, why):
    if not value:
        raise Rejected("M99 FAIL CLOSED: " + why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def jd(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def readzip(path):
    path = Path(path)
    need(path.is_file() and 0 < path.stat().st_size < MAX_BYTES,
         "missing/oversized original source artifact ZIP")
    with zipfile.ZipFile(path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        need(len(infos) == len(set(i.filename for i in infos)) and len(infos) < 300,
             "ambiguous duplicated/oversized ZIP inventory")
        need(sum(i.file_size for i in infos) < MAX_BYTES, "unbounded extracted files")
        for item in infos:
            name = item.filename
            need(name and "\\" not in name and not name.startswith("/") and
                 not PurePosixPath(name).is_absolute() and
                 all(p not in ("", ".", "..") for p in name.split("/")),
                 "unsafe original archive member")
            mode = (item.external_attr >> 16) & 0xffff
            need(not stat.S_ISLNK(mode), "symlink inside source ZIP")
        return {i.filename: z.read(i.filename) for i in infos}


def assert_hashes(data, hashes, excluding, allow_extra=False):
    need(isinstance(hashes, dict) and\n         ((set(hashes) | set(excluding)) <= set(data) if allow_extra else\n          set(data) == set(hashes) | set(excluding)),
         "manifest does not cover the complete original payload")
    for path, expected in hashes.items():
        need(re.fullmatch(r"[a-f0-9]{64}", expected or "") and
             sha(data[path]) == expected, "source manifest mismatch " + path)


def original_s4(data, allow_extra=False):
    need("S4-M90-READY-INTEGRATION.json" in data and
         "M90-FULL-PAYLOAD.json" in data, "not original S4 complete M90")
    s4 = json.loads(data["S4-M90-READY-INTEGRATION.json"])
    m90 = json.loads(data["M90-FULL-PAYLOAD.json"])
    need(s4.get("schema") == "ldb.s4.m90.complete-official261-field-payload.v1"
         and s4.get("original_M88_source_SHA") == M88 and
         s4.get("same_M88_M90_x86_x64_DLLs_unmodified") is True and
         s4.get("gameplay_performance_P99_gain") is None,
         "S4 provenance, unchanged original binaries, or no-game-gain contract failed")
    assert_hashes(data, s4.get("all_payload_sha256"),\n                  {"S4-M90-READY-INTEGRATION.json"}, allow_extra=allow_extra)
    need(m90.get("schema") == "ldb.m90.research.field.payload.v1" and
         m90.get("accepted_source_commit") == M88 and
         m90.get("dxvk_261_sha256") == DXVK and
         m90.get("gameplay_validated") is False and
         m90.get("performance_gain_confirmed") is False,
         "original frozen M90 source identity changed")
    for path, expected in m90.get("files", {}).items():
        need(path in data and sha(data[path]) == expected,
             "original M90 native component/config changed: " + path)
    need(all(k in m90["files"] for k in GAME),
         "original complete x86/x64 game deployment missing")
    need(sha(data[GAME[3]]) == DXVK, "actual custom official261 backend DLL drift")
    need(data[GAME[4]] == data["measurement/configs/A.conf"],
         "original safe A default config drift")
    need("measurement/configs/C.conf" in data and
         "measurement/configs/C-Shader-v5.conf" in data and
         "measurement/S4-M97-PREREGISTERED-TEST.json" in data,
         "current S4 one-bundle test profiles/plan missing")
    pre = json.loads(data["measurement/S4-M97-PREREGISTERED-TEST.json"])
    need(pre.get("no_runtime_optimization_candidate_approved") is True and
         pre.get("do_not_build_or_test_M89_M93_M94_in_current_M97") is True and
         len(pre.get("order", [])) >= 2 and
         pre["order"][0].get("minimum_pairs") == 3 and
         pre["order"][1].get("minimum_pairs") == 5,
         "stale S4 plan requested M89 before same-source M90 A/A")
    return s4, m90


def original_m96(data):
    manifest = "M96-MEASUREMENT-ONLY-MANIFEST.json"
    need(manifest in data, "missing M96 complete S2/S3/S4/M91 module")
    idx = json.loads(data[manifest])
    need(idx.get("schema") == "ldb.m96.offline-measurement-unifier.v1" and
         idx.get("original_M90_SourceSHA") == M88 and
         idx.get("official_dxvk261_dll_sha256") == DXVK and
         idx.get("no_game_executables") is True and
         idx.get("m89_performance_fix_merged") is False and
         idx.get("measured_presentmon_p99_ms") is None,
         "M96 offline-only module identity/claim invalid")
    assert_hashes(data, idx.get("files_sha256"), {manifest})
    need("measurement/s2_source/s2_m90_source_reduction.py" in data and
         "measurement/s3_paths/s3_review_m90_paths.py" in data and
         "measurement/m91/m91-frozen-field-index.json" in data,
         "S2/S3/M91 tools missing from independently green M96 module")
    need(not any(n.lower().endswith((".exe", ".dll", ".pdb", ".lib")) for n in data),
         "offline M96 module has unexpected native binary")
    return idx


def original_s3(data):
    prefix = "measurement/s3_m95/"
    marker = prefix + "SHA256-MANIFEST.json"
    need(marker in data and len(data) == 6 and all(k.startswith(prefix) for k in data),
         "not original complete S3 M95 six-entry analysis module")
    manifest = json.loads(data[marker])
    need(manifest.get("schema") == "ldb.s3.m95.offline-drop-in-manifest.v1",
         "wrong S3 provenance schema")
    assert_hashes(data, {prefix+k:v for k,v in manifest.get("files", {}).items()},
                  {marker})
    result = json.loads(data[prefix + "S3-M95-ATTRIBUTION.json"])
    need(result.get("comparison", {}).get("p99_improvement") is None,
         "S3 falsely asserted measured game P99 improvement")
    return manifest


def merge(s4path, m96path, s3path):
    game = readzip(s4path)
    old = readzip(m96path)
    new = readzip(s3path)
    s4, m90 = original_s4(game)
    original_m96(old)
    original_s3(new)
    combined = dict(game)
    overridden = []
    for name, raw in old.items():
        if name in combined:
            # M96 deliberately carries an older S4 observer snapshot.
            need(name in SKIP_OLDER_S4 and name.startswith("measurement/"),
                 "unexpected ambiguous independent module conflict: " + name)
            overridden.append(name)
        else:
            need(name.startswith(("measurement/", "provenance/")) or
                 name == "M96-MEASUREMENT-ONLY-MANIFEST.json",
                 "unapproved M96 file destination")
            combined[name] = raw
    need(not (set(combined) & set(new)), "S3 overlaps another node's files")
    combined.update(new)
    extra = {
        "measurement/m98_field_preflight.py": (ROOT/"scripts/m98_field_preflight.py").read_bytes(),
        "measurement/m99_capture.py": (ROOT/"scripts/m99_capture.py").read_bytes(),
        "README-M99-FIELD.txt": (ROOT/"docs/IPC-3.0-M99-UNIFIED-REAL-GAME-FIELD.txt").read_bytes()
    }
    need(not (set(combined) & set(extra)), "new integration member collides")
    combined.update(extra)
    entry = {
        "schema": "ldb.ipc3.m99.unified-field.v1",
        "status": "SOURCE_LOCKED_READY_FOR_GAME_CAPTURE_NOT_GAME_TESTED",
        "source_runs": {"original_M90": M90_RUN, "S4_integrated_game": S4_RUN,
                        "M96_S2_S3_S4_M91": M96_RUN, "S3_M95": S3_RUN},
        "original_M88_sha": M88,
        "official_dxvk261_sha256": DXVK,
        "original_m90_files_sha256": {k:m90["files"][k] for k in GAME},
        "original_s4_full_zip_sha256": sha(Path(s4path).read_bytes()),
        "original_m96_zip_sha256": sha(Path(m96path).read_bytes()),
        "original_s3_zip_sha256": sha(Path(s3path).read_bytes()),
        "older_s4_overridden_by_current_s4": overridden,
        "timed_configs_original_unchanged": True,
        "source_FR6_in_original_M90": False,
        "S1_receiver_original_v4_v5": "already_in_frozen_M90",
        "S2_source_FR6": "OFFLINE_ONLY_IN_M96; NO_M90_GAME_FR6",
        "S3_host_dxvk_GPU_timers_in_timed_M90": None,
        "S4_real_display_P99": None,
        "M89_M93_M94_runtime_optimizations_included": False,
        "stable_main_release_modified": False,
        "gameplay_tested": False,
        "performance_gain_confirmed": False,
        "immutable_files_sha256": {k:sha(v) for k,v in sorted(combined.items())},
    }
    need(MARKER not in combined, "already integrated M99")
    combined[MARKER] = jd(entry)
    return combined


def verify(path):
    data = readzip(path)
    need(MARKER in data, "not complete M99 one-piece package")
    m = json.loads(data[MARKER])
    need(m.get("schema") == "ldb.ipc3.m99.unified-field.v1" and
         m.get("original_M88_sha") == M88 and
         m.get("official_dxvk261_sha256") == DXVK and
         m.get("source_runs", {}).get("S4_integrated_game") == S4_RUN and
         m.get("M89_M93_M94_runtime_optimizations_included") is False and
         m.get("gameplay_tested") is False and
         m.get("performance_gain_confirmed") is False and
         m.get("stable_main_release_modified") is False,
         "not the approved official261 frozen M90 integrated capture package")
    assert_hashes(data, m.get("immutable_files_sha256"), {MARKER})
    s4, orig = original_s4(data, allow_extra=True)
    need({k:orig["files"][k] for k in GAME} ==
         m.get("original_m90_files_sha256"),
         "actual native PE or default bridge.conf failed original SHA check")
    need(all(k in data for k in ("measurement/m99_capture.py",
                                "measurement/m98_field_preflight.py",
                                "measurement/s2_source/s2_m90_source_reduction.py",
                                "measurement/s3_paths/s3_review_m90_paths.py",
                                "measurement/s3_m95/S3-M95-ONE-PAGE.md",
                                "measurement/s4_m90.py",
                                "measurement/s4_m91.py")),
         "one or more S1-S4 delivery modules missing")
    return {"status": "M99_FULL_MATCHED_NATIVE_AND_S1_S4_MODULES_PASS",
            "members": len(data), "source_runs": m["source_runs"],
            "real_game_display_P99": None, "performance_gain_claim": False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd", required=True)
    a=sub.add_parser("build")
    a.add_argument("--s4", type=Path, required=True)
    a.add_argument("--m96", type=Path, required=True)
    a.add_argument("--s3", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a=sub.add_parser("verify")
    a.add_argument("--full", type=Path, required=True)
    args=p.parse_args()
    try:
        if args.cmd=="build":
            need(not args.out.exists(), "refuse to overwrite an earlier artifact")
            result=merge(args.s4,args.m96,args.s3)
            with zipfile.ZipFile(args.out,"x",zipfile.ZIP_DEFLATED,compresslevel=8) as z:
                for path,raw in sorted(result.items()):z.writestr(path,raw)
            print(json.dumps(verify(args.out),indent=2))
            print("M99_FULL_ZIP_SHA256",sha(args.out.read_bytes()))
        else:
            print(json.dumps(verify(args.full),indent=2))
    except (Rejected,KeyError,TypeError,OSError,ValueError,zipfile.BadZipFile) as ex:
        print(str(ex),file=sys.stderr)
        raise SystemExit(2)


if __name__=="__main__":
    main()

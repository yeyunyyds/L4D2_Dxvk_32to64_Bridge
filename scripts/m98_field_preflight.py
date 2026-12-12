#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M98: read-only frozen M90 package and comparison-profile preflight."""
import argparse
import hashlib
import json
import re
from pathlib import Path

EXPECTED_DXVK = "21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
EXPECTED_M88 = "19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d"
CONFIG_KEYS = ("experimental.m78Profile", "experimental.m80ShaderV5",
               "experimental.m84S3Telemetry", "experimental.m85RouteAudit")
EXPECTED = {"A": ("A", "False", "False", "False"),
            "C": ("C", "False", "False", "False"),
            "C-Shader-v5": ("C", "True", "False", "False")}
BINARIES = ("bin/dxvk_d3d9.dll", "bin/.l4d2bridge/L4D2Bridge32.exe",
            "bin/.l4d2bridge/L4D2Bridge64.exe",
            "bin/.l4d2bridge/d3d9vk_x64.dll")


class Reject(ValueError):
    pass


def require(ok, why):
    if not ok:
        raise Reject(why)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_config(path):
    result = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"([A-Za-z][A-Za-z0-9_.]*)\s*=\s*(\S+)", line)
        require(match is not None, "malformed config entry: " + str(path))
        key, value = match.groups()
        require(key not in result, "duplicate config key: " + key)
        result[key] = value
    return result


def inspect(root):
    root = Path(root)
    manifest_path = root / "M90-FULL-PAYLOAD.json"
    require(manifest_path.is_file(), "not an extracted original M90 field package")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest.get("schema") == "ldb.m90.research.field.payload.v1",
            "wrong M90 schema")
    require(manifest.get("accepted_source_commit") == EXPECTED_M88,
            "wrong M88 source")
    require(manifest.get("dxvk_261_sha256") == EXPECTED_DXVK,
            "wrong official261 backend")
    require(manifest.get("gameplay_validated") is False and
            manifest.get("performance_gain_confirmed") is False,
            "package incorrectly claims actual game performance")
    inventory = manifest.get("files")
    require(isinstance(inventory, dict) and len(inventory) >= 15,
            "invalid M90 payload inventory")
    for rel, digest in inventory.items():
        path = Path(rel)
        require(not path.is_absolute() and ".." not in path.parts and
                "\\" not in rel, "unsafe payload path")
        require(re.fullmatch(r"[a-f0-9]{64}", digest) is not None,
                "invalid inventory digest")
        f = root / path
        require(f.is_file() and not f.is_symlink(),
                "missing/linked package member: " + rel)
        require(sha(f) == digest, "modified frozen package member: " + rel)
    for path in BINARIES:
        require(path in inventory, "missing native component: " + path)
    configs = {}
    for profile in EXPECTED:
        name = "measurement/configs/" + profile + ".conf"
        require(name in inventory, "missing frozen profile: " + profile)
        values = parse_config(root / name)
        require(tuple(values.get(k) for k in CONFIG_KEYS) == EXPECTED[profile],
                "wrong route/diagnostic settings in " + profile)
        for key in ("client.apiWaitDiagnostics", "server.apiWaitDiagnostics",
                    "logApiCalls", "logServerCommands"):
            require(values.get(key) == "False",
                    "intrusive diagnostics enabled: " + key)
        configs[profile] = values
    a, c, v5 = (configs[k] for k in EXPECTED)
    require(set(a) == set(c) == set(v5), "mode config keys differ")
    require({k for k in a if a[k] != c[k]} == {"experimental.m78Profile"},
            "A/C must change only route selection")
    require({k for k in c if c[k] != v5[k]} == {"experimental.m80ShaderV5"},
            "C/v5 must change only Shader v5")
    require("bin/.l4d2bridge/bridge.conf" in inventory,
            "missing shipped default config")
    require(parse_config(root / "bin/.l4d2bridge/bridge.conf") == a,
            "original package default must remain A")
    require(sha(root / BINARIES[-1]) == EXPECTED_DXVK, "DXVK DLL drift")
    return {
        "schema": "ldb.ipc3.m98.field-preflight.v1",
        "status": "PACKAGE_READY_CAPTURE_NOT_ATTESTED",
        "frozen_source": EXPECTED_M88,
        "dxvk_sha256": EXPECTED_DXVK,
        "config_only_diffs": {
            "A_vs_C": ["experimental.m78Profile"],
            "C_vs_v5": ["experimental.m80ShaderV5"]},
        "component_sha256": {p: inventory[p] for p in BINARIES},
        "package_file_count": len(inventory),
        "missing_real_game_evidence": {
            "same_M90_A_game_sessions": None,
            "real_display_metric_and_swapchain": None,
            "raw_presentmon_frame_series": None,
            "ETW_loss_verified_zero": None,
            "A_A_noise_pairs": None,
            "A_vs_C_shader_v5_balanced_pairs": None,
            "displayed_p99_ms": None,
            "over_50ms_per_min": None},
        "preregistration": {
            "A_A_pairs": 3,
            "A_vs_v5_pairs": 5,
            "primary_scene": "horde_flashlight_on",
            "primary_metrics": ["displayed_P99_ms", "over_50ms_per_min"]},
        "can_claim_game_performance_gain": False,
        "new_binary_created": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.package_root), indent=2, sort_keys=True))
    except (Reject, OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, "M98 FAIL CLOSED: " + str(exc) + "\n")


if __name__ == "__main__":
    main()

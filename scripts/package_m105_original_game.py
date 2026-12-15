#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Package only a matched, successfully compiled M105 original-game experimental build.

Source-only/native CI is not proof of game CreateDevice, pixels, Reset or FPS.
The default installed bridge.conf stays legacy. The opt-in file is separate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import zipfile

FILES = {
    "bin/dxvk_d3d9.dll": ("client", 0x014c),
    "bin/.l4d2bridge/L4D2Bridge64.exe": ("host", 0x8664),
    "bin/.l4d2bridge/L4D2Bridge32.exe": ("host32", 0x014c),
    "bin/.l4d2bridge/d3d9vk_x64.dll": ("dxvk", 0x8664),
}
EXPORT = b"LdbDxvkM105QueryDirectSpanReceiverV2"
KEY = "client.m105OriginalGameSession"

def require(ok, reason):
    if not ok:
        raise ValueError("M105 PACKAGE REFUSED: " + reason)

def machine(data):
    require(len(data) > 0x80 and data[:2] == b"MZ", "invalid PE DOS header")
    offset = struct.unpack_from("<I", data, 0x3c)[0]
    require(offset + 24 <= len(data) and data[offset:offset+4] == b"PE\0\0", "invalid PE header")
    return struct.unpack_from("<H", data, offset+4)[0]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(client, host, host32, dxvk, config, output, source_commit, workflow_run):
    require(re.fullmatch(r"[a-f0-9]{40}", source_commit) is not None, "immutable source commit required")
    require(not output.exists(), "refuse to replace existing experiment")
    source = {"client": client, "host": host, "host32": host32, "dxvk": dxvk}
    entries = {}
    for dest, (kind, expected_machine) in FILES.items():
        data = source[kind].read_bytes()
        require(machine(data) == expected_machine, "wrong PE architecture " + kind)
        if kind == "dxvk":
            require(EXPORT in data, "actual original M105 public UID-V2 export absent")
            require(b"Direct3DCreate9" in data, "DXVK D3D9 device export absent")
        entries[dest] = data
    conf = config.read_text("utf-8")
    found = re.findall(r"(?im)^\s*" + re.escape(KEY) + r"\s*=\s*(True|False)\s*$", conf)
    require(found == ["False"], "default game mode must be exactly one explicit False")
    draw_modes = re.findall(r"(?im)^\s*client\.m105OriginalDrawMode\s*=\s*([012])\s*$", conf)
    require(draw_modes == ["0"], "frozen-game diagnostic bundle must default to handshake-only Draw mode 0")
    require(re.search(r"(?im)^client.targetProcess\s*=\s*left4dead2\.exe\s*$", conf) is not None,
            "test target must be real game")
    require(re.search(r"(?im)^forceX64Server\s*=\s*True\s*$", conf) is not None,
            "real Host must be x64")
    entries["bin/.l4d2bridge/bridge.conf"] = conf.encode("utf-8")
    on = re.sub(r"(?im)^(\s*" + re.escape(KEY) + r"\s*=\s*)False(\s*)$", r"\1True\2", conf)
    require(on != conf and on.count(KEY) == 1, "single opt-in not generated")
    entries["M105-EXPLICIT-OPTIN.bridge.conf"] = on.encode("utf-8")
    manifest = {
        "schema": "ldb.m105.original-game-matched-experimental.v1",
        "source_commit": source_commit,
        "github_actions_run": workflow_run,
        "official_dxvk_upstream": "2b1a284f8453baa2bd193709b67e5183074c74ba",
        "original_m100_sha256": "1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff",
        "client_x86_host_x64": True,
        "compat_host32_same_source_disabled_m105": True,
        "default_opt_in_enabled": False,
        "original_draw_mode_default": 0,
        "previous_continuous_draw_gameplay_frozen": True,
        "mode0_handshake_menu_reset_blocked_in_real_game": True,
        "screen_updates_unverified_in_mode0": True,
        "gameplay_validated": False,
        "real_game_create_device_accepted": None,
        "real_game_first_frame": None,
        "real_game_reset_confirmed": None,
        "high_pressure_p99_ms": None,
        "published_release": False,
        "files_sha256": {k: sha(v) for k,v in sorted(entries.items())},
    }
    entries["M105-BUILD-INFO.json"] = (json.dumps(manifest, indent=2, sort_keys=True)+"\n").encode()
    entries["M105-READ-ME-FIRST.txt"] = (
        "M105 original-game matched EXPERIMENT — NOT A RELEASE\n"
        "This build passed only source/CI native tests. In-game activation, pixels, Reset and speed are not verified.\n"
        "It MUST NOT be mixed with a different bridge build or backend DLL.\n"
        "The included x86 Host32 is source-matched legacy compatibility ONLY. M105 requires the x64 Host.\n"
        "No software is automatically installed. Back up the full existing bin/.l4d2bridge folder and bin/dxvk_d3d9.dll.\n"
        "The included bin/.l4d2bridge/bridge.conf keeps client.m105OriginalGameSession = False.\n"
        "WARNING: previous opt-in continuous M105 Draw tests showed a frozen screen, despite successful CreateDevice and first V2 block.\n"
        "For freeze isolation, client.m105OriginalDrawMode defaults to 0 even when M105OriginalGameSession is True.\n"
        "DrawMode 0 = authenticated original M105 handshake/S3, then ordinary legacy Draw.\n"
        "KNOWN REAL-GAME FAILURE: Mode0 menu Reset is denied with D3DERR_DEVICELOST; a frozen menu screen was reproduced.\n"
        "Even mode0 is NOT currently safe or proven playable; do not rerun until Reset lifecycle is implemented.\n"
        "DrawMode 1 = at most one attempted typed Draw then NEW, separately ordered legacy Draw calls.\n"
        "DrawMode 2 = continuous typed Draw; known frozen-screen regression, NOT for ordinary play.\n"
        "Present calls may return S_OK while the displayed picture remains frozen.\n"
        "Do not treat Host Present count, first MUP1 accepted, or process uptime as proof of live image updates.\n"
        "To explicitly opt into a disposable LOCAL TEST only, replace that config with the separate\n"
        "M105-EXPLICIT-OPTIN.bridge.conf after making a backup; restart game and Host completely.\n"
        "Check for M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED and M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED.\n"
        "Host decline means legacy; missing/ambiguous ACK fails closed, not a free legacy retry.\n"
        "A selected MUP1 device currently fails closed on Reset. Do not use as a normal gameplay build.\n"
        "Restore the full backed up files to roll back. No performance claims are made.\n"
    ).encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as f:
        for name, data in sorted(entries.items()):
            f.writestr(name, data)
    print("M105_MATCHED_SOURCE_CI_EXPERIMENT_BUNDLE_PASS sha256=" + sha(output.read_bytes()) +
          " source=" + source_commit + " gameplay=unverified")

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for key in ("client", "host", "host32", "dxvk", "config", "out"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--run-id", required=True)
    args=parser.parse_args()
    build(args.client, args.host, args.host32, args.dxvk, args.config, args.out,
          args.source_commit, args.run_id)

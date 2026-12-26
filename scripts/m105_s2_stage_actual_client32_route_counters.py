#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Install #153 only into the prepared C53 Client32 source after M #157.
No original API behavior changes; no new epoch, legacy send or GPU claims.
Run on a disposable source tree. A separate explicit compile flag enables counts.
"""
import hashlib
import json
from pathlib import Path
from prepare_m105_s2_draw_route_counter_header import generate

ROOT = Path(__file__).resolve().parents[1]
CANON = ROOT / "experiments/ipc-3.0/direct-span"
BASE = ROOT / ".deps/dxvk-remix/bridge/src"
DEST = BASE / "util/ipc_full"
HEADER = "m105_original_client_resource_callsites.h"
COUNTER = "m105_s2_draw_route_counters.h"
DEVICE = "client/d3d9_device.cpp"
NEXT = "m105_original_create_device_client.h"
PREV = ROOT / "work/m105-m-actual-client32-next-epoch-witness.json"
OUT = ROOT / "work/m105-s2-actual-client32-route-counter-stage.json"
SCHEMA = "ldb.m105.s2.real-client32-indexed-route-counter-stage.v1"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stage(root, prev):
    dest = root / "util/ipc_full"
    device = (root / DEVICE).read_bytes()
    next_header = (dest / NEXT).read_bytes()
    raw = (dest / HEADER).read_bytes()
    counter = (CANON / COUNTER).read_bytes()
    if (prev.get("schema") != "ldb.m105.m.actual-original-client32-verified-next-epoch-source.v1"
        or not prev.get("actual_original_x86_Client32_source_staged")
        or prev.get("game_run") is not False
        or prev.get("new_original_0xfffd_offer_sent") is not False
        or prev.get("new_original_Host_S3_attached") is not False
        or prev.get("draw_v2_proven") is not False):
        raise ValueError("not the verified #157 source stage")
    if (prev["source_sha256"][DEVICE]["after"] != sha(device)
        or prev["source_sha256"][NEXT]["after"] != sha(next_header)):
        raise ValueError("actual prepared Client32 source SHA drift")
    if (device.count(b"originalIndexedDraw<DeviceBridge>(") != 1
        or device.count(b'm105Draw==ldb_m105_client_lifecycle::IndexedDrawRoute::OriginalTypedPublished') != 2
        or device.count(b'm105Draw==ldb_m105_client_lifecycle::IndexedDrawRoute::StopNoReplay') != 1):
        raise ValueError("real original indexed dispatch anchor drift")
    if (dest / COUNTER).exists():
        raise ValueError("duplicate counter staging")
    if raw.replace(b"\r\n", b"\n") != (CANON / HEADER).read_bytes().replace(b"\r\n", b"\n"):
        raise ValueError("prepared route header differs from reviewed canonical source")
    after = generate(raw)
    if after.count(b"noteOriginalIndexedRoute(ldb_m105_s2::Outcome::") != 8:
        raise ValueError("expected eight observed original return sites")
    if b"#if defined(LDB_M105_S2_DRAW_COUNTERS) && LDB_M105_S2_DRAW_COUNTERS" not in after:
        raise ValueError("missing default-off counter switch")
    # No changes to real device dispatch or M #157 verified source.
    (dest / COUNTER).write_bytes(counter)
    (dest / HEADER).write_bytes(after)
    return {
        "schema": SCHEMA,
        "actual_original_indexed_route_source_staged": True,
        "route_return_sites": 8,
        "default_off_compile_flag": "LDB_M105_S2_DRAW_COUNTERS",
        "extra_ipc_commands": 0,
        "per_draw_logs_added": 0,
        "device_cpp_sha256_unchanged": sha(device),
        "m_next_epoch_header_sha256_unchanged": sha(next_header),
        "header_before_sha256": sha(raw),
        "header_after_sha256": sha(after),
        "counter_header_sha256": sha(counter),
        "legacy_send_proven": False,
        "all_draw_apis_covered": False,
        "epoch_partition_proven": False,
        "snapshot_emission_installed": False,
        "game_run": False,
        "player_package": False,
        "fps_proven": False,
    }

def main():
    if OUT.exists():
        raise ValueError("duplicate stage receipt")
    report = stage(BASE, json.loads(PREV.read_text("utf-8")))
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", "utf-8")
    print("S2_M105_REAL_CLIENT32_INDEXED_COUNTER_STAGED sites=8 default_off=1 epoch_proven=0")
if __name__ == "__main__":
    main()

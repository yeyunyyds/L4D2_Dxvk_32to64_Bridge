#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Candidate 33: opt-in Host receiver wait span; no queue/protocol changes.

Run after PSCS Native + C30 buffer + C32 generic-state diagnostic overlays.
Modifies only the generated matching Bridge checkout and updates the source
identity manifest; never touches stable main, the frozen fallback or game code.
"""
import hashlib
import json

from prepare_pscs_bridge_adapter import ROOT

BRIDGE = ROOT / ".deps/dxvk-remix/bridge/src"
MANIFEST = ROOT / "work/pscs-native-hotpath/overlay-manifest.json"
C32 = ROOT / "work/pscs-host-state-backend-probe/manifest.json"
OUT = ROOT / "work/pscs-host-rx-wait-probe"


def once(source, needle, replacement):
    actual = source.count(needle)
    if actual != 1:
        raise RuntimeError("C33 exact Host receiver seam mismatch: " + needle[:90]
                           + f" count={actual}")
    return source.replace(needle, replacement, 1)


def instrument(header, server):
    header = once(header,
        "HostBufferPrepare, HostBufferCopy, Count",
        "HostBufferPrepare, HostBufferCopy, HostReceiveWait, Count")
    header = once(header,
        '"host_buffer_prepare", "host_buffer_copy"',
        '"host_buffer_prepare", "host_buffer_copy", "host_receive_wait"')
    header = once(header,
        "host_buffer_probe=1",
        "host_buffer_probe=1 host_rx_wait_probe=1")
    original = "while (!done && DeviceBridge::waitForCommand() == Result::Success) {"
    wrapped = """while (!done && ([&]() {
    l4d2_api_wait::Span hostReceiveWait(l4d2_api_wait::Metric::HostReceiveWait);
    return DeviceBridge::waitForCommand();
  }()) == Result::Success) {"""
    server = once(server, original, wrapped)
    if server.count("DeviceBridge::waitForCommand()") != 1:
        raise RuntimeError("C33 would alter number of Host receive invocations")
    return header, server


def install():
    if not MANIFEST.exists() or not C32.exists():
        raise RuntimeError("C33 requires Native + C30 + C32 prepared overlays")
    c32 = json.loads(C32.read_text(encoding="utf-8"))
    if not c32.get("default_off") or c32.get("method_count") != 9:
        raise RuntimeError("C32 prerequisite validation failed")
    paths = [BRIDGE / "util/api_wait_diagnostics.h", BRIDGE / "server/main.cpp"]
    old = [p.read_text(encoding="utf-8") for p in paths]
    edits = json.loads(MANIFEST.read_text(encoding="utf-8"))
    server_key = paths[1].relative_to(ROOT).as_posix()
    if hashlib.sha256(old[1].encode()).hexdigest() != c32["host_sha256"]:
        raise RuntimeError("C32 Host source receipt mismatch")
    for p, source in zip(paths, old):
        key = p.relative_to(ROOT).as_posix()
        if edits.get(key, {}).get("after") != hashlib.sha256(source.encode()).hexdigest():
            raise RuntimeError("C33 Native manifest prerequisite mismatch: " + key)
    updated = instrument(*old)
    hashes = {}
    for p, before, after in zip(paths, old, updated):
        key = p.relative_to(ROOT).as_posix()
        previous_hash = hashlib.sha256(before.encode()).hexdigest()
        after_hash = hashlib.sha256(after.encode()).hexdigest()
        p.write_text(after, encoding="utf-8", newline="\n")
        edits[key]["after"] = after_hash
        hashes[key] = {"before_sha256": previous_hash, "after_sha256": after_hash}
    MANIFEST.write_text(json.dumps(edits, indent=2)+"\n", encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    receipt = {
        "schema": "pscs-host-rx-wait-probe-1",
        "default_off": True,
        "new_metric": "host_receive_wait",
        "api_class": "Other",
        "host_receive_calls_per_iteration": 1,
        "reuses_wait_policy": True,
        "new_ipc_fields": 0,
        "source_hashes": hashes,
        "limitation": "wall duration inside Host waitForCommand includes idle waiting, spin, scheduling and command retrieval; not CPU consumption or per-command queue latency",
    }
    (OUT / "manifest.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print("PSCS_HOST_RX_WAIT_PROBE_PREPARED", json.dumps(receipt), flush=True)


if __name__ == "__main__":
    install()

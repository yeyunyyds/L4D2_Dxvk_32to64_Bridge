# SPDX-License-Identifier: MIT
# Copyright (c) 2026 yeyunyyds.
"""F06: isolate build identity, retention policy, and CreateDevice wait.

All changes are outer application/build adaptations. The original seven IPC
blobs and Host reader-credit block remain exact. No runtime admission.
"""
from pathlib import Path
import argparse
import json
import re

from prepare_ipc1_nvidia_original import ROOT, PINNED, prepare, assert_bytes
from prepare_ipc1_full_port_surface import once, sha
from prepare_ipc1_full_port_reset_present import stage as stage_reset

HOST = "bridge/src/server/main.cpp"
BASE = "bridge/src/client/d3d9_device_base.cpp"
PB = "bridge/src/client/pageblock_runtime.h"
RET = "bridge/src/client/retention_runtime.h"
CONTROL = "bridge/src/client/pageblock_control.cpp"
MESON = "bridge/meson.build"
CLIENT = "bridge/src/client/d3d9_lss.cpp"
CREDIT_START = "    *DeviceBridge::getReaderChannel().serverDataPos = DeviceBridge::get_data_pos();\n"
CREDIT_END = "    const auto count = DeviceBridge::end_read_data();"
CREDIT_SHA = "aa28b2128e224257bc87c62f8437a276954486a38b16d08d2331aea352ad2f94"

def stage(source):
    source = source.resolve()
    assert_bytes(source)
    paths = (BASE, PB, RET, CONTROL, MESON)
    data = {p: (source / p).read_text(encoding="utf-8") for p in paths}
    # Same timeout ABI mistake as F05 Reset, but before a device exists.
    base = data[BASE]
    base = once(base, """  if (Result::Success != DeviceBridge::waitForCommand(
      Commands::Bridge_Response, createDeviceTimeout, nullptr, true, currentUID)) {""",
    """  const auto receivedCreate = [&]() {
    const ULONGLONG start = GetTickCount64();
    while (gbBridgeRunning) {
      const ULONGLONG elapsed = GetTickCount64() - start;
      if (elapsed >= createDeviceTimeout) { return false; }
      const DWORD slice = (std::min)(static_cast<DWORD>(100), static_cast<DWORD>(createDeviceTimeout - elapsed));
      Result result;
      const Header header = DeviceBridge::getReaderChannel().commands->peek(result, slice);
      if (result == Result::Success) {
        return gbBridgeRunning && header.command == Commands::Bridge_Response && header.pHandle == currentUID;
      }
      if (result != Result::Timeout) { return false; }
    }
    return false;
  }();
  if (!receivedCreate) {
    gbBridgeRunning = false; // do not let a late create reply reach a later RPC""")
    data[BASE] = base

    # Preserve memory/shadow machinery but disallow backing-data eviction in
    # this unadmitted profile. Config and runtime-control paths must agree.
    pb = data[PB]
    pb = once(pb, """    context.supported = !bridge_util::Config::getOption<bool>("useSharedHeap", false)
      && bridge_util::Config::getOption<bool>("server.useVanillaDxvk", true);""",
    """    if (context.policy != Policy::Keep) {
      bridge_util::Logger::warn("IPC1 full-port: retention policy forced to keep; recovery not admitted");
    }
    context.policy = Policy::Keep;
    context.supported = false; // no destructive eviction until recovery is validated""")
    data[PB] = pb
    ret = data[RET]
    ret = once(ret, '    context.enabled = bridge_util::Config::getOption<std::string>("client.pageBlockRetentionPolicy", "keep") == "learned-aggressive";',
               '    context.enabled = false; // IPC1 full-port: do not open or learn from shared retention DB')
    ret = once(ret, "    context.enabled = enabled;\n    if (enabled) { initialize(); }",
               "    (void)enabled;\n    context.enabled = false; // reject direct re-enable in this profile")
    data[RET] = ret
    control = data[CONTROL]
    control = once(control, """      if (request->value > 2) { return E_INVALIDARG; }
      l4d2_memory::sample(true, "pageblock-gc-before");""",
    """      if (request->value > 2) { return E_INVALIDARG; }
      if (!c.supported) { return E_ACCESSDENIED; } // all explicit GC modes gated
      l4d2_memory::sample(true, "pageblock-gc-before");""")
    data[CONTROL] = control

    # Both binaries already compare BRIDGE_VERSION at launch. Give this
    # profile a distinct identity even when a manual build omits the env var.
    # CI supplies a unique source commit; prohibit ambiguous manual builds.
    meson = data[MESON]
    meson = once(meson, """if fork_build_id != ''
  full_version = fork_build_id
  message('L4D2 fork build: ' + full_version)
endif""",
    """if fork_build_id == ''
  error('IPC1 full-port requires L4D2_BRIDGE_BUILD_ID (same immutable source revision for both roles)')
endif
full_version = 'ipc1-full-port-' + fork_build_id
message('L4D2 fork build: ' + full_version)""")
    data[MESON] = meson
    host = (source / HOST).read_text(encoding="utf-8")
    client = (source / CLIENT).read_text(encoding="utf-8")
    for token, body in (("wcscmp(argList[1], BRIDGE_VERSION_W) != 0", host),
                        ('cmdSS << " " << BRIDGE_VERSION;', client)):
        if token not in body:
            raise ValueError("matched build identity guard missing: " + token)
    if host.count(CREDIT_START) != 1 or host.count(CREDIT_END) != 1:
        raise ValueError("original Host credit block anchors drift")
    credit = host[host.index(CREDIT_START):host.index(CREDIT_END)]
    if sha(credit) != CREDIT_SHA:
        raise ValueError("original Host credit block digest drift")
    for p, body in data.items():
        (source / p).write_text(body, encoding="utf-8", newline="\n")
    # Restrict residual API scan to live Client/Host C++ sources. Some
    # standalone unused utility headers intentionally retain definitions.
    forbidden = (
        r"\bbridge_data::(?:fields|payload)\s*\(",
        r"\b(?:DeviceBridge|ModuleBridge)::(?:healthy|faultChannel|reportFault|pinRead|unpinRead|reservedData|destroyReadPins)\s*\(",
        r"\b(?:DeviceBridge|ModuleBridge)::get_packet\s*<",
        r"\b(?:c|command)\.(?:finish|abort)\s*\(",
        r"\bldb_c32::ApiEntryScope\b",
    )
    hits = []
    count = 0
    for role in ("client", "server"):
        for p in sorted((source / "bridge/src" / role).rglob("*")):
            if p.suffix not in (".h", ".cpp") or not p.is_file():
                continue
            count += 1
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if any(re.search(pat, line) for pat in forbidden):
                    hits.append(f"{p.relative_to(source)}:{i}:{line.strip()}")
    if hits:
        raise ValueError("residual later transport API references: " + "\n".join(hits))
    assert_bytes(source)
    receipt = {
        "profile": "IPC1-full-port-F06-source-convergence",
        "original_seven_unchanged": True,
        "original_credit_sha256": CREDIT_SHA,
        "outer_files_sha256": {p: sha(body) for p, body in data.items()},
        "client_server_source_files_scanned": count,
        "selected_later_api_hits": hits,
        "build_identity_prefix": "ipc1-full-port-",
        "build_identity_env_required": True,
        "create_device_wait_total_budget": True,
        "pageblock_policy": "keep",
        "destructive_gc_allowed": False,
        "retention_db_enabled": False,
        "runtime_verified": False,
        "mixed_binary_rejection_runtime_verified": False,
        "player_ready": False,
        "original_liveness_negative_still_applies": True,
    }
    out = ROOT / "work/ipc1-full-port-convergence.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("IPC1_FULL_PORT_CONVERGENCE_STAGED", json.dumps(receipt, sort_keys=True))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=ROOT / ".deps/ipc1-full-port-surface")
    a = p.parse_args()
    if a.source.exists():
        p.error("fresh source path required")
    prepare(a.source)
    from prepare_ipc1_full_port_query_state import stage as stage_query
    stage_query(a.source)
    stage_reset(a.source)
    stage(a.source)

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Matched experimental Host-only receiver wait policy attribution.

The generated fixture is isolated from actual game binaries. No IPC protocol,
x86 client reply path, or production package modification.
"""
import hashlib
import json
import os
import statistics
import subprocess
import sys
from profile_pscs_native_gears import CpuPlacement, trial, ROOT, BIN, COUNT

OUT = ROOT / "work/pscs-native-wake-profile"
SPINS = (128, 512)
BATCHES = (8, 32)
MODES = ("state", "mixed")
REPETITIONS = 8


def prepare():
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/prepare_pscs_native_hotpath.py"), "matched"],
        cwd=ROOT, check=True
    )
    p = ROOT / "work/ipc-full-native/ipc_full/message_queue.h"
    s = p.read_text(encoding="utf-8")
    marker = "  Header peek(bridge_util::Result &result, uint32_t timeout = 0, std::atomic<bool> *early = nullptr) {"
    current = """timeout ? timeout : 2000,
#if defined(REMIX_BRIDGE_CLIENT)
              128,
#else
              (m_batch >= 32 ? 512u : 128u),
#endif
              shared.cold.producerPid.load(), metrics"""
    profile = """timeout ? timeout : 2000,
#if defined(REMIX_BRIDGE_CLIENT)
              128,
#else
              profileHostReceiveSpins(),
#endif
              shared.cold.producerPid.load(), metrics"""
    insertion = """  static uint32_t profileHostReceiveSpins() {
    static const uint32_t spins=[] {
      const char* s=std::getenv("LDB_PSCS_TEST_RX_SPINS");
      if(!s)throw std::runtime_error("missing test Host RX spins");
      const auto n=std::strtoul(s,nullptr,10);
      if(n!=128u&&n!=512u)
        throw std::runtime_error("invalid test Host RX spins");
      return static_cast<uint32_t>(n);
    }();
    return spins;
  }
"""
    for seam in (marker, current, '#include "pscs_stream.h"'):
        if s.count(seam) != 1:
            raise RuntimeError("Host-only wake fixture seam changed: " + seam[:80])
    s = s.replace('#include "pscs_stream.h"', '#include "pscs_stream.h"\n#include <cstdlib>', 1)
    s = s.replace(marker, insertion + marker, 1)
    s = s.replace(current, profile, 1)
    if "128,\n#else\n              profileHostReceiveSpins()" not in s:
        raise RuntimeError("Client wait spin was modified in the test fixture")
    p.write_text(s, encoding="utf-8")
    print("PSCS_HOST_ONLY_RX_SPINS_FIXTURE_PASS", flush=True)


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    placement = CpuPlacement()
    variants = (("production", 128), ("native", 128), ("native", 512))
    data = dict(
        count=COUNT, fixture_only=True, host_only=True, client_reply_spin=128,
        host_receiver_spins=SPINS,
        platform=sys.platform, cpu_masks=placement.core_masks,
        cpu_affinity_isolated=placement.isolated, repetitions=REPETITIONS,
        binaries={n: hashlib.sha256((BIN / n).read_bytes()).hexdigest()
                  for n in ("transport-client32.exe", "transport-host64.exe")},
        rows=[]
    )
    summary = []
    try:
        for mode in MODES:
            for batch in BATCHES:
                rows = []
                for iteration in range(-1, REPETITIONS):
                    rotated = variants[iteration % len(variants):] + variants[:iteration % len(variants)]
                    order = tuple(reversed(rotated)) if iteration % 2 else rotated
                    for variant, spins in order:
                        os.environ["LDB_PSCS_TEST_RX_SPINS"] = str(spins)
                        row = trial(placement, mode, batch, variant, iteration)
                        row["host_receiver_spins"] = spins
                        rows.append(row)
                        data["rows"].append(row)
                        (OUT / "raw.json").write_text(
                            json.dumps(data, indent=2) + "\n", encoding="utf-8"
                        )
                        if not row["valid"]:
                            raise RuntimeError(f"Host RX profile failure: {row}")
                groups = {
                    (variant, spins): {
                        r["iteration"]: r for r in rows
                        if r["iteration"] >= 0 and r["variant"] == variant
                        and r["host_receiver_spins"] == spins
                    }
                    for variant, spins in variants
                }
                indices = sorted(set.intersection(*(set(g.keys()) for g in groups.values())))
                if len(indices) != REPETITIONS:
                    raise RuntimeError("Incomplete Host RX paired trials")
                baseline = groups[("production", 128)]
                low = groups[("native", 128)]
                high = groups[("native", 512)]

                def complete(g, i):
                    return g[i]["metrics"]["client"]["complete_ns"]

                def ratio(left, right):
                    values = [complete(left, i) / complete(right, i) for i in indices]
                    return dict(
                        median=statistics.median(values),
                        minimum=min(values), maximum=max(values),
                        pairs=len(values)
                    )

                item = dict(
                    mode=mode, batch=batch,
                    native_512_vs_128=ratio(low, high),
                    native_vs_compat={
                        "128": ratio(baseline, low),
                        "512": ratio(baseline, high),
                    },
                    role_cycles_per_command={
                        str(spin): {
                            role: statistics.median(
                                sub[i]["metrics"][role]["cycles"] / COUNT for i in indices
                            )
                            for role in ("client", "host")
                        }
                        for spin, sub in ((128, low), (512, high))
                    }
                )
                summary.append(item)
                (OUT / "summary.json").write_text(
                    json.dumps(summary, indent=2) + "\n", encoding="utf-8"
                )
                print("PSCS_HOST_RX_PROFILE", json.dumps(item), flush=True)
        print("PSCS_HOST_RX_PROFILE_PASS", len(summary), "groups", flush=True)
    finally:
        os.environ.pop("LDB_PSCS_TEST_RX_SPINS", None)


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    elif len(sys.argv) == 1:
        run()
    else:
        raise SystemExit("usage: profile_pscs_native_wake.py [--prepare]")

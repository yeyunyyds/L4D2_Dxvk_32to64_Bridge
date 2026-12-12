#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M73: opt-in ACTUAL x64 Host D3D9 Draw route audit for C53/C63.

Applied after C53, before C63, in a disposable pinned Bridge checkout.
It does not change IPC, the DXVK ABI, Draw semantics or production defaults.
Only entering a scalar Draw switch and a successful resource-bound v3 receiver
submission can produce audit receipts. No receipt is emitted for a rejected
or partially executed native submission.
"""
import hashlib
import json
from pathlib import Path

from prepare_pscs_bridge_adapter import ROOT, UTIL, once

MANIFEST = ROOT / "work/pscs-native-hotpath/overlay-manifest.json"
OUT = ROOT / "work/pscs-m73-host"
FLAG = "LDB_M73_ROUTE_PROOF"


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    target = UTIL.parent / "server/main.cpp"
    key = target.relative_to(ROOT).as_posix()
    old = target.read_text(encoding="utf-8")
    if manifest.get(key, {}).get("after") != hashlib.sha256(old.encode()).hexdigest():
        raise RuntimeError("M73 refuses non-C53 x64 Host source")

    # C53 already inserts gC55RealHostResetSeen into this same source. Using
    # that bit keeps the route classes tied to successful Reset, not timing.
    updated = once(
        old,
        "static std::atomic<bool> gC55RealHostResetSeen{false};",
        """static std::atomic<bool> gC55RealHostResetSeen{false};
// M73: off in all ordinary runtimes; initialize once from Host environment.
static const bool gM73RouteProof=[] {
  char flag[4]{};
  return GetEnvironmentVariableA("LDB_M73_ROUTE_PROOF",flag,sizeof(flag))==1
    && flag[0]=='1';
}();""",
    )

    # Two separate *actual* Host Draw handlers exist:
    # (1) the bridge's Native scalar fast-handler, when Native packets do not
    #     match a complete direct-DXVK Draw prefix;
    # (2) the original generic command switch (including DrawUP variants).
    # Count BOTH paths; neither should run for a native-v3 consumed Draw.
    scalar_cases = [
        ("IDirect3DDevice9Ex_DrawPrimitive", "DRAW"),
        ("IDirect3DDevice9Ex_DrawIndexedPrimitive", "INDEXED_DRAW"),
        ("IDirect3DDevice9Ex_DrawPrimitiveUP", "DRAW_UP"),
        ("IDirect3DDevice9Ex_DrawIndexedPrimitiveUP", "INDEXED_DRAW_UP"),
    ]
    for opcode, label in scalar_cases:
        seam = f"      case {opcode}:\n      {{"
        replacement = f"""      case {opcode}:
      {{
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
        // Scalar handlers compile in the x86 Client too: audit globals
        // only exist in the x64 Host experimental direct-path build.
        if(gM73RouteProof)
          Logger::info(gC55RealHostResetSeen.load(std::memory_order_acquire)
            ? "M73_SCALAR_ROUTE_POST_RESET_{label}"
            : "M73_SCALAR_ROUTE_PRE_RESET_{label}");
#endif"""
        updated = once(updated, seam, replacement)

    # The existing Native scalar callback executes an ordinary Host COM
    # Draw without entering the original generic command switch. Without
    # these two receipts, the M73 baseline falsely reports zero Draws.
    for opcode, label in [
        ("IDirect3DDevice9Ex_DrawPrimitive", "DRAW"),
        ("IDirect3DDevice9Ex_DrawIndexedPrimitive", "INDEXED_DRAW"),
    ]:
        seam = f"}} else if(command==Commands::{opcode}) {{"
        replacement = f"""}} else if(command==Commands::{opcode}) {{
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
        if(gM73RouteProof)
          Logger::info(gC55RealHostResetSeen.load(std::memory_order_acquire)
            ? "M73_SCALAR_ROUTE_POST_RESET_{label}"
            : "M73_SCALAR_ROUTE_PRE_RESET_{label}");
#endif"""
        updated = once(updated, seam, replacement)

    # M79: the DXVK receiver may execute TWO Draws from one Native
    # prefix. The old marker was once per prefix, hence M73 would falsely
    # report 3/4 despite M75 confirming all eight Draw UID executions.
    # Count at the actual post-submit UID acknowledgement for each Draw.
    # This is still diagnostic-only: M73 logging is OFF in timed captures.
    marker = """          const auto* body=blockBytes+cursor+sizeof(h);
          const auto command=static_cast<Commands::D3D9Command>(h.opcode);"""
    updated = once(
        updated, marker,
        marker + """
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
          if(gM73RouteProof && c54BoundResources &&
             (command==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
              command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive))
            Logger::info(gC55RealHostResetSeen.load(std::memory_order_acquire)
              ? "M73_DIRECT_ROUTE_POST_RESET_RESOURCE_DRAW_ACCEPTED"
              : "M73_DIRECT_ROUTE_PRE_RESET_RESOURCE_DRAW_ACCEPTED");
#endif""",
    )

    target.write_text(updated, encoding="utf-8", newline="\n")
    manifest[key]["after"] = hashlib.sha256(updated.encode()).hexdigest()
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "overlay-manifest.json").write_text(
        json.dumps({key: manifest[key]}, indent=2) + "\n", encoding="utf-8")
    print("M73_REAL_HOST_OPT_IN_DRAW_ROUTE_AUDIT_OVERLAY_PASS", 7)


if __name__ == "__main__":
    main()

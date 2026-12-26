#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opt-in staging of a read-only accessor on the actual pinned LDB owned map.
No Host command path, ownership mutation, promotion, or ACK is installed."""
import argparse
import pathlib
import s1_m105_audit_implicit_reset_lifetime as audit

ANCHOR="  auto m105P0OwnedReferences() const noexcept {return m_entries.size();}\n"
ACCESSOR=(
    "  // S1: read only, on the original FIFO owner; no COM calls.\n"
    "  bool m105OwnsExactRootReference(uint32_t handle, IUnknown* object) const noexcept {\n"
    "    const auto entry=m_entries.find(handle);\n"
    "    return object && entry!=m_entries.end() && entry->second.owner==0 &&\n"
    "           entry->second.object==object;\n"
    "  }\n"
)
def original_and_staged():
    audit.analyze()
    original=audit.added_file(audit.PATCH.read_text(encoding="utf-8"),
                             "bridge/src/server/swapchain_references.h")+"\n"
    anchor="class SwapchainReferences {\npublic:\n"
    if original.count(anchor)!=1:
        raise RuntimeError("original owned map class drift")
    prior=original.replace(anchor,anchor+
        "  // Lab-only read-only inventory of ACTUAL adopted Host COM refs.\n"
        "  // Host single-owner original FIFO only; not a COM getter/Release.\n"+
        ANCHOR)
    if prior.count(ANCHOR)!=1 or "m105OwnsExactRootReference" in prior:
        raise RuntimeError("original owned map inventory drift")
    staged=prior.replace(ANCHOR,ANCHOR+ACCESSOR)
    return prior,staged

def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stage-map",type=pathlib.Path)
    mode.add_argument("--native-fixture",type=pathlib.Path)
    args=parser.parse_args()
    prior,staged=original_and_staged()
    if args.stage_map:
        path=args.stage_map
        if path.read_bytes().replace(b"\r\n",b"\n")!=prior.encode("utf-8"):
            raise RuntimeError("not the exact original M owned-map inventory preimage")
        path.write_bytes(staged.encode("utf-8"))
    else:
        # Compile the exact real SwapchainReferences class (not SurfaceQueries)
        # against a test-only stand-in IUnknown. No real COM/game claim.
        start=staged.index("class SwapchainReferences {")
        end=staged.index("\n};",start)+len("\n};")
        args.native_fixture.write_text(
            "#pragma once\n#include <cstdint>\n#include <unordered_map>\n"+
            staged[start:end]+"\n",encoding="utf-8")
if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only exact source audit of the global owned-ref shape.
No changes to M's #184 acceptance gate or field logs."""
import argparse
import json
from pathlib import Path
import s1_m105_audit_implicit_reset_lifetime as original

ROOT=original.ROOT
BASE=ROOT/"experiments/ipc-3.0/direct-span"

def audit():
    original.analyze()
    text=original.PATCH.read_text("utf-8")
    server=original.added_file(text,"bridge/src/server/main.cpp")
    refs=original.added_file(text,"bridge/src/server/swapchain_references.h")
    sites={
        "implicit_chain":"gSwapchainReferences.adopt(pClientSwapchain, pSwapChain);",
        "implicit_backbuffer":"gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer);",
        "implicit_depth":"gSwapchainReferences.adopt(pSurfaceHandle, pDepthStencil);",
        "additional_chain":"gSwapchainReferences.adopt(pHandle, pSwapChain);",
        "swapchain_get_backbuffer_child":
            "gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer, pSwapChainHandle);",
    }
    for k,v in sites.items():
        if server.count(v)!=1:raise ValueError("adopt site drift: "+k)
    if server.count("gSwapchainReferences.adopt(")!=len(sites):
        raise ValueError("unknown adoption source")
    for v in ("static l4d2_reset::SwapchainReferences gSwapchainReferences;",
              "gSwapchainReferences.releaseChildren(pHandle, [](uint32_t handle) {"):
        if server.count(v)!=1:raise ValueError("global map/release source drift")
    for v in ("uint32_t owner = 0","Entry { IUnknown* object; uint32_t owner; }",
              "if (entry->second.owner != owner || !owner)"):
        if refs.count(v)!=1:raise ValueError("ownership model drift")
    old_gate=(BASE/"m105_p0_old_implicit_com_reset_gate.h").read_text("utf-8")
    root_gate=(BASE/"s1_m105_current_implicit_owned_map_proof.h").read_text("utf-8")
    if "actualHostOwnedRefMapEntries==0" not in old_gate:
        raise ValueError("old drain empty requirement drift")
    if "owned.m105P0OwnedReferences()!=links.size()" not in root_gate:
        raise ValueError("current exact three root guard drift")
    return {
      "schema":"ldb.s1.m105.current-root-global-scope-source-audit.v1",
      "pinned_patch_blob":original.PATCH_BLOB,
      "actual_owned_map_global":True,"actual_adoption_sites":list(sites),
      "owner_zero_means_no_swapchain_parent_not_device_identity":True,
      "additional_chain_is_unscoped_root":True,
      "get_backbuffer_child_carries_chain_handle_not_device_handle":True,
      "old_drain_requires_global_empty":True,
      "new_offer_requires_global_count_three":True,
      "extra_child_can_make_three_correct_roots_fail":True,
      "actual_field_extra_child_proven":False,
      "old_or_foreign_extra_can_be_ignored":False,
      "new_gate_authorized":False,"real_game_executed":False
    }

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    r=json.dumps(audit(),indent=2,sort_keys=True)+"\n"
    if a.out:a.out.write_text(r,encoding="utf-8")
    else:print(r,end="")

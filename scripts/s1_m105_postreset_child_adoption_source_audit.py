#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exact pinned original LDB child GetBackBuffer/owned-map source audit.
No source mutations, no invented Host callsite or gameplay evidence."""
import json
import s1_m105_audit_implicit_reset_lifetime as a

def audit():
    a.analyze()  # exact Git blob/real Reset and Link source locks
    patch=a.PATCH.read_text("utf-8")
    server=a.added_file(patch,"bridge/src/server/main.cpp")\n    # The GetBackBuffer call is upstream context, not a newly added + line.
    marker="gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer, pSwapChainHandle);"
    if server.count(marker)!=1:raise ValueError("real child adopted reference anchor drift")
    i=server.index(marker)
    block=server[i-410:i+420]
    for k in ("pSwapChain->GetBackBuffer(iBackBuffer, Type, &pBackbuffer)",
              "if (SUCCEEDED(hresult))",
              "gpD3DResources[pSurfaceHandle] = pBackbuffer;"):
        if k not in block:raise ValueError("child adopt source block drift: "+k)
    if server.count("gSwapchainReferences.releaseChildren(pHandle, [](uint32_t handle) {")!=1:
        raise ValueError("chain destruction child release witness missing")
    if server.count("gSwapchainReferences.release(pHandle);")<1:
        raise ValueError("surface/child explicit release witness missing")
    return {
      "schema":"ldb.s1.m105.postreset-child-adoption-source-audit.v1",
      "original_patch_git_blob":a.PATCH_BLOB,
      "actual_get_backbuffer_adoption_only_on_hresult_success":True,
      "original_swapchain_parent_is_chain_handle_not_device_id":True,
      "actual_map_assignment_after_adopt":True,
      "actual_chain_release_children_source_present":True,
      "new_witness_attached_to_game":False,
      "new_root_gate_relaxed":False,
      "field_extra_children_proven":False,
      "real_game_executed":False
    }

if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True))

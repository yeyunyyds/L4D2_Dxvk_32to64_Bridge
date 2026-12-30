#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 source-locked Reset implicit SwapChain/Backbuffer reference gap audit.

READ ONLY: Inspect the exact tracked LDB patch and real original-game
Reset source preparer. This proves source control-flow obligations, not live
COM counts, user-window pixels, or legal Reset admission.
"""
import argparse
import hashlib
import json
from pathlib import Path

from pscs_baseline import patch_blob
ROOT=Path(__file__).resolve().parents[1]
PATCH_BLOB=patch_blob(ROOT)
PATCH=ROOT/"patches/l4d2-bridge.patch"
PREPARER=ROOT/"scripts/prepare_m105_original_create_device_runtime.py"
SCHEMA="ldb.s1.m105.implicit-swapchain-reset-source-audit.v1"

def must(test,reason):
    if not test:raise ValueError("S1 reset implicit lifetime SOURCE DRIFT: "+reason)

def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def added_file(patch,path):
    tag=f"diff --git a/{path} b/{path}\n"
    must(patch.count(tag)==1,"expected exactly one "+path+" patch")
    text=patch.split(tag,1)[1].split("\ndiff --git ",1)[0]
    lines=[line[1:] for line in text.splitlines()
           if line.startswith("+") and not line.startswith("+++")]
    return "\n".join(lines)

def inspect_patch(patch):
    # Unlike upstream, LDB tracks an OWNED GetSwapChain/GetBackBuffer
    # reference separately from its borrowed gpD3DSwapChains map.
    server=added_file(patch,"bridge/src/server/main.cpp")
    refs=added_file(patch,"bridge/src/server/swapchain_references.h")
    for k in (
        "class SwapchainReferences",
        "void adopt(uint32_t handle, IUnknown* object, uint32_t owner = 0)",
        "if (object) { m_entries.emplace(handle, Entry { object, owner }); }",
        "bool release(uint32_t handle)",
        "object->Release();",
        "uint32_t releaseChildren(uint32_t owner, Erase erase)",
        "if (entry->second.owner != owner || !owner)",
    ):
        must(k in refs,"real COM owner contract: "+k)
    anchors=(
        "gSwapchainReferences.adopt(pClientSwapchain, pSwapChain);",
        "gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer);",
        "gSwapchainReferences.adopt(pSurfaceHandle, pDepthStencil);",
        "gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer, pSwapChainHandle);",
        "gSwapchainReferences.releaseChildren(pHandle, [](uint32_t handle) {",
        "const bool ownedReference = gSwapchainReferences.release(pHandle);",
        "if (!gSwapchainReferences.release(pHandle)) { safeDestroy(pSurface, pHandle); }",
        "gSwapchainReferences.release(pHandle);",
    )
    for k in anchors:
        must(k in server,"real host COM reference hook: "+k)
    # The two device->Reset/ResetEx fallbacks release only the EXTRA
    # pointer acquired for the local GetSwapChain call, not all pointers
    # already in gSwapchainReferences. Their backend operations are
    # distinct from M's 0xfffc Host S3 one-way finalizer.
    must(server.count("const HRESULT swapchainResult = pD3DDevice->GetSwapChain(0, &pSwapChain);")==2,
         "Reset and ResetEx must each have original local GetSwapChain")
    must(server.count("if (pSwapChain) { pSwapChain->Release(); }")>=2,
         "Reset must balance its own temporary GetSwapChain")
    must("gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer);" in server
         and "entry->second.owner != owner || !owner" in refs,
         "unscoped original LinkBackBuffer needs its own Destroy/Unlink witness")
    return {
      "real_swapchain_get_ref_owned_by_original_host":True,
      "real_linkbackbuffer_owned_with_default_owner_zero":True,
      "real_linkautodepth_owned_with_default_owner_zero":True,
      "original_swapchain_child_cleanup_requires_owner_match":True,
      "original_surface_destroy_or_unlink_separately_releases_child":True,
      "backend_reset_releases_only_its_temporary_getswapchain":True,
      "unscoped_child_references_still_need_separate_retirement":True,
      "proven_all_real_com_old_refs_cleared_before_backend_reset":False,
    }

def inspect_client(preparer):
    # M inserts actual original 0xfffc before Reset RPC, AFTER old LDB
    # calls releaseInternalObjects(); Client Destroy is emitted by that
    # routine but an externally held ref may delay its final Destroy.
    must('for method in ("Reset","ResetEx"):' in preparer,
         "both original Client Reset variants required")
    must('release="  releaseInternalObjects();" if method=="Reset" else "  releaseInternalObjects(false);"' in preparer,
         "both client original internal object tear-downs required")
    must("section.index(release)>section.index(marker)" in preparer,
         "original internal release must precede Reset command UID")
    must("section=once(section,marker,wired+marker)" in preparer,
         "one original 0xfffc source stop placed before backend Reset UID")
    must("requestResetDrainOnOriginalQueue<DeviceBridge>" in preparer,
         "original x86 same-FIFO stop must exist")
    must("m105CompleteOriginalBackendResetAfterReply(" in preparer,
         "original source cannot reopen writer before real backend reply")
    return {
       "original_client_reset_release_internal_objects_before_stop_request":True,
       "original_client_reset_ex_release_internal_objects_before_stop_request":True,
       "source_writer_resume_requires_verified_backend_reset_reply":True,
       "external_game_held_backbuffer_refs_release_observed":False,
    }

def inspect_rebuild_after_verified_backend_reply(patch,preparer,linkstage):
    # Client LDB Reset/ResetEx each call initImplicitObjects only INSIDE
    # m_resetState.complete(result,...) rather than before the true backend
    # result. M inserts m105CompleteOriginalBackendResetAfterReply directly
    # BEFORE the original complete() call, so the source Writer must be
    # opened (or poisoned) before the new swapchain constructor publishes.
    must(patch.count("return m_resetState.complete(result, [&]() {")==2,
         "both original Client Reset variants require success-gated complete")
    must(patch.count("initImplicitObjects(presParam);")==2,
         "both original Client implicit-object relinks must remain")
    must("section=once(section,response,after)" in preparer
         and "m105CompleteOriginalBackendResetAfterReply(" in preparer,
         "original Reset source writer finalization must precede implicit relink")
    must("return m_resetState.complete(result, [&]() {" in patch,
         "original D3D9 Reset cannot issue new implicit objects before success")
    must('ClientMessage c(Commands::IDirect3DDevice9Ex_LinkSwapchain, pDevice->getId());' in linkstage
         and "m_children.resize(m_presParam.BackBufferCount);" in linkstage
         and "for (size_t childIdx = 0;" in linkstage,
         "original implicit constructor LinkSwapchain and children ordering drift")
    return {
        "post_backend_success_client_implicit_reset_rebuild_source_intact":True,
        "real_original_linkswapchain_before_client_backbuffer_children":True,
        "original_writer_finalize_checked_before_new_implicit_object_publish":True,
        "post_reset_new_implicit_host_com_identity_observed_in_game":False,
    }

def analyze(patch_path=PATCH,preparer_path=PREPARER):
    data=patch_path.read_bytes()
    must(git_blob(data)==PATCH_BLOB,
         "real tracked LDB patch changed; review reference ownership again")
    patch=data.decode("utf-8")
    p=preparer_path.read_text("utf-8")
    result={
        "schema":SCHEMA,
        "pinned_ldb_patch_blob":PATCH_BLOB,
        "source_only_no_game_execution":True,
        "reset_host_positive_permission_granted":False,
        "physical_compositor_pixels_proven":False,
        "no_com_getters_release_or_gpu_readback_added":True,
    }
    result.update(inspect_patch(patch))
    result.update(inspect_client(p))
    result.update(inspect_rebuild_after_verified_backend_reply(
        patch,p,(ROOT/"scripts/m105_p0_stage_original_client_swapchain_link_uid.py").read_text("utf-8")))
    must(not result["proven_all_real_com_old_refs_cleared_before_backend_reset"],
         "do not elevate source inspection to real COM release proof")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    report=analyze()
    wire=json.dumps(report,sort_keys=True,indent=2)+"\n"
    if a.out:
        if a.out.exists():raise ValueError("do not overwrite existing source audit")
        a.out.write_text(wire,encoding="utf-8")
    print("S1_M105_REAL_IMPLICIT_RESET_REFERENCE_OBLIGATION_AUDITED "
          "original_owned_refs=1 unscoped_children=1 "
          "observed_old_com_retired=0 backend_reset_permission=0 "
          "game_pixels=0")

if __name__=="__main__":
    main()

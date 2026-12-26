# SPDX-License-Identifier: MIT
"""S1 fail-closed source-audit validation. No game, no original COM Release."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_audit_implicit_reset_lifetime as audit

class S1ImplicitResetSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patch=audit.PATCH.read_text("utf-8")
        cls.client=audit.PREPARER.read_text("utf-8")

    def test_current_real_ldb_patch_is_source_locked_and_com_is_not_misclaimed(self):
        r=audit.analyze()
        self.assertTrue(r["real_linkbackbuffer_owned_with_default_owner_zero"])
        self.assertTrue(r["original_surface_destroy_or_unlink_separately_releases_child"])
        self.assertTrue(r["original_client_reset_release_internal_objects_before_stop_request"])
        self.assertFalse(r["proven_all_real_com_old_refs_cleared_before_backend_reset"])
        self.assertFalse(r["reset_host_positive_permission_granted"])

    def test_pinned_sha_must_match_actual_source(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"patch"
            p.write_text(self.patch+"X")
            with self.assertRaisesRegex(ValueError,"patch changed"):
                audit.analyze(patch_path=p)

    def test_missing_source_owned_swapchain_ref_rejected(self):
        source=self.patch.replace(
            "gSwapchainReferences.adopt(pClientSwapchain, pSwapChain);",
            "/* missing ownership register */")
        with self.assertRaisesRegex(ValueError,"host COM reference hook"):
            audit.inspect_patch(source)

    def test_unscoped_link_backbuffer_must_not_be_mistaken_for_owned_child(self):
        source=self.patch.replace(
            "gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer);",
            "gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer, pClientSwapchain);")
        with self.assertRaisesRegex(ValueError,"host COM reference hook"):
            audit.inspect_patch(source)

    def test_no_live_surface_release_must_reject(self):
        source=self.patch.replace(
            "if (!gSwapchainReferences.release(pHandle)) { safeDestroy(pSurface, pHandle); }",
            "if (false) { safeDestroy(pSurface, pHandle); }")
        with self.assertRaisesRegex(ValueError,"host COM reference hook"):
            audit.inspect_patch(source)

    def test_swapchain_reference_guard_drift_rejected(self):
        source=self.patch.replace(
            "if (entry->second.owner != owner || !owner)",
            "if (false)")
        with self.assertRaisesRegex(ValueError,"real COM owner contract"):
            audit.inspect_patch(source)

    def test_missing_original_swapchain_temporary_ref_balance_refused(self):
        source=self.patch.replace(
            "const HRESULT swapchainResult = pD3DDevice->GetSwapChain(0, &pSwapChain);",
            "const HRESULT swapchainResult = D3DERR_INVALIDCALL;")
        with self.assertRaisesRegex(ValueError,"local GetSwapChain"):
            audit.inspect_patch(source)

    def test_missing_client_old_object_release_refused(self):
        source=self.client.replace(
            'release="  releaseInternalObjects();" if method=="Reset" else "  releaseInternalObjects(false);"',
            'release="UNVERIFIED"')
        with self.assertRaisesRegex(ValueError,"internal object tear-downs"):
            audit.inspect_client(source)

    def test_client_same_fifo_reset_source_drifts_fail_closed(self):
        source=self.client.replace(
            "requestResetDrainOnOriginalQueue<DeviceBridge>",
            "not_using_original_queue")
        with self.assertRaisesRegex(ValueError,"same-FIFO"):
            audit.inspect_client(source)

    def test_no_client_backend_reset_reply_does_not_reopen(self):
        source=self.client.replace(
            "m105CompleteOriginalBackendResetAfterReply(",
            "unverified_any_response(")
        with self.assertRaisesRegex(ValueError,"writer"):
            audit.inspect_client(source)

    def test_unscoped_original_link_depth_cannot_be_silently_ignored(self):
        source=self.patch.replace(
            "gSwapchainReferences.adopt(pSurfaceHandle, pDepthStencil);",
            "/* untracked depth */")
        with self.assertRaisesRegex(ValueError,"host COM reference hook"):
            audit.inspect_patch(source)

    def test_new_implicit_chain_rebuild_follows_backend_success_and_writer_open(self):
        r=audit.analyze()
        self.assertTrue(r["post_backend_success_client_implicit_reset_rebuild_source_intact"])
        self.assertTrue(r["original_writer_finalize_checked_before_new_implicit_object_publish"])
        self.assertFalse(r["post_reset_new_implicit_host_com_identity_observed_in_game"])

    def test_missing_client_implicit_backbuffer_rebuild_refused(self):
        broken=self.patch.replace("initImplicitObjects(presParam);",
                                  "/* skipped implicit ref rebuild */")
        with self.assertRaisesRegex(ValueError,"implicit-object relinks"):
            audit.inspect_rebuild_after_verified_backend_reply(
                broken,self.client,(
                    ROOT/"scripts/m105_p0_stage_original_client_swapchain_link_uid.py"
                ).read_text("utf-8"))

    def test_writer_finalizer_after_new_link_refused(self):
        broken=self.client.replace("section=once(section,response,after)",
                                   "section=once(section,after,response)")
        with self.assertRaisesRegex(ValueError,"finalization"):
            audit.inspect_rebuild_after_verified_backend_reply(
                self.patch,broken,(
                    ROOT/"scripts/m105_p0_stage_original_client_swapchain_link_uid.py"
                ).read_text("utf-8"))

    def test_original_implicit_constructor_link_command_missing_refused(self):
        source=(ROOT/"scripts/m105_p0_stage_original_client_swapchain_link_uid.py"
                ).read_text("utf-8")
        broken=source.replace("IDirect3DDevice9Ex_LinkSwapchain",
                              "UNTRUSTED_NOT_AN_ORIGINAL_LINK")
        with self.assertRaisesRegex(ValueError,"constructor"):
            audit.inspect_rebuild_after_verified_backend_reply(
                self.patch,self.client,broken)

    def test_original_reset_never_becomes_gameplay_proof_from_source_only(self):
        r=audit.analyze()
        self.assertTrue(r["no_com_getters_release_or_gpu_readback_added"])
        self.assertFalse(r["physical_compositor_pixels_proven"])
        self.assertFalse(r["external_game_held_backbuffer_refs_release_observed"])
        self.assertFalse(r["reset_host_positive_permission_granted"])

if __name__=="__main__":
    unittest.main()

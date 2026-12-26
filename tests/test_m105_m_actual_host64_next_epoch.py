#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source exact-original Host64 stage tests (no fake original game launch)."""
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_actual_host64_next_epoch as m

HEADER=ROOT/"experiments/ipc-3.0/direct-span/m105_original_create_device_host.h"

def host_fixture():
    # Real S1 / M pre-existing order: old Reset retired, true backend
    # Reset/ResetEx returns, newly linked source Chain -> Backbuffer.
    return (
        "M105_P0_GAME_HOST_RESET_OLD_IMPLICIT_COM_ADMISSION\n"
        "M105_P0_GAME_HOST_RESET_FINALIZER_CANARY\n"
        "M105_P0_GAME_HOST_RESET_FINALIZER_CANARY\n"
        "const bool m105ResetPositiveGateEnabled=false; // still fail closed\n"
        "S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=chain\n"
        "S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=backbuffer\n"
        "S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=depth\n"
        "      case IDirect3DDevice9Ex_LinkBackBuffer:\n"
        "          "+m.BACK_BUFFER_OBS+"\n"
        "      case IDirect3DDevice9Ex_LinkAutoDepthStencil:\n"
        "      case IDirect3DDevice9Ex_Reset:\n"
        "        "+m.S1_NOTE+"uint32_t(pD3DDeviceHandle),hresult==D3D_OK);\n"
        "      case IDirect3DDevice9Ex_ResetEx:\n"
        "        "+m.S1_NOTE+"uint32_t(pD3DDeviceHandle),hresult==D3D_OK);\n"
        "      case IDirect3DDevice9Ex_Present:\n"
    )

class ExactOriginalHost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real=HEADER.read_text("utf-8")
    def test_real_owner_positive(self):
        s=m.patch_owner(self.real)
        self.assertEqual(s.count("m105HostPostresetAdmission_.initialInstalled("),1)
        self.assertEqual(s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached("),1)
        self.assertIn("reply={};return true; // S_OK + bad proof => Client stop",s)
        self.assertIn("offer.expectedDeviceEpoch!=1u",s)
        self.assertIn("m105OriginalHostObserveRealBackendReset",s)
        self.assertIn("m105OriginalHostObserveRealNewImplicitLinks",s)
    def test_duplicate_owner_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_owner(m.patch_owner(self.real))
    def test_missing_true_reset_detach_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_owner(self.real.replace(
                "detachAfterRealDrain(request.nextEpoch,true,true)", "pretendNoDetach()"))
    def test_missing_real_original_offer_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_owner(self.real.replace("receiveOriginalOffer(", "fakeOriginalOffer("))
    def test_missing_actual_loan_fence_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_owner(self.real.replace(
                "loanFence_=std::move(verifiedLoans);","loanFence_.reset();"))
    def test_host_source_positive(self):
        s=m.patch_host(host_fixture())
        self.assertEqual(s.count("M105_M_GAME_HOST_POSTRESET_BACKEND_EPOCH api="),2)
        self.assertEqual(s.count(m.NO_OFFER),1)
        self.assertEqual(s.count("m105OriginalHostObserveRealBackendReset("),2)
        self.assertEqual(s.count("new_offer_accepted=0"),3)
        self.assertIn("m105OriginalHostObserveRealNewImplicitLinks(",s)
    def test_duplicate_host_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_host(m.patch_host(host_fixture()))
    def test_missing_real_backend_reset_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace(m.S1_NOTE,"fakeResetObserver(",1))
    def test_missing_real_backbuffer_link_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace(m.BACK_BUFFER_OBS,"pretendLink()",1))
    def test_missing_old_com_veto_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace(
                "M105_P0_GAME_HOST_RESET_OLD_IMPLICIT_COM_ADMISSION","bypassed"))
    def test_missing_fail_closed_default_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace(
                "const bool m105ResetPositiveGateEnabled=false; // still fail closed",
                "const bool m105ResetPositiveGateEnabled=true;"))
    def test_no_auto_reoffer_or_s3_promotion(self):
        s=m.patch_host(host_fixture())
        for forbidden in ("onActualNewS3AndDxvkInstalled(","m105OriginalHostNextEpochInstall(",
                          "new_offer_accepted=1","verified_S3_new_owner=1"):
            self.assertNotIn(forbidden,s)

if __name__=="__main__":
    unittest.main()

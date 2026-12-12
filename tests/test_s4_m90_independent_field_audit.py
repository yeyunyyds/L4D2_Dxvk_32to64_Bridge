#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M90 independently test original M88 actual Host+DXVK and M90 candidate.

CI downloads original paired Windows artifacts; mutated tests cannot claim
gameplay results. Synthetic field examples remain test-only data.
"""
import importlib.util
import io
import json
import os
from pathlib import Path
import unittest
import zipfile

path=Path(__file__).resolve().parents[1]/"scripts/s4_m90_independent_field_audit.py"
spec=importlib.util.spec_from_file_location("s4_m90_independent_field_audit",path)
s4=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s4)

def mutate_zip(blob,changes):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        files={n:z.read(n) for n in z.namelist() if not n.endswith("/")}
    for name,fn in changes.items():
        assert name in files,name
        files[name]=fn(files[name])
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for name,content in files.items():z.writestr(name,content)
    return out.getvalue()

def tamper_json(fn):
    def apply(b):
        d=json.loads(b)
        fn(d)
        return s4.jb(d)
    return apply

class GenuineM90Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source=os.environ.get("S4_REAL_M90_ARTIFACT")
        old=os.environ.get("S4_REAL_M88_ARTIFACT")
        if not source or not old or not Path(source).is_file() or not Path(old).is_file():
            raise AssertionError("requires BOTH original real M88/M90 Windows Actions ZIPs")
        cls.m90=Path(source).read_bytes()
        cls.m88=Path(old).read_bytes()

    @classmethod
    def m90_nested(cls,changes):
        return mutate_zip(cls.m90,{s4.M90_NESTED:
            lambda x:mutate_zip(x,changes)})

    def test_original_M90_exact_M88_native_binaries_and_all_files(self):
        out=s4.audit_ci(self.m90,self.m88)
        self.assertTrue(out["M90_binary_equivalent_to_original_paired_M88"])
        self.assertEqual(18,out["M90_all_payload_members_sha_verified"])
        self.assertEqual(3,len(out["original_M88_actual_modes"]))
        self.assertEqual([0,8,8],
                         [x["executed_direct"] for x in out["original_M88_actual_modes"]])
        self.assertEqual([8,0,0],
                         [x["executed_native_scalar"] for x in out["original_M88_actual_modes"]])
        self.assertTrue(all(x["M74_hot_path_text_lines"]==0
                            for x in out["original_M88_actual_modes"]))
        self.assertFalse(out["original_game_real_C_v4_route_observed"])
        self.assertIsNone(out["actual_user_game_A_C_presented_frame_p99"])

    def test_m73_real_fixture_has_debug_not_timing(self):
        out=s4.audit_ci(self.m90,self.m88)
        self.assertGreater(sum(x["M73_per_Draw_debug_lines_in_SYNTHETIC_CI"]
                               for x in out["original_M88_actual_modes"]),0)
        self.assertTrue(out["M73_optin_test_per_draw_debug_must_NOT_be_on_for_timing"])

    def test_C_timed_M85_off_and_no_C_typed_evidence_profile(self):
        out=s4.audit_ci(self.m90,self.m88)
        p=out["field_config_controls"]
        self.assertTrue(p["M85_typed_actual_receiver_sampling_default_off"])
        self.assertTrue(p["M75_minimal_always_on_counting_cannot_be_disabled_by_config"])
        self.assertFalse(p["dedicated_C_v4_evidence_profile_in_original_package"])
        self.assertEqual("False",p["configuration_identity"]["C"]["m85"])
        self.assertEqual("True",p["configuration_identity"]["C-Shader-v5-evidence"]["m85"])
        self.assertEqual("True",p["configuration_identity"]["C-Shader-v5-evidence"]["shader_v5"])

    def test_corrupt_real_original_M88_binary_rejected(self):
        name="ldb/dist/pscs-native-c53-dxvk-shared-host/bin/.l4d2bridge/L4D2Bridge64.exe"
        mutated=mutate_zip(self.m88,{name:lambda b:b[:128]+b"CHANGED!"+b[136:]})
        with self.assertRaisesRegex(s4.InvalidM90,"NOT same M88 proof"):
            s4.audit_ci(self.m90,mutated)

    def test_corrupt_M90_raw_binary_rejected_even_if_inner_list_lagged(self):
        original=mutate_zip(self.m90,{s4.M90_NESTED:lambda b:mutate_zip(b,{
            "bin/.l4d2bridge/d3d9vk_x64.dll":
            lambda x:x[:110]+b"CHANGED!"+x[118:]})})
        with self.assertRaisesRegex(s4.InvalidM90,"outer M90|payload SHA"):
            s4.audit_ci(original,self.m88)

    def test_swapped_M90_source_SHA_not_accepted(self):
        mutated=self.m90_nested({
            "M90-FULL-PAYLOAD.json":tamper_json(
                lambda x:x.__setitem__("accepted_source_commit","0"*40))})
        with self.assertRaisesRegex(s4.InvalidM90,"checksum mismatch"):
            s4.audit_ci(mutated,self.m88)

    def test_M90_c_profile_debug_on_fail_closed(self):
        mutated=self.m90_nested({
            "measurement/configs/C.conf":
            lambda b:b.replace(b"experimental.m85RouteAudit = False",
                               b"experimental.m85RouteAudit = True")})
        with self.assertRaisesRegex(s4.InvalidM90,"checksum mismatch"):
            s4.audit_ci(mutated,self.m88)

    def test_M88_original_host_genuine_M74_marker_resurrection_rejected(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            name=next(n for n in z.namelist() if
                      n.endswith("bridge-host-x64.log") and
                      "c-texture-v4-261" in n)
        altered=mutate_zip(self.m88,{name:lambda b:b+
            b"\n[10:42:12.111] M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED\n"})
        with self.assertRaisesRegex(s4.InvalidM90,"M74 per-Draw"):
            s4.audit_ci(self.m90,altered)

    def test_M88_original_actual_typed_v4_subreceiver_mismatch_rejected(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            name=next(n for n in z.namelist() if
                      n.endswith("bridge-host-x64.log") and
                      "c-texture-v4-261" in n)
        altered=mutate_zip(self.m88,{name:lambda b:
             b.replace(b'"v4_pre":4',b'"v4_pre":3',1)})
        with self.assertRaisesRegex(s4.InvalidM90,"claimed real route differs"):
            s4.audit_ci(self.m90,altered)

    def test_real_fixture_unquiet_M73_proof_invalid_for_game_field(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            name=next(n for n in z.namelist() if
                      n.endswith("bridge-host-x64.log") and
                      "a-native-scalar-261" in n)
            original=z.read(name)
        # Reuse original actual synthetic CI log only as a DEBUG detector;
        # its eight M73 events must never be called a timed game capture.
        out=s4.inspect_game_host(original,"A")
        self.assertEqual(8,out["M73_per_Draw_log_count"])
        self.assertFalse(out["original_game_log_clean_for_time_comparison"])
        self.assertEqual("scalar_route_verified",out["C_v4_receiver_proof_status"])

    def test_real_fixture_v4_coarse_direct_not_promoted_when_m85_disabled_in_field(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            name=next(n for n in z.namelist() if
                      n.endswith("bridge-host-x64.log") and
                      "c-texture-v4-261" in n)
            original=z.read(name)
        out=s4.inspect_game_host(original,"C")
        self.assertEqual("unavailable_direct_coarse_only",
                         out["C_v4_receiver_proof_status"])
        self.assertFalse(out["M85_typed_actual_v4_in_this_game_run"])

    def test_original_M88_v4_fixture_true_subtype_only_in_explicit_evidence_mode(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            name=next(n for n in z.namelist() if
                      n.endswith("bridge-host-x64.log") and
                      "c-texture-v4-261" in n)
            original=z.read(name)
        out=s4.inspect_game_host(original,"C-v4-evidence")
        self.assertTrue(out["M85_typed_actual_v4_in_this_game_run"])
        self.assertFalse(out["original_game_log_clean_for_time_comparison"])
        self.assertEqual(8,out["M85_verified_v4_draws"])
        self.assertEqual(0,out["M85_direct_draws_not_attributed_to_v4"])
        self.assertEqual(0,out["M74_per_Draw_log_count"])

    def v4_host(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            return z.read(next(n for n in z.namelist() if
                n.endswith("bridge-host-x64.log") and "c-texture-v4-261" in n))

    def test_diagnostic_markers_exclude_otherwise_quiet_C(self):
        raw=self.v4_host()
        quiet=b"\n".join(line for line in raw.splitlines()
                         if b"M85_NATIVE_RECEIVER_ROUTE_SESSION" not in line)
        clean="original_game_log_clean_for_time_comparison"
        self.assertTrue(s4.inspect_game_host(quiet,"C")[clean])
        for sample in (raw,quiet+b"\nM84_S3_ATTACH status=0 attached=1"):
            result=s4.inspect_game_host(sample,"C")
            self.assertFalse(result[clean])
            self.assertIsNone(result["M85_verified_v4_draws"])

    def test_partial_v4_only_credits_observed_draws(self):
        raw=self.v4_host().replace(b'"v4_pre":4',b'"v4_pre":1')
        result=s4.inspect_game_host(raw,"C-v4-evidence")
        self.assertEqual(5,result["M85_verified_v4_draws"])
        self.assertEqual(3,result["M85_direct_draws_not_attributed_to_v4"])

    def test_reject_malformed_v4_counts(self):
        raw=self.v4_host()
        for key,value in [(b'"v3_pre":0',b'"v3_pre":false'),
                          (b'"v4_pre":4',b'"v4_pre":-1'),
                          (b'"v5_pre":0,',b''),
                          (b'ldb.m85.native-version.v1',b'wrong')]:
            with self.subTest(key=key),self.assertRaises(s4.InvalidM90):
                s4.inspect_game_host(raw.replace(key,value),"C-v4-evidence")

    def test_C_v4_diagnostic_rejects_host_shader_v5_config_confusion(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            name=next(n for n in z.namelist() if
                      n.endswith("bridge-host-x64.log") and
                      "c-texture-v4-261" in n)
            original=z.read(name)
        modified=original.replace(
            b"M81_SHADER_CONFIG_SESSION source=bridge.conf enabled=0 invalid=0",
            b"M81_SHADER_CONFIG_SESSION source=bridge.conf enabled=1 invalid=0")
        self.assertNotEqual(original,modified)
        with self.assertRaisesRegex(s4.InvalidM90,"Shader v5 config"):
            s4.inspect_game_host(modified,"C-v4-evidence")

    def test_single_original_log_with_m74_injection_is_invalid(self):
        with zipfile.ZipFile(io.BytesIO(self.m88)) as z:
            name=next(n for n in z.namelist() if
                      n.endswith("bridge-host-x64.log") and
                      "c-texture-v4-261" in n)
            raw=z.read(name)
        original=raw+b"\n[10:43:00.123] M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED\n"
        out=s4.inspect_game_host(original,"C")
        self.assertEqual(1,out["M74_per_Draw_log_count"])
        self.assertFalse(out["original_game_log_clean_for_time_comparison"])

    def test_single_synthetic_metrics_not_misrepresented_as_A_C_speedup(self):
        r={"schema":"ldb.m75.presentmon-import.v1",
           "capture_source":"presented_frame",
           "NOT_present_api_interval":True,
           "frame_metric":"MsBetweenDisplayChange",
           "metric_semantics":"display_change_interval",
           "input_original_sha256":"a"*64,
           "etw_overflow_proven_zero":False,
           "sample_loss_reported_for_m75":0}
        content="frame_id,section,frame_us\n"
        for sec in ("empty","off","on"):
            for n in range(150):
                content+=f"{sec}_{n},{sec},{20000 if sec=='on' else 10000}\n"
        out=s4.metrics_from_display_csv(content.encode(),r)
        self.assertEqual(50,out["scenes"]["on"]["average_display_fps"])
        self.assertEqual(100,out["scenes"]["empty"]["average_display_fps"])
        self.assertIs(out["gameplay_p99_verified_for_cross_run_comparison"],False)
        self.assertIs(out["source_ETW_zero_loss_proven"],False)

    def test_measurement_rejects_presents_not_physical_screen_display(self):
        with self.assertRaisesRegex(s4.InvalidM90,"not original"):
            s4.metrics_from_display_csv(
                b"frame_id,section,frame_us\n0,empty,16000\n",
                {"schema":"ldb.m75.presentmon-import.v1",
                 "capture_source":"presented_frame",
                 "NOT_present_api_interval":True,"frame_metric":"MsBetweenPresents"})

if __name__=="__main__":unittest.main()

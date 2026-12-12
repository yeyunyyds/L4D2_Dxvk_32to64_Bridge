#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline contract tests for real S4 runner; synthesized receipts are not results."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

TARGET=Path(__file__).resolve().parents[1]/"scripts"/"run_s4_real_pressure.py"
spec=importlib.util.spec_from_file_location("s4_runner",TARGET)
s4=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s4)

def fake_client(cycles=2,draws=3,seed=217):
    text=[f"S4_REAL_BEGIN cycles={cycles} draws={draws} seed={seed} reset_after={cycles//2} banks=4"]
    for i in range(cycles):
        text.append(
            f"S4_REAL_FRAME cycle={i} draws={draws} colored=4753 hash={i+1:016x} "
            f"wall_us=100000 client_cpu_us=20000 create_api_us=100 "
            f"upload_api_us=5000 state_api_us=3000 draw_api_us=3000 "
            f"readback_api_us=6000 unlocks={draws*19} payload_bytes={draws*92} shader_mode=null")
        if i==cycles//2-1:
            text.append("S4_REAL_RESET_PASS")
    text.append(f"S4_REAL_COMPLETE cycles={cycles} draws={draws}")
    return "\n".join(text)+"\n"

def fake_host(mode,cycles=2,draws=3):
    prefix=["Non-RTX standard d3d9vk_x64.dll loaded","L4D2 backend: public"]
    if mode!="ordinary-host":
        prefix += [s4.PRE_V5,s4.POST_V5,
            f"C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches={cycles*draws} "
            f"updates={cycles*draws*19} bytes={cycles*draws*92} "
            f"multi={cycles*draws} singleton=0 max_batch=19 native_submit_ms=0.0123"]
    if mode=="direct-draw-upload-v5":
        prefix += [s4.M71_PRE]* (cycles//2)
        prefix += [s4.M71_POST]* (cycles//2)
        prefix += ["C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS",
                   "C55_REAL_HOST_POST_RESET_DXVK_RESOURCE_DRAW_BYPASS_PASS"]
        prefix += ["M73_DIRECT_ROUTE_PRE_RESET_RESOURCE_DRAW_ACCEPTED"]*(cycles//2)
        prefix += ["M73_DIRECT_ROUTE_POST_RESET_RESOURCE_DRAW_ACCEPTED"]*(cycles//2)
    else:
        prefix += ["M73_SCALAR_ROUTE_PRE_RESET_DRAW"]*(cycles*draws//2)
        prefix += ["M73_SCALAR_ROUTE_POST_RESET_INDEXED_DRAW"]*(cycles*draws//2)
    if mode in s4.EXTRA:
        prefix += [f"C66_REAL_HOST_MERGED_UPLOAD_SUMMARY original_writes={cycles*draws*19} "
                   f"actual_writes={cycles*draws*2} merged_batches={cycles*draws} fallback_batches=0"]
        if mode=="inplace-v5":
            prefix += ["C68_REAL_HOST_INPLACE_UPLOAD_SUMMARY accepted_batches=6 rejected_batches=0"]
    return "\n".join(prefix)+"\n"

class ProxyRunnerTests(unittest.TestCase):
    def test_two_cycle_real_format_contract(self):
        frames=s4.parse_client(fake_client(),2,3,217)
        self.assertEqual(2,len(frames))
        self.assertEqual(57,frames[0]["unlocks"])
        self.assertEqual(276,frames[0]["payload_bytes"])
        self.assertEqual(2,s4.summaries(frames,2)["sample_count"])
        self.assertEqual(100000,s4.summaries(frames,2)["wall_us"]["p95"])

    def test_requires_actual_reset_and_variable_pixels(self):
        with self.assertRaisesRegex(s4.EvidenceError,"Reset"):
            s4.parse_client(fake_client().replace("S4_REAL_RESET_PASS",""),2,3,217)
        with self.assertRaisesRegex(s4.EvidenceError,"stale"):
            s4.parse_client(fake_client().replace("0000000000000002","0000000000000001"),2,3,217)

    def test_missing_or_invalid_frame_counters_fails(self):
        with self.assertRaisesRegex(s4.EvidenceError,"logical VB/IB"):
            s4.parse_client(fake_client().replace("unlocks=57","unlocks=56"),2,3,217)
        with self.assertRaisesRegex(s4.EvidenceError,"frame"):
            s4.parse_client(fake_client().replace("S4_REAL_FRAME cycle=1","S4_REAL_FRAME cycle=0"),2,3,217)

    def test_host_requires_genuine_backend_and_session(self):
        with self.assertRaisesRegex(s4.EvidenceError,"DXVK"):
            s4.parse_host(fake_host("ordinary-host").replace(s4.DXVK_MARKER,""),
                          "role=host-x64 bits=64","ordinary-host",2,3)
        with self.assertRaisesRegex(s4.EvidenceError,"startup"):
            s4.parse_host(fake_host("ordinary-host"),
                          "role=client-x86 bits=32","ordinary-host",2,3)

    def test_m71_draw_and_v5_joined_reset_receipts(self):
        evidence=s4.parse_host(fake_host("direct-draw-upload-v5"),
             "role=host-x64 bits=64","direct-draw-upload-v5",2,3)
        self.assertEqual(1,evidence["direct_draw_batches_before_reset"])
        self.assertEqual(1,evidence["direct_draw_batches_after_reset"])
        self.assertEqual(114,evidence["host_counters"]["original_unlocks"])

    def test_direct_draw_partial_reset_or_leak_rejected(self):
        with self.assertRaisesRegex(s4.EvidenceError,"M71 real"):
            s4.parse_host(fake_host("direct-draw-upload-v5").replace(s4.M71_POST,""),
                          "role=host-x64 bits=64","direct-draw-upload-v5",2,3)
        with self.assertRaisesRegex(s4.EvidenceError,"without opt-in"):
            s4.parse_host(fake_host("ordinary-host")+"\n"+s4.M71_PRE,
                          "role=host-x64 bits=64","ordinary-host",2,3)

    def test_m73_direct_route_never_scalar_replays(self):
        text=fake_host("direct-draw-upload-v5")
        with self.assertRaisesRegex(s4.EvidenceError,"M73 direct"):
            s4.parse_host(text+"M73_SCALAR_ROUTE_POST_RESET_DRAW\n",
               "role=host-x64 bits=64","direct-draw-upload-v5",2,3)
        with self.assertRaisesRegex(s4.EvidenceError,"M73 direct"):
            s4.parse_host(text.replace(
                 "M73_DIRECT_ROUTE_POST_RESET_RESOURCE_DRAW_ACCEPTED",""),
               "role=host-x64 bits=64","direct-draw-upload-v5",2,3)

    def test_m73_ordinary_and_v5_counts_are_real_handler_entries(self):
        original=fake_host("ordinary-host")
        proof=s4.parse_host(original,"role=host-x64 bits=64","ordinary-host",2,3)
        self.assertEqual(6,sum(proof['route_audit'][key] for key in
                              ('scalar_draws_pre_reset','scalar_draws_post_reset')))
        with self.assertRaisesRegex(s4.EvidenceError,"M73 ordinary"):
            s4.parse_host(original.replace("M73_SCALAR_ROUTE_PRE_RESET_DRAW\n","",1),
               "role=host-x64 bits=64","ordinary-host",2,3)

    def test_host_unlock_loss_and_invalid_merge_rejected(self):
        with self.assertRaisesRegex(s4.EvidenceError,"account"):
            s4.parse_host(fake_host("upload-v5").replace("updates=114","updates=113"),
                          "role=host-x64 bits=64","upload-v5",2,3)
        with self.assertRaisesRegex(s4.EvidenceError,"lost"):
            s4.parse_host(fake_host("merged-v5").replace("actual_writes=12","actual_writes=999"),
                          "role=host-x64 bits=64","merged-v5",2,3)

    def test_cross_mode_pixel_corruption_fails_even_with_speedup(self):
        frames=s4.parse_client(fake_client(),2,3,217)
        rows=[]
        for mode in s4.BASE:
            rows.append({"round":1,"mode":mode,"frames":[dict(x) for x in frames],
                         "percentiles":s4.summaries(frames,2),
                         "host":{"host_counters":{"host_batches":6}}})
        result=s4.compare_results(rows,s4.BASE,2,1)
        self.assertEqual("route_and_pixel_diagnostic_only",result["status"])
        self.assertTrue(result["no_fps_claim"])
        rows[2]["frames"][1]["hash"]="ffffffffffffffff"
        with self.assertRaisesRegex(s4.EvidenceError,"pixel mismatch"):
            s4.compare_results(rows,s4.BASE,2,1)

    def sample_three_rounds(self):
        records=[]
        frames=s4.parse_client(fake_client(),2,3,217)
        for n in range(1,4):
            for mode in s4.BASE:
                wall={'ordinary-host':120.,'upload-v5':100.,
                      'direct-draw-upload-v5':75.}[mode]
                records.append({'round':n,'mode':mode,'frames':frames,
                    'percentiles':{'wall_us':{'p95':wall}},
                    'host':{'host_counters':({'host_batches':6}
                        if mode!='ordinary-host' else None)}})
        return records

    def test_three_rounds_compare_identical_upload_work_only(self):
        rows=self.sample_three_rounds()
        result=s4.compare_results(rows,s4.BASE,2,3)
        self.assertEqual('route_and_pixel_diagnostic_only',result['status'])
        self.assertAlmostEqual(.75,result['ratios_diagnostic_only'][0]['wall_p95_direct_over_upload'])
        self.assertTrue(result['would_have_passed_old_timing_heuristic'])
        self.assertFalse(result['timing_valid_for_performance'])
        self.assertFalse(result['no_fps_claim'] is False)

    def test_three_round_reverse_order_bias_declines_false_gain(self):
        rows=self.sample_three_rounds()
        for row in rows:
            if row['round']==2 and row['mode']=='direct-draw-upload-v5':
                row['percentiles']={'wall_us':{'p95':350.}}
        result=s4.compare_results(rows,s4.BASE,2,3)
        self.assertEqual('route_and_pixel_diagnostic_only',result['status'])
        self.assertGreater(result['reverse_order_bias']['direct-draw-upload-v5'],1.25)

    def test_three_round_batch_fragmentation_declines_signal(self):
        rows=self.sample_three_rounds()
        for row in rows:
            if row['round']==2 and row['mode']=='direct-draw-upload-v5':
                row['host']={'host_counters':{'host_batches':7}}
        result=s4.compare_results(rows,s4.BASE,2,3)
        self.assertEqual('route_and_pixel_diagnostic_only',result['status'])
        self.assertFalse(result['batch_counts_stable'])

    def test_compare_ordinary_baseline_is_context_not_speedup_gate(self):
        rows=self.sample_three_rounds()
        for row in rows:
            if row['mode']=='direct-draw-upload-v5':
                row['percentiles']={'wall_us':{'p95':105.}}
        result=s4.compare_results(rows,s4.BASE,2,3)
        self.assertEqual('route_and_pixel_diagnostic_only',result['status'])
        self.assertTrue(all(p['wall_p95_direct_over_ordinary_context_only']<.9
                            for p in result['ratios_diagnostic_only']))

    def test_percentile_linear_interpolation(self):
        self.assertEqual(14.,s4.percentile([10,20],40))
        self.assertEqual(10.,s4.percentile([10],99))

    def test_flags_are_default_off_and_opt_in(self):
        env=s4.mode_environment("ordinary-host")
        self.assertEqual("0",env["LDB_C51_DXVK_RESOURCES"])
        self.assertEqual("0",env["LDB_C63_BUFFER_UPLOAD_V5"])
        env=s4.mode_environment("direct-draw-upload-v5")
        self.assertEqual("1",env["LDB_C51_DXVK_RESOURCES"])
        self.assertEqual("1",env["LDB_C63_BUFFER_UPLOAD_V5"])
        self.assertEqual("0",env["LDB_C66_MERGE_UPLOAD_V5"])
        self.assertEqual("1",env["LDB_M73_ROUTE_PROOF"])

if __name__=="__main__":
    unittest.main()

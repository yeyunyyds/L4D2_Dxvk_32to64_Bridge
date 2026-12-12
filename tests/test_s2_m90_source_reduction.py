# SPDX-License-Identifier: MIT
"""S2 M90 strict source-elision classifier, adversarial unsupported cases."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s2_m90",ROOT/"scripts/s2_m90_source_reduction.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
SOURCE={"kind":"session","schema":m.TRACE,"client_pid":901,
        "source_build_id":"ldb-pscs-c53-host+real261-src",
        "backend":"official-dxvk-2.6.1",
        "dxvk_sha256":m.M87_DXVK_SHA256}
H="e"*64
def api(seq,family="tex",outcome="queued",**kwargs):
    base={"kind":"api","seq":seq,"call_id":seq,"family":family,
          "device":7,"reset_epoch":0,"outcome":outcome}
    if outcome=="queued":base.update(uid=seq+100,dispatch="generic")
    if family=="tex":
        base.update(slot=0,resource_id=12,resource_epoch=2)
    else:
        base.update(start=0,count=4,digest=H)
    base.update(kwargs)
    return base
def barrier(seq,type="Draw",**kwargs):
    data=dict(kind="barrier",seq=seq,type=type,device=7,reset_epoch=0)
    data.update(kwargs)
    return data
def calculate(*events):
    return m.events_mode("\n".join(json.dumps(x) for x in (SOURCE,)+events)+"\n")

class S2M90Reduction(unittest.TestCase):
    def test_equal_texture_is_only_candidate_not_suppression(self):
        a=calculate(api(1),api(2))
        v=a["family"]["tex"]
        self.assertEqual(v["raw_original_api"],2)
        self.assertEqual(v["generic_queued"],2)
        self.assertEqual(v["conditionally_equal_state_not_proven_elidable"],1)
        self.assertEqual(v["additional_provably_elidable"],0)
        self.assertEqual(a["confirmed_extra_elision_total"],0)
        self.assertIsNone(a["game_fps"])

    def test_native_texture_not_mislabeled_generic(self):
        a=calculate(api(1,dispatch="native"),api(2,dispatch="native"))
        v=a["family"]["tex"]
        self.assertEqual(v["generic_queued"],0)
        self.assertEqual(v["native_queued"],2)
        self.assertEqual(v["conditionally_equal_state_not_proven_elidable"],1)
        self.assertEqual(v["additional_provably_elidable"],0)

    def test_all_original_skips_only_vsfloat(self):
        a=calculate(api(1,"vsF","existing_skipped",skip_branch="VS_FLOAT_EARLY_A"),
                    api(2,"vsF","existing_skipped",skip_branch="VS_FLOAT_EARLY_B"))
        self.assertEqual(a["family"]["vsF"]["existing_client_filtered"],2)
        self.assertEqual(a["family"]["vsF"]["confirmed_source_elided"],2)
        self.assertEqual(a["confirmed_extra_elision_total"],0)
        for f in ("tex","vsI","psF"):
            with self.subTest(f=f),self.assertRaisesRegex(ValueError,"SOURCE-CONFIRMED"):
                calculate(api(1,f,"existing_skipped",skip_branch="VS_FLOAT_EARLY_A"))

    def test_barrier_matrix_disables_spurious_candidate(self):
        for reason in m.BARRIERS:
            with self.subTest(barrier=reason):
                later=1 if reason!="Reset" else 1
                a=calculate(api(1),barrier(2,type=reason,
                    reset_epoch=(1 if reason=="Reset" else 0)),
                    api(3,uid=104,reset_epoch=later if reason=="Reset" else 0))
                self.assertEqual(
                    a["family"]["tex"]["conditionally_equal_state_not_proven_elidable"],0)

    def test_partial_shader_overlapping_and_nonoverlapping(self):
        a=calculate(
            api(1,"vsF",start=4,count=4),
            api(2,"vsF",start=6,count=2), # overlap kills old 4-7 proof
            api(3,"vsF",start=4,count=4))
        self.assertEqual(
            a["family"]["vsF"]["conditionally_equal_state_not_proven_elidable"],0)
        b=calculate(api(1,"psI",start=0,count=4),
                    api(2,"psI",start=4,count=2),
                    api(3,"psI",start=0,count=4))
        self.assertEqual(
            b["family"]["psI"]["conditionally_equal_state_not_proven_elidable"],1)

    def test_uid_gap_wrap_and_reset_epoch(self):
        a=calculate(api(1,uid=0xffffffff),api(2,uid=0))
        self.assertEqual(a["family"]["tex"]["conditionally_equal_state_not_proven_elidable"],1)
        b=calculate(api(1,uid=4),api(2,uid=99))
        self.assertEqual(b["barriers"]["UIDGap"],1)
        self.assertEqual(b["family"]["tex"]["conditionally_equal_state_not_proven_elidable"],0)
        with self.assertRaisesRegex(ValueError,"Reset epoch"):
            calculate(api(1),api(2,reset_epoch=1))
        with self.assertRaisesRegex(ValueError,"Reset epoch"):
            calculate(api(1),barrier(2,type="Reset",reset_epoch=3))

    def test_resource_generation_and_missing_values(self):
        a=calculate(api(1),api(2,resource_epoch=3),
                    api(3,resource_epoch=3))
        self.assertEqual(
            a["family"]["tex"]["conditionally_equal_state_not_proven_elidable"],1)
        # An unknown new generation cannot be conflated with same ID.
        bad=api(2);bad.pop("resource_epoch")
        b=calculate(api(1),bad,api(3))
        self.assertEqual(b["family"]["tex"]["conditionally_equal_state_not_proven_elidable"],0)
        self.assertEqual(
            b["uninterpretable_queued_state_records"]["missing_exact_state_or_resource_generation"],1)
        malformed=api(2,"psB");malformed["digest"]="0"*3
        c=calculate(api(1,"psB"),malformed,api(3,"psB"))
        self.assertEqual(
            c["family"]["psB"]["conditionally_equal_state_not_proven_elidable"],0)

    def test_unknown_api_failures_break_witness(self):
        a=calculate(api(1),api(2,outcome="unknown"),
                    api(3))
        self.assertEqual(a["family"]["tex"]["unknown_or_failed"],1)
        self.assertEqual(a["family"]["tex"]["conditionally_equal_state_not_proven_elidable"],0)

    def test_duplicate_original_api_id_with_unique_source_sequence_rejected(self):
        a=api(1)
        b=api(2,call_id=1)
        with self.assertRaisesRegex(ValueError,"original API call_id"):
            calculate(a,b)

    def test_invalid_session_duplicate_sequence_or_mixed_backend(self):
        ev=api(1)
        for modified in (
            dict(SOURCE,backend="old-custom-dxvk-3.2.1"),
            dict(SOURCE,dxvk_sha256="0"*64),
            dict(SOURCE,client_pid=0),
            dict(SOURCE,source_build_id="unknown"),
            dict(SOURCE,schema="old"),
        ):
            with self.subTest(s=modified),self.assertRaises(ValueError):
                m.events_mode("\n".join(json.dumps(x) for x in (modified,ev)))
        for events in ((api(2),),
                       (api(1),api(1)),
                       (api(1),dict(api(2),random_field=0))):
            with self.subTest(events=events),self.assertRaises(ValueError):
                calculate(*events)
        with self.assertRaisesRegex(ValueError,"unknown ledger kind"):
            calculate({"kind":"GET","seq":1})

    def test_fr6_real_summary_does_not_invent_native_or_unknown(self):
        line={"client_pid":901,"checkpoint_reason":2,"checkpoint_uid":2,
              "checkpoint_device":7,"reset_commands_queued":0,
              "present_commands_queued":1,
              "physical_blocks":5,"physical_bytes":300,
              "wire_records_unknown":1}
        for family in m.FAMILIES:
            line["raw_"+family]=20
            line["skipped_"+family]=3 if family=="vsF" else 0
            line["queued_"+family]=4
        log="LDB S2 FR3 counts "+" ".join(f"{key}={v}" for key,v in line.items())
        result=m.summary_mode(log)
        self.assertEqual(result["evidence_tier"],"real_fr6_cumulative_not_atomic")
        self.assertEqual(result["family"]["vsF"]["existing_client_filtered"],3)
        self.assertIsNone(result["family"]["tex"]["native_queued"])
        self.assertIsNone(result["family"]["tex"]["unknown_or_failed"])
        self.assertIsNone(result["family"]["psF"]["conditionally_equal_state_not_proven_elidable"])
        self.assertEqual(result["confirmed_extra_elision_total"],0)
        self.assertFalse(result["unattributed_residual_is_known"])
        self.assertIsNone(result["observer_self_overhead_ns"])
        self.assertEqual(result["physical_bytes_all_client_writers"],300)

if __name__=="__main__":
    unittest.main()

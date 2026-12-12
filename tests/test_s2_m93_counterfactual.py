# SPDX-License-Identifier: MIT
"""S2 M93 Shader partial coverage, texture generation, barriers and denominators."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s2_m93_counterfactual",ROOT/"scripts/s2_m93_counterfactual.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
HEADER=dict(kind="session",schema=m.base.TRACE,client_pid=940,
            source_build_id="ldb-pscs-c53-host+533f4412f90eedb3",
            backend="official-dxvk-2.6.1",
            dxvk_sha256=m.base.M87_DXVK_SHA256)
H="a"*64
def op(seq,family="vsF",start=0,count=4,epoch=0,uid=None,**extra):
    d=dict(kind="api",seq=seq,call_id=seq,family=family,device=7,
           reset_epoch=epoch,outcome="queued",
           dispatch="generic",uid=seq if uid is None else uid)
    if family=="tex":
        d.update(slot=0,resource_id=19,resource_epoch=7)
    else:
        d.update(start=start,count=count,digest=H)
    d.update(extra)
    return d
def bar(seq,type="Draw",epoch=0):
    return dict(kind="barrier",seq=seq,type=type,device=7,reset_epoch=epoch)
def report(*events):
    text="\n".join(json.dumps(x) for x in (HEADER,*events))+"\n"
    return m.ledger(text)

class M93Counterfactual(unittest.TestCase):
    def test_shader_partial_overlap_full_coverage_is_only_candidate(self):
        r=report(op(1,start=4,count=4),
                 op(2,start=4,count=2),
                 op(3,start=6,count=2))
        vs=r["family"]["vsF"]
        self.assertEqual(vs["raw_api_denominator"],3)
        self.assertEqual(vs["queued_denominator"],3)
        self.assertEqual(vs["structurally_overwritten_candidates"],1)
        self.assertEqual(vs["candidate_semantically_undecidable"],1)
        self.assertEqual(vs["all_queued_safe_to_delete_undecidable"],3)
        self.assertEqual(vs["additional_provably_safe_to_delete"],0)
        self.assertEqual(vs["outside_current_structural_candidate"],2)
        self.assertEqual(r["new_semantically_proven_deletions"],0)
        self.assertIsNone(r["game_fps"])
    def test_partial_coverage_not_full_or_different_device(self):
        r=report(op(1,start=4,count=4),op(2,start=4,count=2))
        self.assertEqual(r["family"]["vsF"]["structurally_overwritten_candidates"],0)
        r=report(op(1,start=4,count=4),op(2,start=4,count=4,device=8))
        self.assertEqual(r["family"]["vsF"]["structurally_overwritten_candidates"],0)
    def test_texture_slot_same_generation_candidate_not_safe(self):
        r=report(op(1,"tex"),op(2,"tex"))
        tex=r["family"]["tex"]
        self.assertEqual(tex["structurally_overwritten_candidates"],1)
        self.assertEqual(tex["additional_provably_safe_to_delete"],0)
        r=report(op(1,"tex"),op(2,"tex",resource_epoch=8))
        self.assertEqual(r["family"]["tex"]["structurally_overwritten_candidates"],0)
    def test_every_observable_barrier_invalidates_partial_shader_witness(self):
        for reason in m.base.BARRIERS:
            with self.subTest(reason=reason):
                epoch=1 if reason=="Reset" else 0
                r=report(op(1,start=4,count=4),
                         bar(2,type=reason,epoch=epoch),
                         op(3,start=4,count=4,epoch=epoch))
                self.assertEqual(
                    r["family"]["vsF"]["structurally_overwritten_candidates"],0)
    def test_uid_gap_or_unknown_failed_source_invalidates_candidates(self):
        r=report(op(1,uid=10),op(2,uid=100))
        self.assertEqual(r["unknown_missing_original_UID_gap_intervals"],1)
        self.assertEqual(
            r["family"]["vsF"]["structurally_overwritten_candidates"],0)
        e=op(2);e["outcome"]="unknown"
        e.pop("dispatch");e.pop("uid")
        r=report(op(1),e,op(3))
        self.assertEqual(r["family"]["vsF"]["source_failed_or_unknown"],1)
        self.assertEqual(
            r["family"]["vsF"]["structurally_overwritten_candidates"],0)
    def test_wrap_is_not_gap_and_consecutive_full_overwrite_candidate(self):
        r=report(op(1,uid=0xffffffff),
                 op(2,uid=0))
        self.assertEqual(r["unknown_missing_original_UID_gap_intervals"],0)
        self.assertEqual(r["family"]["vsF"]["structurally_overwritten_candidates"],1)
    def test_missing_identity_and_wrong_source_rejected(self):
        text="\n".join(json.dumps(x) for x in (
            dict(HEADER,dxvk_sha256="0"*64),op(1),op(2)))+"\n"
        with self.assertRaisesRegex(ValueError,"mixed/non-pinned"):
            m.ledger(text)
        value=op(2);value.pop("digest")
        r=report(op(1),value,op(3))
        self.assertEqual(r["family"]["vsF"]["structurally_overwritten_candidates"],0)
    def test_real_fr6_aggregate_candidates_must_stay_unknown(self):
        line={"client_pid":901,"checkpoint_reason":2,"checkpoint_uid":2,
              "checkpoint_device":7,"reset_commands_queued":0,
              "present_commands_queued":1,
              "physical_blocks":5,"physical_bytes":300,
              "wire_records_unknown":1}
        for f in m.base.FAMILIES:
            line["raw_"+f]=8 if f in ("vsF","psF") else 24 if f=="tex" else 0
            line["skipped_"+f]=0
            line["queued_"+f]=line["raw_"+f]
        a=m.real_summary("LDB S2 FR3 counts "+" ".join(
            f"{k}={v}" for k,v in line.items()))
        self.assertEqual(a["sum_raw_original_api"],40)
        self.assertIsNone(a["sum_queued_denominator"])
        self.assertIsNone(a["sum_conditional_structural_candidates"])
        self.assertIsNone(a["family"]["tex"]["native_queued"])
        self.assertIsNone(
            a["family"]["tex"]["candidate_semantically_undecidable"])
        self.assertEqual(a["new_semantically_proven_deletions"],0)

if __name__=="__main__":
    unittest.main()

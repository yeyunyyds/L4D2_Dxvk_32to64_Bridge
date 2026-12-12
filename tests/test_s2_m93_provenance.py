# SPDX-License-Identifier: MIT
"""M93 typed original Client/Host source UID + exact HRESULT provenance tests."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s2_m93_provenance",ROOT/"scripts/s2_m93_provenance.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
HEADER=dict(kind="header",schema=m.SCHEMA,
            source_build_id="ldb-pscs-c53-host+533f4412f90eedb3",
            dxvk_sha256=m.DLL_SHA,session_id="original-M87-001",
            client_pid=901,host_pid=902)
def client_event(kind,seq,**kwargs):return dict(kind=kind,seq=seq,**kwargs)
def host_event(seq,uid=100,**kwargs):
    d=dict(kind="host_consumed",seq=seq,uid=uid,dispatch="native",
           family="tex",device=7,epoch=0,hresult=0,success=True)
    d.update(kwargs)
    return d
def fixture():
    client=[
      client_event("api",1,call_id=1,family="tex",device=7,epoch=0),
      client_event("queued",2,call_id=1,uid=100,dispatch="native",
                   device=7,epoch=0,expects_reply=True),
      client_event("client_result",3,uid=100,hresult=0),
      client_event("api",4,call_id=2,family="vsF",device=7,epoch=0),
      client_event("skip",5,call_id=2,branch="VS_FLOAT_EARLY_A",hresult=0),
      client_event("api",6,call_id=3,family="psF",device=7,epoch=0),
      client_event("queued",7,call_id=3,uid=101,dispatch="generic",
                   device=7,epoch=0,expects_reply=False),
      client_event("api",8,call_id=4,family="vsB",device=7,epoch=0),
      client_event("source_failed",9,call_id=4,hresult=-2005530516),
    ]
    host=[host_event(1),host_event(2,uid=101,dispatch="generic",family="psF")]
    return client,host
def encoded(events,role):
    return "\n".join(json.dumps(x) for x in
        (dict(HEADER,role=role),*events))+"\n"
def check(client=None,host=None):
    actual_c,actual_h=fixture()
    return m.correlate(encoded(actual_c if client is None else client,"client"),
                       encoded(actual_h if host is None else host,"host"))

class M93Provenance(unittest.TestCase):
    def test_genuine_source_native_uid_host_success_and_reply(self):
        d=check()
        self.assertEqual(d["totals"]["raw"],4)
        self.assertEqual(d["totals"]["already_filtered"],1)
        self.assertEqual(d["totals"]["queued_native"],1)
        self.assertEqual(d["totals"]["queued_generic"],1)
        self.assertEqual(d["totals"]["source_failed"],1)
        self.assertEqual(d["totals"]["host_consumed_exact_match"],2)
        self.assertEqual(d["totals"]["original_reply_confirmed"],1)
        self.assertEqual(d["totals"]["new_safe_suppressions_proven"],0)
        self.assertIsNone(d["actual_pscs_physical_bytes_per_family"])
        self.assertFalse(d["new_safe_elision_proven"])
        self.assertTrue(d["source_to_host_all_state_setters_proven"])
        self.assertIsNone(d["actual_game_fps"])

    def test_missing_native_postcommit_or_host_or_reply_is_unknown(self):
        c,h=fixture()
        dropped=[dict(v) for v in c if not
                 (v["kind"]=="queued" and v.get("call_id")==1)]
        for i,event in enumerate(dropped,1):event["seq"]=i
        # A result for a UID without a source queue is a genuine malformed
        # source record, not an acceptable quiet diagnostic dropout.
        with self.assertRaisesRegex(ValueError,"original reply without known"):
            check(dropped,h)
        dropped=[v for v in c if v.get("call_id")!=1 and v.get("uid")!=100]
        # Re-number only this test fixture's contiguous local event sequence.
        for i,e in enumerate(dropped,1):e["seq"]=i
        status=check(dropped,h)
        self.assertEqual(status["unknown_orphan_host_consumes"],1)
        self.assertFalse(status["source_to_host_all_state_setters_proven"])
        c,h=fixture()
        h=h[:1]
        unknown=check(c,h)
        self.assertEqual(unknown["totals"]["host_unverified_or_missing"],1)
        self.assertFalse(unknown["source_to_host_all_state_setters_proven"])
        c,h=fixture()
        c=[x for x in c if x["kind"]!="client_result"]
        for i,e in enumerate(c,1):e["seq"]=i
        unknown=check(c,h)
        self.assertEqual(unknown["totals"]["original_reply_missing_or_not_measured"],1)

    def test_mismatched_session_host_device_epoch_dispatch_and_hresult(self):
        c,h=fixture()
        for field,value in (
            ("device",8),("epoch",1),("dispatch","generic"),("family","vsF"),
            ("hresult",-1)):
            wrong=[dict(x) for x in h]
            wrong[0][field]=value
            with self.subTest(field=field),self.assertRaisesRegex(
                    ValueError,"provenance mismatch"):
                check(c,wrong)
        client,host=fixture()
        different=encoded(host,"host").replace("original-M87-001","other-M87-002")
        with self.assertRaisesRegex(ValueError,"session/build/PID"):
            m.correlate(encoded(client,"client"),different)

    def test_only_actual_original_vsfloat_skip_and_no_duplicate_uid(self):
        c,h=fixture()
        bad=[dict(x) for x in c]
        bad[3]["family"]="tex"
        with self.assertRaisesRegex(ValueError,"no actual preexisting skip"):
            check(bad,h)
        bad=[dict(x) for x in c]
        bad[6]["uid"]=100
        with self.assertRaisesRegex(ValueError,"duplicate queued source UID"):
            check(bad,h)
        bad=[dict(x) for x in c]
        bad[4]["branch"]="VS_FLOAT_MAGICAL_ELISION"
        with self.assertRaisesRegex(ValueError,"unproven early return"):
            check(bad,h)

    def test_concurrent_source_call_api_interleave_resolves_by_uid_not_time(self):
        client=[
            client_event("api",1,call_id=10,family="vsF",device=7,epoch=0),
            client_event("api",2,call_id=11,family="tex",device=7,epoch=0),
            client_event("queued",3,call_id=11,uid=12,dispatch="native",
                         device=7,epoch=0,expects_reply=True),
            client_event("queued",4,call_id=10,uid=11,dispatch="generic",
                         device=7,epoch=0,expects_reply=False),
            client_event("client_result",5,uid=12,hresult=0),
        ]
        host=[
            host_event(1,uid=11,dispatch="generic",family="vsF"),
            host_event(2,uid=12,dispatch="native",family="tex")
        ]
        d=check(client,host)
        self.assertEqual(d["totals"]["host_consumed_exact_match"],2)
        self.assertEqual(d["totals"]["original_reply_confirmed"],1)
        self.assertTrue(d["source_to_host_all_state_setters_proven"])

    def test_loss_of_source_identity_fail_closed_and_duplicate_host(self):
        c,h=fixture()
        h.append(dict(h[0],seq=3))
        with self.assertRaisesRegex(ValueError,"duplicate UID"):
            check(c,h)
        c,h=fixture()
        c.append(dict(c[0],seq=10))
        with self.assertRaisesRegex(ValueError,"duplicate API call_id"):
            check(c,h)
        c,h=fixture()
        c[2]["hresult"]=True # bool is NOT a valid original HRESULT.
        with self.assertRaisesRegex(ValueError,"original source result malformed"):
            check(c,h)
        c,h=fixture()
        c[1]["seq"]=5
        with self.assertRaisesRegex(ValueError,"sequence gap"):
            check(c,h)

    def test_unavailable_in_real_fr6_counter_summary_is_not_a_fake_join(self):
        # M87's actual FR6 is bounded cumulative text, NOT this structured
        # per-UID Client+Host evidence. We must refuse to create proofs.
        with self.assertRaisesRegex(ValueError,"no source events"):
            m.correlate("LDB S2 FR3 counts raw_vsF=8\n","")
if __name__=="__main__":unittest.main()

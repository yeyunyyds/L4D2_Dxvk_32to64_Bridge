# SPDX-License-Identifier: MIT
import importlib.util
import pathlib
import unittest

path = pathlib.Path(__file__).resolve().parents[1] / "scripts/s4_ipc1_first_blocked_witness.py"
spec = importlib.util.spec_from_file_location("s4_first", path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def sample(n=4, watchdog=True):
    names = m.STAGES[:n]
    out = []
    for idx, event in enumerate(names):
        role = "client32" if event in m.CLIENT else "host64"
        out.append(dict(schema=m.SCHEMA, session_guid="sample-guid", role=role,
                        pid=100 if role=="client32" else 200, uid=41,
                        event=event, mono_ns=1000 + idx * 100,
                        data_pos=1234))
    # Clock ordering is per process only, never cross-process.
    if watchdog:
        out.append(dict(schema=m.SCHEMA, session_guid="sample-guid",
                        role="client32", pid=100, uid=41,
                        event="EXTERNAL_WATCHDOG", mono_ns=9999, data_pos=1234))
    if not any(row["role"]=="host64" for row in out):
        out.append(dict(schema=m.SCHEMA, session_guid="sample-guid",
                        role="host64", pid=200, uid=41, event="EXTERNAL_WATCHDOG",
                        mono_ns=9999, data_pos=1234))
    return out

class Witness(unittest.TestCase):
    def test_partial_host_consumption_does_not_prove_deadlock(self):
        result=m.classify(sample(4))
        self.assertEqual(result["last_proven_stage"],"HOST_DATA_CONSUMED")
        self.assertFalse(result["permanent_deadlock_proven"])
        self.assertFalse(result["player_ready"])
    def test_full_sequence_not_fps_proof(self):
        result=m.classify(sample(6))
        self.assertEqual(result["status"],"BOUNDED_WATCHDOG_EVENT_SET_COMPLETE_NOT_RECOVERY")
        self.assertFalse(result["transport_recovery_proven"])
        self.assertFalse(result["native_binary_log_sha_attested"])
        self.assertFalse(result["fps_eligible"])
    def test_complete_without_watchdog_not_transport_proof(self):
        result=m.classify(sample(6,watchdog=False))
        self.assertEqual(result["status"],"EVENT_SET_COMPLETE_NOT_TRANSPORT_PROOF")
        self.assertTrue(result["required_event_set_complete"])
        self.assertFalse(result["transport_recovery_proven"])
    def test_partial_watchdog_remains_bounded_negative(self):
        result=m.classify(sample(4))
        self.assertEqual(result["status"],"BOUNDED_WATCHDOG_PARTIAL_NOT_CAUSAL_ROOT")
        self.assertFalse(result["required_event_set_complete"])
    def test_missing_predecessor_fails(self):
        rows=sample(4)
        rows=[row for row in rows if row["event"]!="CLIENT_HEADER_PUBLISHED"]
        with self.assertRaises(ValueError):m.classify(rows)
    def test_mixed_session_fails(self):
        rows=sample(4);rows[2]["session_guid"]="other"
        with self.assertRaises(ValueError):m.classify(rows)
    def test_duplicate_uid_event_fails(self):
        rows=sample(4); rows.insert(1,dict(rows[0],mono_ns=1010))
        with self.assertRaises(ValueError):m.classify(rows)
    def test_nonmonotonic_per_pid_fails(self):
        rows=sample(6);rows[5]["mono_ns"]=1
        with self.assertRaises(ValueError):m.classify(rows)
    def test_wrong_role_event_fails(self):
        rows=sample(4);rows[2]["role"]="client32"
        with self.assertRaises(ValueError):m.classify(rows)
    def test_cursor_mismatch_fails(self):
        rows=sample(4);rows[2]["data_pos"]=999
        with self.assertRaises(ValueError):m.classify(rows)
    def test_two_uid_fails(self):
        rows=sample(4);rows[2]["uid"]=42
        with self.assertRaises(ValueError):m.classify(rows)
    def test_same_pid_fails(self):
        rows=sample(4);rows[2]["pid"]=100;rows[3]["pid"]=100
        with self.assertRaises(ValueError):m.classify(rows)
    def test_missing_host_witness_fails(self):
        with self.assertRaises(ValueError):m.classify(sample(2))
    def test_missing_field_fails(self):
        rows=sample(4);del rows[2]["data_pos"]
        with self.assertRaises(ValueError):m.classify(rows)
    def test_client_event_after_watchdog_refused(self):
        rows=sample(4)
        rows.append(dict(rows[1],event="CLIENT_CREDIT_RECEIVED",mono_ns=10000))
        with self.assertRaises(ValueError):m.classify(rows)
    def test_reversed_client_semantics_refused(self):
        rows=sample(4)
        rows[0]["event"]="CLIENT_HEADER_PUBLISHED"
        rows[1]["event"]="CLIENT_DATA_WRITTEN"
        with self.assertRaises(ValueError):m.classify(rows)
    def test_no_fake_retry_exhaustion(self):
        result=m.classify(sample(4))
        self.assertFalse(result["original_retry_exhaustion_proven"])
        self.assertFalse(result["header_publication_failure_proven"])
if __name__=="__main__":
    unittest.main()

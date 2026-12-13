# SPDX-License-Identifier: MIT
import hashlib,importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_runtime_ledger.py"
spec=importlib.util.spec_from_file_location("s4runtime",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def h(x):return hashlib.sha256(x.encode()).hexdigest()
def sample():
    return dict(schema=m.SCHEMA,mode="MUP1-public-v2",origin="fixture",
      original_queue_source="fixture",session="fixture-a",
      identity={k:h(k) for k in ("client_pe","host_pe","dxvk_pe","source_manifest","input_sequence","pixels","reply_state")},
      calls=[dict(id="a",uid=0,original_order=0,kind="DrawIndexed",decision="fast",original_uid_source=True),
             dict(id="b",uid=2,original_order=1,kind="Present",decision="legacy",original_uid_source=True),
             dict(id="c",uid=4,original_order=2,kind="DrawIndexed",decision="fast",original_uid_source=True)],
      queue=[dict(type="mup1",queue_seq=0,lease=17,call_ids=["a"],metadata_version="MUP1",v2_receiver=True,uid_receipt=[0],record_count=1,host_body_scans=0,host_snapshot_rebuilds=0,host_scalar_replays=0,dxvk_decodes=1,consume_result="success",pin_count=1,release_count=1),
             dict(type="native",queue_seq=1,lease=None,call_ids=["b"]),
             dict(type="mup1",queue_seq=2,lease=18,call_ids=["c"],metadata_version="MUP1",v2_receiver=True,uid_receipt=[4],record_count=1,host_body_scans=0,host_snapshot_rebuilds=0,host_scalar_replays=0,dxvk_decodes=1,consume_result="success",pin_count=1,release_count=1)],
      host_receipts=[dict(queue_seq=0,lease=17,disposition="completed"),
                     dict(queue_seq=1,lease=None,disposition="completed"),
                     dict(queue_seq=2,lease=18,disposition="completed")])
class LedgerTests(unittest.TestCase):
    def invalid(self,change):
        d=sample();change(d)
        with self.assertRaises(m.Reject):m.audit(d)
    def test_valid_fixture_never_certifies_game(self):
        r=m.audit(sample())
        self.assertEqual(r["fast_calls"],2)
        self.assertTrue(r["uids_gapped"])
        self.assertFalse(r["real_game_path_proven"])
        self.assertIsNone(r["displayed_p99_ms"])
    def test_seq0(self):self.invalid(lambda d:d["queue"][0].update(queue_seq=1))
    def test_forged_uid(self):self.invalid(lambda d:d["queue"][2].update(uid_receipt=[3]))
    def test_reordered_fifo(self):self.invalid(lambda d:d["queue"][1].update(call_ids=["c"]))
    def test_missing_ack(self):self.invalid(lambda d:d["host_receipts"].pop())
    def test_duplicate_ack(self):self.invalid(lambda d:d["host_receipts"].append(d["host_receipts"][0]))
    def test_control_barrier(self):self.invalid(lambda d:d["calls"][1].update(decision="fast"))
    def test_pin_balance(self):self.invalid(lambda d:d["queue"][0].update(release_count=0))
    def test_mup2_excluded(self):self.invalid(lambda d:d["queue"][0].update(metadata_version="MUP2"))
    def test_double_decode(self):self.invalid(lambda d:d["queue"][0].update(dxvk_decodes=2))
    def test_reject_no_effect(self):
        self.invalid(lambda d:(d["queue"][0].update(consume_result="rejected-no-effects",public_setdraw_count=1),d["host_receipts"][0].update(disposition="rejected")))
    def test_post_publish_no_replay(self):
        self.invalid(lambda d:(d["queue"][0].update(consume_result="faulted-after-publication",scalar_retry=True),d["host_receipts"][0].update(disposition="faulted")))
    def test_duplicate_uid(self):self.invalid(lambda d:d["calls"][2].update(uid=0))
if __name__=="__main__":unittest.main()

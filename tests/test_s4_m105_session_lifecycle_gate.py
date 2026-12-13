# SPDX-License-Identifier: MIT
import copy, hashlib, importlib.util, pathlib, unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_session_lifecycle_gate.py"
spec=importlib.util.spec_from_file_location("s4_lifecycle",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def fixture():
    events=[]
    def push(event,**kw):events.append(dict(seq=len(events),event=event,**kw))
    push("host_device")
    push("host_module",same_dxvk_module=True,verified_actual_host_vtable=True)
    push("negotiation",capability_accepted=True,source_session_bound=True,stream_epoch_bound=True)
    push("fifo_barrier",old_queue_drained=True)
    push("host_s3_install",device_registered=True)
    push("source_cursor",next_uid=100,next_ordinal=4,epoch=2)
    push("authenticated_reply",old_original_reply_consumed=True,uid_matched=True,
         epoch_matched=True,host_token_confirmed=True)
    push("client_arm",under_original_writer_mutex=True,cursor_still_matches=True,
         host_ack_complete=True)
    push("original_command",uid=100,ordinal=4,route="mup1_public_v2",
         original_uid_verified=True,dxvk_decode_once=True,no_host_body_replay=True,lease=21)
    push("original_pool_ack",lease=21,original_credit_returned=True)
    push("original_command",uid=105,ordinal=0,present_boundary=True,route="original_native",
         legacy_before_publish=True,unknown_publish_replayed=False)
    push("begin_stop",client_fenced=True)
    push("teardown",**{k:True for k in (
        "upload_loans_drained","reply_loans_drained","ledger_retired",
        "source_reply_lane_archived","old_epoch_pins_drained",
        "old_epoch_pending_drops_drained","active_registry_ops_drained",
        "old_s3_reset_ok","host_endpoint_detached","client_disarmed")})
    return {"schema":m.SCHEMA,"source_kind":"fixture",
       "sources":{k:h(k) for k in ("client_pe","host_pe","dxvk_loaded_module",
                                   "source_commit_digest")},"events":events}
class Lifecycle(unittest.TestCase):
    def bad(self,fn):
        d=fixture();fn(d)
        with self.assertRaises(m.Reject):m.run(d)
    def test_positive(self):
        r=m.run(fixture())
        self.assertEqual(r["pool_publishes"],1)
        self.assertEqual(r["pool_acks"],1)
        self.assertEqual(r["present_resets"],1)
        self.assertFalse(r["actual_game_session_independently_attested"])
    def test_wrong_module(self):self.bad(lambda d:d["events"][1].update(same_dxvk_module=False))
    def test_arm_before_ack(self):
        self.bad(lambda d:d["events"][7].update(host_ack_complete=False))
    def test_changed_cursor(self):
        self.bad(lambda d:d["events"][8].update(uid=101))
    def test_present_ordinal_reset(self):
        self.bad(lambda d:d["events"][10].update(ordinal=5))
    def test_uid_must_still_increase_across_present(self):
        self.bad(lambda d:d["events"][10].update(uid=99))
    def test_loan_ack_must_be_unique(self):
        self.bad(lambda d:d["events"][9].update(lease=55))
    def test_no_teardown_with_pending_drops(self):
        self.bad(lambda d:d["events"][-1].update(old_epoch_pending_drops_drained=False))
    def test_no_teardown_with_active_callback(self):
        self.bad(lambda d:d["events"][-1].update(active_registry_ops_drained=False))
    def test_no_teardown_with_reply_loans(self):
        self.bad(lambda d:d["events"][-1].update(reply_loans_drained=False))
    def test_teardown_requires_real_reset_success(self):
        self.bad(lambda d:d["events"][-1].update(old_s3_reset_ok=False))
    def test_fallback_must_not_replay(self):
        self.bad(lambda d:d["events"][10].update(unknown_publish_replayed=True))
    def test_out_of_order_event_fails(self):
        self.bad(lambda d:d["events"][2].update(event="host_s3_install"))
    def test_unacknowledged_pool_rejects_end(self):
        self.bad(lambda d:d["events"].pop(9))
    def test_fault_cannot_certify_safe_completion(self):
        self.bad(lambda d:d["events"][11].update(event="fault",poisoned_old_session=True,
                                                  no_scalar_replay=True))
if __name__=="__main__":unittest.main()

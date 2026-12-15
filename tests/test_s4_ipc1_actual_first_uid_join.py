# SPDX-License-Identifier: MIT
import hashlib
import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(ROOT/"scripts"))
import s4_ipc1_actual_first_uid_join as m
import s4_ipc1_first_blocked_witness as w

def sha(v):
    return hashlib.sha256(v).hexdigest()
GUID="12345678-1234-4234-8234-1234567890ab"
def data():
    physical={
        "status":"SOURCE_BOUND_REAL_DEFAULT96_UNPACED_LATE_105S_NONPROGRESS",
        "actual_GUID_sha256":sha(GUID.encode()),
        "actual_Client_log_sha256":"a"*64,
        "actual_Host_log_sha256":"b"*64,
        "original_PE_sha256":{"client32":"c"*64,"host64":"d"*64},
        "Host_seen_original_UIDs":[51],
    }
    events=[]
    for n,event in enumerate(w.STAGES[:4]):
        role="client32" if event in w.CLIENT else "host64"
        events.append({"schema":w.SCHEMA,"session_guid":GUID,"role":role,
                       "pid":100 if role=="client32" else 200,"uid":51,
                       "event":event,"mono_ns":n*100+100,"data_pos":42})
    events.append({"schema":w.SCHEMA,"session_guid":GUID,"role":"client32",
                   "pid":100,"uid":51,"event":"EXTERNAL_WATCHDOG",
                   "mono_ns":9999,"data_pos":42})
    raw=("\n".join(json.dumps(z) for z in events)+"\n").encode()
    receipt={"schema":m.SCHEMA,"source_s2_run":m.SOURCE_RUN,
             "source_s2_commit":m.SOURCE_COMMIT,
             "session_guid_sha256":physical["actual_GUID_sha256"],
             "client_log_sha256":physical["actual_Client_log_sha256"],
             "host_log_sha256":physical["actual_Host_log_sha256"],
             "pristine_client32_sha256":physical["original_PE_sha256"]["client32"],
             "pristine_host64_sha256":physical["original_PE_sha256"]["host64"],
             "witness_jsonl_sha256":sha(raw),
             "watchdog_seconds":105,"player_ready":False,
             "fps_eligible":False,"original_transport_seven_unchanged":True,
             "native_client_pid":100,"native_host_pid":200}
    return physical,raw,receipt

class NativeJoin(unittest.TestCase):
    def runjoin(self, mutation=None, physical_mutation=None):
        physical,raw,receipt=data()
        if mutation: mutation(receipt)
        if physical_mutation:physical_mutation(physical)
        with tempfile.TemporaryDirectory() as d:
            witness=pathlib.Path(d)/"w.jsonl"; witness.write_bytes(raw)
            r=pathlib.Path(d)/"r.json";r.write_text(json.dumps(receipt))
            with patch.object(m,"original_audit",return_value=physical):
                return m.join(pathlib.Path(d),pathlib.Path(d),witness,r)
    def test_join_not_native_emission_proof(self):
        x=self.runjoin()
        self.assertEqual(x["status"],"SOURCE_IDENTITY_JOINED_EVENT_CONTENT_UNATTESTED")
        self.assertFalse(x["native_event_emission_independently_proven"])
        self.assertFalse(x["player_ready"])
    def test_wrong_source_commit_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(lambda r:r.update(source_s2_commit="0"*40))
    def test_wrong_source_hash_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(lambda r:r.update(client_log_sha256="0"*64))
    def test_wrong_witness_digest_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(lambda r:r.update(witness_jsonl_sha256="0"*64))
    def test_wrong_process_pid_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(lambda r:r.update(native_host_pid=999))
    def test_unverified_uid_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(physical_mutation=lambda p:p.update(Host_seen_original_UIDs=[52]))
    def test_receipt_only_unconsumed_uid_spoof_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(
                lambda r:r.update(unconsumed_uid_from_original_client_source_trace=51),
                lambda p:p.update(Host_seen_original_UIDs=[]))
    def test_wrong_guid_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(lambda r:r.update(session_guid_sha256="0"*64))
    def test_promoted_player_status_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(lambda r:r.update(player_ready=True))
    def test_missing_watchdog_receipt_rejected(self):
        with self.assertRaises(ValueError):
            self.runjoin(lambda r:r.update(watchdog_seconds=300))
if __name__=="__main__":unittest.main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthetic source-format tests; NEVER claim that test WER/Bridge is actual game.

All fictional WER and Bridge bytes are constructed locally; real game hang
requires the user's original Windows report and optional raw M79 ZIP.
"""
from datetime import datetime,timezone,timedelta
import importlib.util
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

SOURCE=Path(__file__).resolve().parents[1]/"scripts"/"s4_m79_wer_archive_triage.py"
spec=importlib.util.spec_from_file_location("s4_m79_wer_archive_triage",SOURCE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
WHEN=datetime(2026,12,12,4,35,34,290778,tzinfo=timezone.utc)
WER_TICKS=(WHEN-m.FILETIME_EPOCH)//timedelta(microseconds=1)*10+3
SESSION="synthetic-0000-test-session"
RECEIPT={
    "schema":"ldb.m75.host-route.v1",
    "source":"bounded_session_summary",
    "observer_mode":"summary",
    "session_id":SESSION,"host_pid":23880,"device_id":"0x1234",
    "direct":0,"native_scalar":139899,"generic_scalar":0,
    "executed_draws":139899,"duplicate_uid_count":0,
    "reset_count":1,"reset_overflow":False,"reset_epochs":[0,1],"first_draw_uid":2,
    "last_draw_uid":139900,"different_device_draws":0,
}
PROFILE={"schema":"ldb.m78.profile-session.v1",
         "requested_profile":"A","effective_profile":"A",
         "host_pid":23880,"session_id":SESSION}

def make_wer(event="AppHangB1",version="utf16"):
    lines=[
      "Version=1", "EventType="+event,
      "EventTime="+str(WER_TICKS),
      "UploadTime="+str(WER_TICKS+40000000),
      "AppName=Left For Neko",
      "NsAppName=left4dead2.exe",
      "AppVersion=2.58.0.0",
      "Sig[3].Value=9e5e",
      "ReportIdentifier=00000000-0000-0000-0000-000000000000",
      "LoadedModule[0]=C:\\Game\\left4neko.dll",
      "LoadedModule[1]=C:\\Game\\L4D2BridgePlugin.dll",
      "LoadedModule[2]=C:\\Game\\RTSSHooks.dll",
    ]
    data="\r\n".join(lines)+"\r\n"
    return data.encode("utf-16" if version=="utf16" else "utf-8")

def make_archive(host=None,client=None,extra=None,alter=None,
                 include_m75=True,wrong_file_hash=False):
    if host is None:
        body=("LDB HOST\n"
              "[20:35:14.592] CreateTexture D3DERR_INVALIDCALL "
              "1x1 DXT1 managed\n"
              "[20:35:16.533] LockRect failed\n"
              "[20:35:38.443] Client peer exit 0xcfffffff\n")
        if include_m75:
            body+="M75_ROUTE_SESSION "+json.dumps(RECEIPT)+"\n"
            body+="M78_PROFILE_SESSION "+json.dumps(PROFILE)+"\n"
        host=body.encode("utf-8")
    if client is None:client=b"[20:33:55.000] client initialized\n"
    host_path="game/bin/L4D2BridgeLogs/"+SESSION+"/bridge-host-x64.log"
    client_path="game/bin/L4D2BridgeLogs/"+SESSION+"/bridge-client.log"
    data={host_path:host,client_path:client}
    if extra:data.update(extra)
    manifest={
      "schema":"ldb.m79.single-game-field.v1",
      "mode_declared_by_operator":"A",
      "files":[{"path":p,"size":len(raw),
                "sha256":m.sha(raw if not wrong_file_hash else b"changed")}
               for p,raw in sorted(data.items())],
      "host_receipts_from_raw_logs":[]
    }
    for key,raw in data.items():
        if key.endswith(".log"):
            rec=m.original_receipts(raw)
            if any(rec.values()):
                manifest["host_receipts_from_raw_logs"].append({
                    "source":key,
                    "receipts":{**{k:rows[-1:] for k,rows in rec.items()},
                                **{k+"_receipt_count":len(rows)
                                    for k,rows in rec.items()}}})
    if alter:alter(manifest,data)
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for path,raw in data.items():z.writestr(path,raw)
        z.writestr("measurement/M79-SOURCE-MANIFEST.json",
                   json.dumps(manifest)+"\n")
    return out.getvalue()

class WindowsM79OfflineEvidence(unittest.TestCase):
    def test_original_utf16_windows_report_is_apphang_not_av(self):
        r=m.triage(make_wer())
        self.assertEqual("windows_reported_hang",r["WER"]["windows_classification"])
        self.assertEqual("AppHangB1",r["WER"]["event_type"])
        self.assertEqual(WHEN.isoformat(),r["WER"]["event_time_utc"])
        self.assertTrue(r["WER"]["known_bridge_modules_present"]["left4neko.dll"])
        self.assertIsNone(r["WER"]["faulting_module_attributed"])
        self.assertEqual("unknown_no_dump",r["client_hang_stack_status"])
        self.assertTrue(r["causality_not_established"])
        self.assertFalse(r["performance_claim_admissible"])

    def test_utf8_original_wer_equivalent(self):
        r=m.triage(make_wer(version="utf8"))
        self.assertEqual("AppHangB1",r["WER"]["event_type"])

    def test_appcrash_different_classification_not_apphang(self):
        r=m.triage(make_wer(event="APPCRASH"))
        self.assertEqual("windows_reported_crash",r["WER"]["windows_classification"])

    def test_unknown_event_not_called_av(self):
        r=m.triage(make_wer(event="OtherWindowsEvent"))
        self.assertEqual("unclassified_wer_event",r["WER"]["windows_classification"])

    def test_report_for_wrong_process_is_refused(self):
        raw=make_wer(version="utf8").replace(b"left4dead2.exe",b"notepad.exe")
        raw=raw.replace(b"Left For Neko",b"Notepad")
        with self.assertRaisesRegex(m.InvalidHangEvidence,"not identify"):
            m.triage(raw)

    def test_duplicate_wer_key_refused(self):
        raw=make_wer(version="utf8")+b"EventType=APPCRASH\r\n"
        with self.assertRaisesRegex(m.InvalidHangEvidence,"duplicate"):
            m.triage(raw)

    def test_invalid_filetime_rejected(self):
        raw=make_wer(version="utf8").replace(str(WER_TICKS).encode(),b"1000",1)
        with self.assertRaisesRegex(m.InvalidHangEvidence,"EventTime"):
            m.triage(raw)

    def test_upload_before_event_rejected(self):
        old=str(WER_TICKS+40000000).encode()
        raw=make_wer(version="utf8").replace(old,str(WER_TICKS-100000).encode())
        with self.assertRaisesRegex(m.InvalidHangEvidence,"UploadTime"):
            m.triage(raw)

    def test_windows_event_1001_apphang_not_exception_code(self):
        xml=b'''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
        <System><Provider Name="Windows Error Reporting"/><EventID>1001</EventID></System>
        <EventData><Data>AppHangB1</Data><Data>9e5e</Data>
        <Data>134217728</Data></EventData></Event>'''
        r=m.triage(make_wer(),event_xml=xml)
        self.assertEqual(1001,r["windows_event_export"][0]["event_id"])
        self.assertTrue(r["windows_event_export"][0]["AppHangB1_mentioned"])
        self.assertIsNone(r["WER"]["faulting_module_attributed"])

    def test_windows_event_wrong_type_refused(self):
        xml=b'''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
        <System><EventID>2000</EventID></System></Event>'''
        with self.assertRaisesRegex(m.InvalidHangEvidence,"crash/hang event"):
            m.triage(make_wer(),event_xml=xml)

    def test_valid_original_synthetic_m79_archive_does_not_imply_wer_cause(self):
        r=m.triage(make_wer(),make_archive(),
                   local_log_date="2026-12-11",log_utc_offset_minutes=-480)
        self.assertEqual(1,r["field_archive"]["distinct_original_host_sessions"])
        self.assertTrue(r["field_archive"]["single_unambiguous_host_session"])
        self.assertEqual(139899,
            r["field_archive"]["original_host_receipts"][0]["native_scalar"])
        events=r["candidate_timeline"]
        self.assertEqual(3,len(events))
        self.assertEqual("create_texture_invalidcall",events[0]["event_kinds"][0])
        self.assertAlmostEqual(-19.699,events[0]["relative_to_WER_seconds"],places=3)
        self.assertAlmostEqual(4.152,events[2]["relative_to_WER_seconds"],places=3)
        self.assertTrue(r["causality_not_established"])

    def test_declared_a_profile_not_independent_execution_proof(self):
        r=m.triage(make_wer(),make_archive(include_m75=False))
        self.assertEqual("A",r["field_archive"]["collector_declared_mode_not_execution_proof"])
        self.assertEqual(0,r["field_archive"]["distinct_original_host_sessions"])
        self.assertFalse(r["field_archive"]["single_unambiguous_host_session"])

    def test_local_bridge_clock_needs_date_and_utc_offset(self):
        r=m.triage(make_wer(),make_archive())
        self.assertTrue(all(e["utc"] is None for e in r["candidate_timeline"]))
        self.assertTrue(any("cannot be aligned" in x for x in r["findings"]))

    def test_log_clock_wrong_offset_does_not_change_wer_identity(self):
        r=m.triage(make_wer(),make_archive(),
                   local_log_date="2026-12-11",log_utc_offset_minutes=-420)
        self.assertEqual(WHEN.isoformat(),r["WER"]["event_time_utc"])
        event=r["candidate_timeline"][-1]
        self.assertLess(event["relative_to_WER_seconds"],0)
        self.assertTrue(r["causality_not_established"])

    def test_swapped_original_m79_file_rejected_sha_mismatch(self):
        with self.assertRaisesRegex(m.InvalidHangEvidence,"SHA/size"):
            m.triage(make_wer(),make_archive(wrong_file_hash=True))

    def test_host_receipt_duplicate_summary_conflict_rejected(self):
        def mutate(manifest,data):
            manifest["host_receipts_from_raw_logs"][0]["receipts"]["m75_receipt_count"]=0
        with self.assertRaisesRegex(m.InvalidHangEvidence,"contradicts"):
            m.triage(make_wer(),make_archive(alter=mutate))

    def test_nonmatching_original_m75_route_totals_rejected(self):
        obj=dict(RECEIPT)
        obj["executed_draws"]+=1
        host=("M75_ROUTE_SESSION "+json.dumps(obj)+"\n").encode()
        with self.assertRaisesRegex(m.InvalidHangEvidence,"don't reconcile"):
            m.triage(make_wer(),make_archive(host=host))

    def test_multiple_source_host_sessions_explicitly_ambiguous(self):
        obj=dict(RECEIPT)
        obj["session_id"]="second-synthetic-session"
        obj["host_pid"]=9876
        second=("M75_ROUTE_SESSION "+json.dumps(obj)+"\n").encode()
        extra={"game/bin/L4D2BridgeLogs/second-synthetic-session/"
               "bridge-host-x64.log":second}
        r=m.triage(make_wer(),make_archive(extra=extra))
        self.assertFalse(r["field_archive"]["single_unambiguous_host_session"])
        self.assertEqual(2,r["field_archive"]["distinct_original_host_sessions"])
        self.assertTrue(any("ambiguous across" in why for why in r["findings"]))

    def test_duplicate_archive_entry_rejected(self):
        src=make_archive()
        out=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(src)) as z,zipfile.ZipFile(out,"w") as w:
            for name in z.namelist():
                w.writestr(name,z.read(name))
            # Duplicate original client log entry is an ambiguity, not latest wins.
            w.writestr("game/bin/L4D2BridgeLogs/"+SESSION+"/bridge-client.log",b"bad")
        with self.assertRaisesRegex(m.InvalidHangEvidence,"duplicate"):
            m.triage(make_wer(),out.getvalue())

    def test_unlisted_raw_file_rejected(self):
        src=make_archive()
        out=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(src)) as z,zipfile.ZipFile(out,"w") as w:
            for name in z.namelist():w.writestr(name,z.read(name))
            w.writestr("game/other.log",b"unlisted")
        with self.assertRaisesRegex(m.InvalidHangEvidence,"unlisted"):
            m.triage(make_wer(),out.getvalue())

    def test_untrusted_observer_receipt_does_not_create_client_stack(self):
        r=m.triage(make_wer(),make_archive())
        self.assertEqual("unknown_no_dump",r["client_hang_stack_status"])
        self.assertIsNone(r["WER"]["faulting_module_attributed"])

    def test_client_peer_exit_cannot_be_windows_exception_claim(self):
        r=m.triage(make_wer(),make_archive(),
                   local_log_date="2026-12-11",log_utc_offset_minutes=-480)
        self.assertTrue(any("NOT a Windows" in why for why in r["findings"]))
        self.assertEqual("windows_reported_hang",r["WER"]["windows_classification"])

    def test_bad_manual_utc_offset_refused(self):
        with self.assertRaisesRegex(m.InvalidHangEvidence,"UTC offset"):
            m.triage(make_wer(),make_archive(),log_utc_offset_minutes=2000)

    def test_original_report_file_not_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            home=Path(td)
            wer=home/"Report.wer"
            out=home/"result.json"
            wer.write_bytes(make_wer())
            out.write_text("do not overwrite")
            try:
                m.triage(wer.read_bytes())
            except Exception:
                self.fail("valid WER metadata must be parseable")
            self.assertEqual("do not overwrite",out.read_text())

if __name__=="__main__":unittest.main()

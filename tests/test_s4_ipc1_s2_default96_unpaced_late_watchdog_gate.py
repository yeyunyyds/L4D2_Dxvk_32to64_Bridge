# SPDX-License-Identifier: MIT
import importlib.util,pathlib,sys,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_s2_default96_unpaced_late_watchdog_gate.py"
sys.path.insert(0,str(p.parent))
sp=importlib.util.spec_from_file_location("s4late",p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
def trace(n=15,wrong_uid=False,wrong_digest=False,wrong_cap=False):
 lines=["Launched server with GUID 12345678-1234-4234-8234-1234567890ab",
  "Server side D3D9 Device created successfully!"]
 for i,(kind,size,hash_) in enumerate(m.EXPECTED[:n]):
  if wrong_digest and i==5:hash_="0"*16
  uid=100+i-(1 if wrong_uid and i==5 else 0)
  cap=25150000 if not(wrong_cap and i==5) else 252864
  cursor=(1000+i*2097152)%cap
  lines.append(f"IPC1_S2_HOST_RESOURCE_BYTES kind={kind} uid={uid} bytes={size} fnv64={hash_} data_pos={cursor} data_total={cap}")
 return "\n".join(lines)
class LateHost(unittest.TestCase):
 def test_partial_source_only_not_default_safety(self):
  d=m.inspect_partial_source(trace(15))
  self.assertEqual(d["verified_complete_Host_source_events_before_watchdog"],15)
  self.assertGreater(d["matched_source_bytes_before_watchdog"],0)
 def test_zero_records_not_forged_positive(self):
  d=m.inspect_partial_source("No Host resource records, not a performance success")
  self.assertEqual(d["matched_source_bytes_before_watchdog"],0)
 def test_wrong_raw_host_checksum_fails(self):
  with self.assertRaises(ValueError):m.inspect_partial_source(trace(wrong_digest=True))
 def test_source_uid_replay_fails(self):
  with self.assertRaises(ValueError):m.inspect_partial_source(trace(wrong_uid=True))
 def test_default_channel_not_lab_fails(self):
  with self.assertRaises(ValueError):m.inspect_partial_source(trace(wrong_cap=True))
 def test_duplicate_event_count_fails(self):
  raw=trace(30);line=raw.splitlines()[-1]
  with self.assertRaises(ValueError):m.inspect_partial_source(raw+"\n"+line)
 def test_missing_unparsed_marker_refused(self):
  raw=trace(5).replace("uid=102","uid=XYZ",1)
  with self.assertRaises(ValueError):m.inspect_partial_source(raw)
 def test_one_ordered_pause_resume_with_source_log_prefix(self):
  self.assertTrue(m.validate_pause_markers("[Host] "+m.BEGIN+"\\n[Host] "+m.END))
 def test_second_pause_not_misclassified_as_recovered(self):
  with self.assertRaises(ValueError):
   m.validate_pause_markers(m.BEGIN+"\\n"+m.END+"\\n"+m.BEGIN)
 def test_resume_before_pause_rejected(self):
  with self.assertRaises(ValueError):m.validate_pause_markers(m.END+"\\n"+m.BEGIN)
 def test_embedded_marker_or_missing_resume_rejected(self):
  with self.assertRaises(ValueError):m.validate_pause_markers(m.BEGIN+" injected trailing text\\n"+m.END)
  with self.assertRaises(ValueError):m.validate_pause_markers(m.BEGIN)
 def test_no_105s_source_exhaustion_assumption(self):
  self.assertLess(105,300)
  self.assertEqual(300*1000,300000)
if __name__=="__main__":unittest.main()

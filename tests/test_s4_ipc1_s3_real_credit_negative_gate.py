# SPDX-License-Identifier: MIT
import importlib.util,pathlib,sys,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_s3_real_credit_negative_gate.py"
sys.path.insert(0,str(p.parent))
sp=importlib.util.spec_from_file_location("s4credit",p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
def make():
 return {name:("pre\n"+mark+"\npost\n").encode() for name,mark in m.FILES.items()}
class PhysicalCredit(unittest.TestCase):
 def test_two_roles_and_real_negative_not_performance(self):
  result=m.verify(make())
  self.assertTrue(result["negative_real_two_pid_old_blob_corruption_reported"])
  self.assertFalse(result["performance_record_eligible"])
  self.assertFalse(result["original_linked_s2_client_host_correctness_proven"])
 def test_missing_host_read_credit_refused(self):
  d=make();del d["work/s3sync/positive.host.out"]
  with self.assertRaises(ValueError):m.verify(d)
 def test_missing_negative_host_corruption_refused(self):
  d=make();del d["work/s3sync/negative.host.out"]
  with self.assertRaises(ValueError):m.verify(d)
 def test_wrong_source_method_refused(self):
  d=make();d["work/s3sync/method.txt"]=b"unverified source"
  with self.assertRaises(ValueError):m.verify(d)
 def test_negative_not_rebranded_as_positive(self):
  d=make();d["work/s3sync/positive.host.out"]+=b"EXPECTED_NEGATIVE_NOT_PERFORMANCE_SUCCESS"
  with self.assertRaises(ValueError):m.verify(d)
 def test_negative_pos_mix_refused(self):
  d=make();d["work/s3sync/negative.client.out"]+=b"IPC1_S3_ORIGINAL_SYNC_REAL_OS_HOST_CREDIT_POSITIVE"
  with self.assertRaises(ValueError):m.verify(d)
 def test_reject_exe_from_artifact(self):
  d=make();d["work/s3sync/client32.exe"]=b"MZ"
  with self.assertRaises(ValueError):m.verify(d)
 def test_corrupt_utf8(self):
  d=make();d["work/s3sync/positive.client.out"]=b"\xff"
  with self.assertRaises(UnicodeDecodeError):m.verify(d)
if __name__=="__main__":unittest.main()

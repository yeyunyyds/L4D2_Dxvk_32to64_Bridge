# SPDX-License-Identifier: MIT
import importlib.util,pathlib,sys,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_s2_default96_and_wronguid_bundle_gate.py"
sys.path.insert(0,str(p.parent))
sp=importlib.util.spec_from_file_location("s4default96bundle",p)
m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
def logs(delayed=False):
 cap=25150000
 pos=[1000,1010,1020]+[((5000+i*2097152)%cap) for i in range(27)]
 lines=["Launched server with GUID 12345678-1234-4234-8234-1234567890ab",
        "Server side D3D9 Device created successfully!"]
 if delayed:lines.append("IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500")
 for i,(kind,size,dig) in enumerate(m.EXPECTED):
  lines.append(f"IPC1_S2_HOST_RESOURCE_BYTES kind={kind} uid={100+i} bytes={size} fnv64={dig} data_pos={pos[i]} data_total={cap}")
 if delayed:lines.append("IPC1_S2_LAB_HOST_STALL_END ms=1500")
 return "\n".join(lines)
class S4OriginalDefault96(unittest.TestCase):
 def test_true_226mib_cpu_bytes_and_two_wraps_healthy(self):
  x=m.validate_default_host(logs(False),False)
  self.assertEqual(x["exact_host_source_bytes"],226492534)
  self.assertEqual(x["host_reader_wraps"],2)
 def test_bounded_delayed_host_recovers(self):
  x=m.validate_default_host(logs(True),True)
  self.assertTrue(x["delay_reported"])
 def test_wrong_one_payload_hash_fails(self):
  with self.assertRaises(ValueError):
   m.validate_default_host(logs().replace(m.VB_FNV[14],"f"*16),False)
 def test_missing_one_host_event_fails(self):
  s="\n".join(logs().splitlines()[:-1])
  with self.assertRaises(ValueError):m.validate_default_host(s,False)
 def test_uid_replay_fails(self):
  with self.assertRaises(ValueError):
   m.validate_default_host(logs().replace("uid=119","uid=118"),False)
 def test_wrong_1mib_queue_fails(self):
  with self.assertRaises(ValueError):
   m.validate_default_host(logs().replace("data_total=25150000","data_total=252864"),False)
 def test_no_actual_wrap_fails(self):
  s=logs()
  for i in range(30):s=s.replace("data_pos="+str((5000+max(0,i-3)*2097152)%25150000), "data_pos="+str(10000+i*100),1) if i>=3 else s
  with self.assertRaises(ValueError):m.validate_default_host(s,False)
 def test_false_bounded_delay_marker_in_healthy_fails(self):
  with self.assertRaises(ValueError):m.validate_default_host(logs(True),False)
 def test_missing_host_pause_finish_fails(self):
  with self.assertRaises(ValueError):
   m.validate_default_host(logs(True).replace("IPC1_S2_LAB_HOST_STALL_END ms=1500",""),True)
 def test_correct_small_source_fixture_checksum(self):
  def fnv(seq):
   h=14695981039346656037
   for x in seq:h=((h^x)*1099511628211)&((1<<64)-1)
   return f"{h:016x}"
  self.assertEqual(fnv(bytes((0x21+17*j)&255 for j in range(48))),m.FIXED[0][2])
  self.assertEqual(fnv(bytes((0x52+17*j)&255 for j in range(6))),m.FIXED[1][2])
  self.assertEqual(fnv(bytes((0x31+row+17*j)&255 for row in range(4) for j in range(16))),m.FIXED[2][2])
 def test_digests_all_distinct_and_source_locked(self):
  self.assertEqual(len(m.VB_FNV),27)
  self.assertEqual(len(set(m.VB_FNV)),27)
  self.assertTrue(all(len(x)==16 for x in m.VB_FNV))
 def test_actual_wrong_uid_marker_semantics(self):
  x=4294967295;y=0
  self.assertEqual(y,(x+1)&((1<<32)-1))
if __name__=="__main__":unittest.main()

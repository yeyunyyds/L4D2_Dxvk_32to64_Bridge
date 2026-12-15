# SPDX-License-Identifier: MIT
import hashlib,importlib.util,json,pathlib,struct,sys,tempfile,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_s2_real_ring_byte_audit.py"
sys.path.insert(0,str(p.parent))
sp=importlib.util.spec_from_file_location("s4wrap",p)
m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
G="12345678-1234-4234-8234-1234567890ab"
def h(v):return hashlib.sha256(v).hexdigest()
def pe(machine,magic):
 x=bytearray(2048);x[:2]=b"MZ";struct.pack_into("<I",x,0x3c,128)
 x[128:132]=b"PE\0\0";struct.pack_into("<H",x,132,machine);struct.pack_into("<H",x,152,magic)
 return bytes(x)
def source_log():
 pos=[1000,1010,1020,40000,100000,230000,40000,100000,230000,40000,100000,230000,40000,100000,230000]
 lines=["Launched server with GUID "+G,"Server side D3D9 Device created successfully!"]
 for i,((kind,size,digest),c) in enumerate(zip(m.expected(),pos)):
  lines.append(f"IPC1_S2_HOST_RESOURCE_BYTES kind={kind} uid={100+i} bytes={size} fnv64={digest} data_pos={c} data_total=240000")
 return "\n".join(lines).encode()
def fixture(root):
 a=root/"pair";b=root/"logs";a.mkdir();b.mkdir()
 binaries={};manifest={}
 for role,(path,machine,magic) in m.EXPECTED.items():
  raw=pe(machine,magic);(a/pathlib.Path(path).name).write_bytes(raw)
  binaries[role]=h(raw);manifest[role]={"sha256":h(raw),"size_bytes":len(raw)}
 def j(name,data):(a/name).write_text(json.dumps(data),encoding="utf8")
 j("ipc1-s2-source-receipt.json",{"source_commit":m.UPSTREAM_SHA,"ipc_blobs":m.FILENAMES})
 j("ipc1-s2-outer-abi.json",{"transport_seven_unchanged":True,"legacy_client_c19_constructor_count":0})
 j("paired-binary-receipt.json",{"original_ipc_blobs":m.FILENAMES,"original_ipc_blobs_verified":7,"native_binaries":manifest})
 path=b/"real-resource-stress-001";path.mkdir()
 host=source_log();client=("Launching server with GUID "+G+"\n").encode()
 (path/m.HOST_LOG).write_bytes(host);(path/m.CLIENT_LOG).write_bytes(client)
 ring=m.analyze_host(host.decode())
 j("real-resource-ring-wrap-receipt.json",{
   "original_upstream_transport_files":7,"client32_sha256":binaries["client32"],
   "host64_sha256":"a"*64,"original_uninstrumented_host64_sha256":binaries["host64"],
   "test_only_host_resource_observer":True,"real_original_data_ring_wrap_stress":True,
   "client32_exit_code":0,"same_guid_syn_ack_continue":True,
   "actual_original_x86_d3d9_device":True,"actual_original_native_resource_calls":True,
   "host_observed_device_created":True,"host_payload_byte_equivalence_proven":True,
   "observed_resource_upload_UID_order_proven":True,
   "original_real_source_reader_cursor_observed":True,"host_original_command_uid_trace_proven":False,
   "game_pixels_verified":False,"performance_claim_authorized":False,"player_ready":False,
   "session_guid_sha256":h(G.encode()),
   "original_client_log_sha256":h(client),"original_host_log_sha256":h(host),
   "real_host_ring_wraps":3,"healthy_original_host_ring_wraps_verified":3,
   "host_verified_exact_bytes":ring["exact_host_cpu_source_bytes"],
   "host_observed_original_upload_uids":ring["host_resource_original_uids"],
   "host_resource_data_positions_words":ring["host_reader_cursors_words"]})
 return a,b
def alter(a,name,change):
 p=a/name;d=json.loads(p.read_text());change(d);p.write_text(json.dumps(d))
class S4Ring(unittest.TestCase):
 def setup(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  return fixture(pathlib.Path(t.name))
 def test_full_3mib_real_evidence_fixture_review_only(self):
  a,b=self.setup();v=m.audit(a,b)
  self.assertEqual(v["exact_host_cpu_source_bytes"],3145846)
  self.assertEqual(v["real_host_reader_wrap_count"],3)
  self.assertFalse(v["game_default_queue_params_tested"])
  self.assertFalse(v["fps_eligible"])
 def test_bad_host_trace_byte_corrupt_fails(self):
  a,b=self.setup();p=next(b.rglob(m.HOST_LOG))
  p.write_bytes(p.read_bytes().replace(b"fnv64=",b"fnv64=f",1))
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(original_host_log_sha256=h(p.read_bytes())))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_short_host_trace_fails(self):
  a,b=self.setup();p=next(b.rglob(m.HOST_LOG));p.write_bytes(b"\n".join(p.read_bytes().splitlines()[:-1]))
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(original_host_log_sha256=h(p.read_bytes())))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_wrong_wrap_count_fails(self):
  a,b=self.setup()
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(healthy_original_host_ring_wraps_verified=4))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_wrong_source_client_digest_fails(self):
  a,b=self.setup()
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(client32_sha256="f"*64))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_renaming_pristine_host_as_observer_fails(self):
  a,b=self.setup();actual=h((a/"L4D2Bridge64.exe").read_bytes())
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(host64_sha256=actual))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_claim_full_command_uid_trace_fails(self):
  a,b=self.setup()
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(host_original_command_uid_trace_proven=True))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_game_claim_fails(self):
  a,b=self.setup()
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(player_ready=True))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_missing_client_log_fails(self):
  a,b=self.setup();next(b.rglob(m.CLIENT_LOG)).unlink()
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_two_matching_sessions_are_ambiguous(self):
  a,b=self.setup();p=next(b.rglob(m.HOST_LOG))
  other=b/"replay";other.mkdir();(other/m.HOST_LOG).write_bytes(p.read_bytes())
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_one_uid_mutation_fails(self):
  a,b=self.setup();p=next(b.rglob(m.HOST_LOG))
  p.write_bytes(p.read_bytes().replace(b"uid=102",b"uid=101"))
  alter(a,"real-resource-ring-wrap-receipt.json",lambda x:x.update(original_host_log_sha256=h(p.read_bytes())))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_wrong_c19_original_source_fails(self):
  a,b=self.setup()
  alter(a,"ipc1-s2-outer-abi.json",lambda x:x.update(legacy_client_c19_constructor_count=1))
  with self.assertRaises(ValueError):m.audit(a,b)
if __name__=="__main__":unittest.main()

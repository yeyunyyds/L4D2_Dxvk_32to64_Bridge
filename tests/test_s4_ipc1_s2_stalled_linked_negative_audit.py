# SPDX-License-Identifier: MIT
import hashlib,importlib.util,json,pathlib,struct,sys,tempfile,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_s2_stalled_linked_negative_audit.py"
sys.path.insert(0,str(p.parent))
sp=importlib.util.spec_from_file_location("s4stall",p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
GUID="12345678-1234-4234-8234-1234567890ab"
def h(v):return hashlib.sha256(v).hexdigest()
def logs(g=GUID):
 client=("Launching server with GUID "+g+"\n"
   +"Sending SYN command, waiting for ACK from server\n"
   +"Ack received! Handshake completed! Telling server to continue\n"
   +m.OVERWRITE+"\n"+m.EXHAUSTED+"\n"+m.POST+"\n").encode()
 host=("Launched server with GUID "+g+"\n"
   +"Server started up, waiting for connection from client\n"
   +"Sync request received, sending ACK response\n"
   +"Handshake completed! Now waiting for incoming commands\n"
   +m.HOST_BEGIN+"\n").encode()
 return client,host
def pe(machine,magic):
 b=bytearray(2048);b[:2]=b"MZ";struct.pack_into("<I",b,0x3c,128)
 b[128:132]=b"PE\0\0";struct.pack_into("<H",b,132,machine)
 struct.pack_into("<H",b,152,magic);return bytes(b)
def fixture(root):
 a=root/"pair";b=root/"evidence";a.mkdir();b.mkdir()
 binaries={}
 for role,(path,machine,magic) in m.EXPECTED.items():
  data=pe(machine,magic);(a/pathlib.Path(path).name).write_bytes(data)
  binaries[role]=h(data)
 def put(name,d):(a/name).write_text(json.dumps(d),encoding="utf8")
 put("ipc1-s2-source-receipt.json",{"source_commit":m.UPSTREAM_SHA,"ipc_blobs":m.FILENAMES})
 put("ipc1-s2-outer-abi.json",{"transport_seven_unchanged":True,"legacy_client_c19_constructor_count":0})
 put("paired-binary-receipt.json",{"native_binaries":{k:{"sha256":v} for k,v in binaries.items()}})
 c,host=logs()
 receipt={"original_upstream_transport_files":7,
  "actual_client32_sha256":binaries["client32"],
  "actual_pristine_host64_sha256":binaries["host64"],
  "test_only_stalled_host64_sha256":"a"*64,
  "lab_config":{"clientChannelMemSize":1048576,"useSharedHeap":False,
     "disableTimeouts":False,"commandTimeout_ms":25,"commandRetries":2,"stall_ms":1500},
  "game_default_config_tested":False,"safe_failure_proven":False,
  "player_ready":False,"performance_claim_authorized":False,
  "expected_negative_proven":True,"original_writer_finite_retries_exhausted":True,
  "original_source_exhaustion_returns_without_fault":True,
  "inherited_original_fail_open_negative_reproduced":True,
  "session_guid_sha256":h(GUID.encode()),"original_client_log_sha256":h(c),
  "test_stalled_host_log_sha256":h(host)}
 put("real-host-stall-expected-negative-receipt.json",receipt)
 p=b/"real-host-stall-001";p.mkdir()
 (p/"bridge-client.log").write_bytes(c);(p/"bridge-host-x64.log").write_bytes(host)
 return a,b
def change(a,fn):
 p=a/"real-host-stall-expected-negative-receipt.json"
 d=json.loads(p.read_text());fn(d);p.write_text(json.dumps(d))
class StalledNegative(unittest.TestCase):
 def setup(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  return fixture(pathlib.Path(t.name))
 def test_true_laboratory_negative_no_default_promotion(self):
  a,b=self.setup();d=m.audit(a,b)
  self.assertEqual(d["status"],"ACTUAL_LINKED_S2_LAB_STALL_FAIL_OPEN_LOGS_INDEPENDENTLY_VERIFIED")
  self.assertFalse(d["old_blob_corruption_in_linked_S2_proven"])
  self.assertFalse(d["real_default_pressure_safe"])
 def test_missing_actual_raw_files_blocks_without_pretending_success(self):
  a,b=self.setup();p=next(b.rglob("bridge-host-x64.log"));p.unlink()
  d=m.audit(a,b)
  self.assertEqual(d["status"],"BLOCKED_MISSING_REAL_STALL_SESSION_RAW_LOGS")
  self.assertTrue(d["missing_host_log"])
  self.assertFalse(d["independently_verified_host_stall_client_retry"])
 def test_wrong_client_sha_cannot_take_other_session(self):
  a,b=self.setup();change(a,lambda d:d.update(original_client_log_sha256="f"*64))
  self.assertEqual(m.audit(a,b)["status"],"BLOCKED_MISSING_REAL_STALL_SESSION_RAW_LOGS")
 def test_wrong_default_timeout_disallowed(self):
  a,b=self.setup();change(a,lambda d:d["lab_config"].update(commandTimeout_ms=1000))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_fake_game_config_admission_refused(self):
  a,b=self.setup();change(a,lambda d:d.update(game_default_config_tested=True))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_claim_failure_safely_handled_refused(self):
  a,b=self.setup();change(a,lambda d:d.update(safe_failure_proven=True))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_client_warning_order_refused(self):
  a,b=self.setup();c,host=logs()
  c=c.replace(m.OVERWRITE.encode()+b"\n"+m.EXHAUSTED.encode(),
              m.EXHAUSTED.encode()+b"\n"+m.OVERWRITE.encode())
  p=next(b.rglob("bridge-client.log"));p.write_bytes(c)
  change(a,lambda d:d.update(original_client_log_sha256=h(c)))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_wrong_host_guid_refused(self):
  a,b=self.setup();p=next(b.rglob("bridge-host-x64.log"))
  host=p.read_bytes().replace(GUID.encode(),b"11111111-1111-4111-8111-111111111111")
  p.write_bytes(host);change(a,lambda d:d.update(test_stalled_host_log_sha256=h(host)))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_unmodified_host_claim_as_stalled_refused(self):
  a,b=self.setup();v=h((a/"L4D2Bridge64.exe").read_bytes())
  change(a,lambda d:d.update(test_only_stalled_host64_sha256=v))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_bad_original_upstream_manifest_refused(self):
  a,b=self.setup();p=a/"ipc1-s2-source-receipt.json";d=json.loads(p.read_text())
  d["ipc_blobs"]["util_ipcchannel.h"]="0"*40;p.write_text(json.dumps(d))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_duplicate_actual_host_source_sha_blocks(self):
  a,b=self.setup();raw=next(b.rglob("bridge-host-x64.log")).read_bytes()
  d=b/"other";d.mkdir();(d/"bridge-host-x64.log").write_bytes(raw)
  with self.assertRaises(ValueError):m.audit(a,b)
if __name__=="__main__":unittest.main()

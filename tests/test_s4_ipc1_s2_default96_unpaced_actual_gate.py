# SPDX-License-Identifier: MIT
import hashlib,importlib.util,json,pathlib,struct,sys,tempfile,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_s2_default96_unpaced_actual_gate.py"
sys.path.insert(0,str(p.parent))
spec=importlib.util.spec_from_file_location("s4unpaced",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
G="12345678-1234-4234-8234-1234567890ab"
def sha(v):return hashlib.sha256(v).hexdigest()
def binary(machine,magic):
 x=bytearray(2048);x[:2]=b"MZ";struct.pack_into("<I",x,0x3c,128)
 x[128:132]=b"PE\0\0";struct.pack_into("<H",x,132,machine)
 struct.pack_into("<H",x,152,magic);return bytes(x)
def fixture(root):
 pair=root/"pair";logs=root/"logs";pair.mkdir();logs.mkdir()
 b={}
 for role,(path,machine,magic) in m.PE_ROLES.items():
  raw=binary(machine,magic);(pair/pathlib.Path(path).name).write_bytes(raw);b[role]=sha(raw)
 def write(path,name,data):(path/name).write_text(json.dumps(data),encoding="utf8")
 write(pair,"ipc1-s2-source-receipt.json",{"source_commit":m.UPSTREAM_SHA,"ipc_blobs":m.FILENAMES})
 write(pair,"ipc1-s2-outer-abi.json",{"transport_seven_unchanged":True,"legacy_client_c19_constructor_count":0})
 write(pair,"paired-binary-receipt.json",{"original_ipc_blobs":m.FILENAMES,
    "original_ipc_blobs_verified":7,"native_binaries":{k:{"sha256":v} for k,v in b.items()}})
 cap=25150000
 positions=[1000,1010,1020]+[((5000+i*2097152)%cap) for i in range(27)]
 text=["Launched server with GUID "+G,"Server side D3D9 Device created successfully!"]
 for i,(kind,size,digest) in enumerate(m.EXPECTED):
  text.append(f"IPC1_S2_HOST_RESOURCE_BYTES kind={kind} uid={100+i} bytes={size} fnv64={digest} data_pos={positions[i]} data_total={cap}")
 host="\n".join(text).encode()
 client=("Launching server with GUID "+G+"\n").encode()
 lab=logs/"real-resource-unpaced-abc";lab.mkdir()
 (lab/"bridge-client.log").write_bytes(client)
 (lab/"bridge-host-x64.log").write_bytes(host)
 receipt={"experiment":"original-ipc1-default-96MiB-unpaced-full-native",
  "original_transport_blobs_sha_locked":7,"source_default_channel_bytes":96*1024*1024,
  "source_default_command_timeout_ms":1000,"source_default_command_retries":300,
  "source_default_disable_timeouts":True,"source_default_use_shared_heap":False,
  "actual_pristine_x86_Client_DLL_sha256":b["client32"],
  "actual_pristine_x64_Host_EXE_sha256":b["host64"],
  "actual_lab_only_observed_Host_EXE_sha256":"a"*64,
  "unpaced_x86_Client_Upload_rounds":27,"per_round_Host_Reply_Fence":False,
  "external_watchdog_seconds":105,"external_watchdog_killed":False,
  "observed_original_retry_exhaustion":False,"unpaced_full_NVIDIA_96MiB_pass":True,
  "unpaced_failure_class":"NONE","client32_exit_code":0,
  "player_ready":False,"game_pixels":False,"fps_claim_authorized":False,
  "client_completed_upload_indexes":list(range(27)),
  "client_stdout_sha256":"b"*64,"session_guid_sha256":sha(G.encode()),
  "actual_x86_Client_log_sha256":sha(client),"actual_x64_Host_log_sha256":sha(host),
  "host_log_consumer_events":30,"real_default_host_reader_wraps":2,
  "default_complete_resource_bytes_checked":226492534,
  "actual_default_host_data_ring_words":cap,
  "observed_default_host_upload_uids":[100+i for i in range(30)],
  "real_default_host_reader_positions":positions}
 write(logs,"real-original-default-96MiB-unpaced-receipt.json",receipt)
 return pair,logs
def edit(logs,key,val):
 f=logs/"real-original-default-96MiB-unpaced-receipt.json"
 x=json.loads(f.read_text());x[key]=val;f.write_text(json.dumps(x))
class Unpaced(unittest.TestCase):
 def setup(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  return fixture(pathlib.Path(t.name))
 def test_true_full_226mib_cpu_transport_but_no_game(self):
  p,l=self.setup();result=m.audit(p,l)
  self.assertEqual(result["status"],"ACTUAL_S2_ORIGINAL_96MIB_UNPACED_CPU_SOURCE_PARITY_VERIFIED")
  self.assertFalse(result["default_96MiB_unpaced_late_reader_safe"])
  self.assertFalse(result["fps_eligible"])
 def test_forged_per_round_fence_blocks(self):
  p,l=self.setup();edit(l,"per_round_Host_Reply_Fence",True)
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_killed_client_not_success(self):
  p,l=self.setup();edit(l,"external_watchdog_killed",True)
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_no_permanent_deadlock_claim_from_105s(self):
  p,l=self.setup();edit(l,"unpaced_full_NVIDIA_96MiB_pass",False)
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_wrong_client_native_exit(self):
  p,l=self.setup();edit(l,"client32_exit_code",19)
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_missing_any_unpaced_upload(self):
  p,l=self.setup();edit(l,"client_completed_upload_indexes",list(range(26)))
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_wrong_original_host_source_blob(self):
  p,l=self.setup();f=p/"ipc1-s2-source-receipt.json"
  d=json.loads(f.read_text());d["ipc_blobs"]["util_ipcchannel.h"]="f"*40;f.write_text(json.dumps(d))
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_host_real_data_corrupted_fails_even_if_receipt_hash_updated(self):
  p,l=self.setup();f=next(l.rglob("bridge-host-x64.log"))
  d=f.read_bytes().replace(m.EXPECTED[5][2].encode(),b"f"*16)
  f.write_bytes(d);edit(l,"actual_x64_Host_log_sha256",sha(d))
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_missing_unpaced_raw_log_blocks(self):
  p,l=self.setup();next(l.rglob("bridge-host-x64.log")).unlink()
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_wrong_source_ring_capacity(self):
  p,l=self.setup();f=next(l.rglob("bridge-host-x64.log"))
  d=f.read_bytes().replace(b"data_total=25150000",b"data_total=252864")
  f.write_bytes(d);edit(l,"actual_x64_Host_log_sha256",sha(d))
  with self.assertRaises(ValueError):m.audit(p,l)
 def test_false_UID_replay(self):
  p,l=self.setup();f=next(l.rglob("bridge-host-x64.log"))
  d=f.read_bytes().replace(b"uid=117",b"uid=116")
  f.write_bytes(d);edit(l,"actual_x64_Host_log_sha256",sha(d))
  with self.assertRaises(ValueError):m.audit(p,l)
if __name__=="__main__":unittest.main()

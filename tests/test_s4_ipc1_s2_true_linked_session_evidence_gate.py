# SPDX-License-Identifier: MIT
import copy,hashlib,importlib.util,json,pathlib,struct,sys,tempfile,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_s2_true_linked_session_evidence_gate.py"
sys.path.insert(0,str(p.parent));spec=importlib.util.spec_from_file_location("s4linked",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
UP=m.UPSTREAM_SHA
G1="12345678-1234-4234-8234-1234567890ab"
G2="22345678-1234-4234-8234-1234567890ab"
def h(x):return hashlib.sha256(x).hexdigest()
def log_pair(g,device=False):
 c=("Launching server with GUID "+g+"\n"+"\n".join(m.C_ORDER)+"\n").encode()
 host=("Launched server with GUID "+g+"\n"+"\n".join(m.H_ORDER)+"\n"+
        ("Server side D3D9 Device created successfully!\n" if device else "")).encode()
 return c,host
def pe_bytes(machine,magic):
 b=bytearray(2048);b[:2]=b"MZ";struct.pack_into("<I",b,0x3c,128)
 b[128:132]=b"PE\0\0";struct.pack_into("<H",b,132,machine);struct.pack_into("<H",b,152,magic)
 return bytes(b)
def fixture(root):
 pair=root/"pair";logs=root/"logs";pair.mkdir();logs.mkdir()
 binary={}
 manifest={}
 for role,(name,machine,magic) in m.EXPECTED.items():
  data=pe_bytes(machine,magic);(pair/pathlib.Path(name).name).write_bytes(data)
  binary[role]=h(data);manifest[role]={"sha256":h(data),"size_bytes":len(data)}
 def put(name,data):(pair/name).write_text(json.dumps(data),encoding="utf8")
 put("ipc1-s2-source-receipt.json",{"source_commit":UP,"ipc_blobs":m.FILENAMES})
 put("ipc1-s2-outer-abi.json",{"transport_seven_unchanged":True,"legacy_client_c19_constructor_count":0})
 put("paired-binary-receipt.json",{"original_ipc_blobs":m.FILENAMES,"native_binaries":manifest})
 for role,g in (("entry",G1),("resources",G2)):
  c,host=log_pair(g,role=="resources")
  loc=logs/role;loc.mkdir()
  (loc/"bridge-client.log").write_bytes(c);(loc/"bridge-host-x64.log").write_bytes(host)
  flags={"original_upstream_transport_files":7,"client32_exit_code":0,"same_guid_syn_ack_continue":True,
         "session_guid_sha256":h(g.encode())}
  if role=="entry":
   flags.update({"actual_client32_sha256":binary["client32"],"actual_host64_sha256":binary["host64"],
    "real_two_process_session_proven":True,"client_log_sha256":h(c),"host_log_sha256":h(host),
    "game_device_created":False,"game_pixels":False,"performance_claim_authorized":False,"player_ready":False})
   filename="real-session-handshake-receipt.json"
  else:
   flags.update({"client32_sha256":binary["client32"],"host64_sha256":binary["host64"],
    "actual_original_x86_d3d9_device":True,"actual_original_native_resource_calls":True,
    "host_observed_device_created":True,"original_client_log_sha256":h(c),
    "original_host_log_sha256":h(host),"host_payload_byte_equivalence_proven":False,
    "host_original_command_uid_trace_proven":False,"game_pixels_verified":False,
    "performance_claim_authorized":False,"player_ready":False})
   filename="real-resource-roundtrip-receipt.json"
  put(filename,flags)
 return pair,logs
def change(pair,name,fn):
 p=pair/name;d=json.loads(p.read_text());fn(d);p.write_text(json.dumps(d))
class Linked(unittest.TestCase):
 def setup(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  return fixture(pathlib.Path(t.name))
 def test_positive_source_only_boundary(self):
  a,b=self.setup();x=m.audit(a,b)
  self.assertTrue(x["real_x86_client_dll_host64_handshake"])
  self.assertFalse(x["host_gpu_vb_ib_texture_byte_equivalence"])
  self.assertFalse(x["fps_performance_eligible"])
 def test_resource_claimed_bytes_fail(self):
  a,b=self.setup()
  change(a,"real-resource-roundtrip-receipt.json",lambda x:x.update(host_payload_byte_equivalence_proven=True))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_resource_claimed_gpu_pixels_fail(self):
  a,b=self.setup()
  change(a,"real-resource-roundtrip-receipt.json",lambda x:x.update(game_pixels_verified=True))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_resource_wrong_client_sha(self):
  a,b=self.setup()
  change(a,"real-resource-roundtrip-receipt.json",lambda x:x.update(client32_sha256="f"*64))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_handshake_wrong_guid_receipt(self):
  a,b=self.setup()
  change(a,"real-session-handshake-receipt.json",lambda x:x.update(session_guid_sha256="a"*64))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_handshake_wrong_original_order(self):
  a,b=self.setup()
  p=b/"entry/bridge-client.log";p.write_bytes(p.read_bytes().replace(b"Ack received!",b"NO ACK"))
  change(a,"real-session-handshake-receipt.json",lambda x:x.update(client_log_sha256=h(p.read_bytes())))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_resource_host_device_missing(self):
  a,b=self.setup();p=b/"resources/bridge-host-x64.log";p.write_bytes(p.read_bytes().replace(
    b"Server side D3D9 Device created successfully!",b"NO_DEVICE"))
  change(a,"real-resource-roundtrip-receipt.json",lambda x:x.update(original_host_log_sha256=h(p.read_bytes())))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_nonzero_client_exit_fails(self):
  a,b=self.setup()
  change(a,"real-resource-roundtrip-receipt.json",lambda x:x.update(client32_exit_code=1))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_replayed_log_fails(self):
  a,b=self.setup();p=b/"resources/bridge-client.log";p.write_bytes((b/"entry/bridge-client.log").read_bytes())
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_upload_original_source_proof_missing(self):
  a,b=self.setup()
  change(a,"ipc1-s2-source-receipt.json",lambda x:x.update(ipc_blobs={"x":"fake"}))
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_pair_binary_corrupted(self):
  a,b=self.setup();p=a/"d3d9.dll";p.write_bytes(p.read_bytes()+b"bad")
  with self.assertRaises(ValueError):m.audit(a,b)
 def test_handshake_not_resource_proof(self):
  a,b=self.setup()
  change(a,"real-resource-roundtrip-receipt.json",lambda x:x.update(actual_original_native_resource_calls=False))
  with self.assertRaises(ValueError):m.audit(a,b)
if __name__=="__main__":unittest.main()

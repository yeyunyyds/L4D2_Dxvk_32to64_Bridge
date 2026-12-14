# SPDX-License-Identifier: MIT
import copy,hashlib,importlib.util,json,pathlib,struct,sys,unittest,zipfile
from io import BytesIO
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_actual_native_pair_artifact_gate.py"
sys.path.insert(0,str(p.parent))
spec=importlib.util.spec_from_file_location("s4pair",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def binary(machine,magic):
 b=bytearray(1050);b[:2]=b"MZ";struct.pack_into("<I",b,0x3c,128)
 b[128:132]=b"PE\0\0";struct.pack_into("<H",b,132,machine)
 struct.pack_into("<H",b,152,magic)
 return bytes(b)
def fixture():
 out={}
 r={}
 for label,(path,machine,magic) in m.EXPECTED.items():
  data=binary(machine,magic);out[path]=data
  r[label]={"path":path,"machine_hex":f"0x{machine:04x}",
    "optional_magic_hex":f"0x{magic:04x}","size_bytes":len(data),"sha256":m.sha(data)}
 source={"source_commit":m.UPSTREAM_SHA,
  "ldb_base":"939bf4f102d5339fca0360f2f55a7267a64e2091",
  "ipc_blobs":m.FILENAMES,"patch_sha256":"a"*64}
 outer={"transport_seven_unchanged":True,"legacy_client_c19_constructor_count":0}
 receipt={"source_commit":m.UPSTREAM_SHA,"source_patch_sha256":"a"*64,
  "original_ipc_blobs":m.FILENAMES,"original_ipc_blobs_verified":7,
  "native_binaries":r,"native_compilation_passed":True,
  "full_bridge_two_process_test_passed":False,
  "d3d9_lock_upload_test_passed":False,"game_pixels_verified":False,
  "performance_claim_authorized":False,"player_ready":False}
 for path,data in zip(m.RECEIPTS,[source,outer,receipt]):
  out[path]=json.dumps(data).encode()
 return out
def update(obj,key,value):
 d=json.loads(obj[m.RECEIPTS[2]]);d[key]=value
 obj[m.RECEIPTS[2]]=json.dumps(d).encode()
class ActualPair(unittest.TestCase):
 def test_true_pair_only_no_game_proof(self):
  a=m.inspect(fixture())
  self.assertEqual(a["status"],"ACTUAL_S2_COMPILE_ONLY_PAIR_INDEPENDENTLY_VERIFIED")
  self.assertFalse(a["original_bridge_two_pid_handshake_proven"])
  self.assertFalse(a["fps_p99_authorized"])
 def test_client_machine_swapped(self):
  x=fixture();x[m.EXPECTED["client32"][0]]=binary(0x8664,0x20b)
  with self.assertRaises(ValueError):m.inspect(x)
 def test_host_machine_swapped(self):
  x=fixture();x[m.EXPECTED["host64"][0]]=binary(0x14c,0x10b)
  with self.assertRaises(ValueError):m.inspect(x)
 def test_valid_pe_corrupted_hash(self):
  x=fixture();name=m.EXPECTED["host64"][0]
  x[name]=x[name]+b"poison"
  with self.assertRaises(ValueError):m.inspect(x)
 def test_missing_host(self):
  x=fixture();del x[m.EXPECTED["host64"][0]]
  with self.assertRaises(ValueError):m.inspect(x)
 def test_upstream_one_blob_mutated(self):
  x=fixture();source=json.loads(x[m.RECEIPTS[0]])
  source["ipc_blobs"]["util_ipcchannel.h"]="0"*40
  x[m.RECEIPTS[0]]=json.dumps(source).encode()
  with self.assertRaises(ValueError):m.inspect(x)
 def test_outer_c19_residue(self):
  x=fixture();outer=json.loads(x[m.RECEIPTS[1]])
  outer["legacy_client_c19_constructor_count"]=1
  x[m.RECEIPTS[1]]=json.dumps(outer).encode()
  with self.assertRaises(ValueError):m.inspect(x)
 def test_player_ready_true_fails(self):
  x=fixture();update(x,"player_ready",True)
  with self.assertRaises(ValueError):m.inspect(x)
 def test_claim_runtime_e2e_true_fails(self):
  x=fixture();update(x,"full_bridge_two_process_test_passed",True)
  with self.assertRaises(ValueError):m.inspect(x)
 def test_wrong_binary_filename(self):
  x=fixture();d=json.loads(x[m.RECEIPTS[2]])
  d["native_binaries"]["client32"]["path"]="/game/d3d9.dll"
  x[m.RECEIPTS[2]]=json.dumps(d).encode()
  with self.assertRaises(ValueError):m.inspect(x)
 def test_stale_patch_receipt(self):
  x=fixture();d=json.loads(x[m.RECEIPTS[2]])
  d["source_patch_sha256"]="f"*64
  x[m.RECEIPTS[2]]=json.dumps(d).encode()
  with self.assertRaises(ValueError):m.inspect(x)
 def test_exact_archive_roundtrip(self):
  b=BytesIO();d=fixture()
  with zipfile.ZipFile(b,"w") as z:
   for path,raw in d.items():z.writestr(path,raw)
  import tempfile
  with tempfile.TemporaryDirectory() as t:
   path=pathlib.Path(t)/"pair.zip";path.write_bytes(b.getvalue())
   self.assertEqual(set(m.load_archive(path)),set(d))
 def test_archive_traversal_fails(self):
  b=BytesIO()
  with zipfile.ZipFile(b,"w") as z:z.writestr("../bad.dll",b"wow")
  import tempfile
  with tempfile.TemporaryDirectory() as t:
   path=pathlib.Path(t)/"bad.zip";path.write_bytes(b.getvalue())
   with self.assertRaises(ValueError):m.load_archive(path)
 def test_zip_duplicate_member_fails(self):
  b=BytesIO()
  with zipfile.ZipFile(b,"w") as z:
   import warnings
   with warnings.catch_warnings():
    warnings.simplefilter("ignore");z.writestr("x",b"1");z.writestr("x",b"2")
  import tempfile
  with tempfile.TemporaryDirectory() as t:
   path=pathlib.Path(t)/"duplicate.zip";path.write_bytes(b.getvalue())
   with self.assertRaises(ValueError):m.load_archive(path)
if __name__=="__main__":unittest.main()

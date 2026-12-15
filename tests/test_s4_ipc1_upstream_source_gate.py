# SPDX-License-Identifier: MIT
import importlib.util,pathlib,tempfile,unittest
from unittest.mock import patch
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_upstream_source_gate.py"
spec=importlib.util.spec_from_file_location("s4ipc1",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Upstream(unittest.TestCase):
 def fixture(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  root=pathlib.Path(tmp.name);up=root/"up"/"bridge/src/util";up.mkdir(parents=True)
  prepared=root/"prepared";prepared.mkdir()
  names=("util_ipcchannel.h","util_atomiccircularqueue.h","util_blockingcircularqueue.h",
         "util_circularqueue.h","util_circularbuffer.h",
         "util_bridgecommand.cpp","util_bridgecommand.h")
  blobs={}
  for name in names:
   raw=(name+" pristine synthetic upstream").encode()
   (up/name).write_bytes(raw);(prepared/name).write_bytes(raw);blobs[name]=m.blob(raw)
  return root/"up",prepared,blobs
 def test_reference_not_a_build(self):
  upstream,compiled,blobs=self.fixture()
  with patch.dict(m.FILENAMES,blobs,clear=True):
   v=m.verify(upstream)
  self.assertEqual(v["source_status"],"UPSTREAM_REFERENCE_VERIFIED_ONLY")
  self.assertFalse(v["compiled_client32_and_host64_proven"])
  self.assertFalse(v["perf_fps_p99_eligible"])
 def test_all_seven_exact_not_runtime(self):
  u,p,h=self.fixture()
  with patch.dict(m.FILENAMES,h,clear=True):v=m.verify(u,p)
  self.assertEqual(v["source_status"],"ALL_SEVEN_COMPILED_FILES_BYTE_EXACT")
  self.assertFalse(v["game_correctness_proven"])
  self.assertFalse(v["ipc1_outperforms_v138_proven"])
 def test_compiled_one_byte_adapter_is_reported(self):
  u,p,h=self.fixture()
  with (p/"util_bridgecommand.h").open("ab") as f:f.write(b"\n")
  with patch.dict(m.FILENAMES,h,clear=True):v=m.verify(u,p)
  self.assertEqual(v["source_status"],"PREPARED_INPUT_DIFFERENCE_NEEDS_DECLARED_ADAPTER_REVIEW")
  self.assertEqual(sum(1 for e in v["entries"].values() if e["compiled_exact"] is False),1)
 def test_missing_compiled_input_refuses_exact(self):
  u,p,h=self.fixture();(p/"util_ipcchannel.h").unlink()
  with patch.dict(m.FILENAMES,h,clear=True):v=m.verify(u,p)
  self.assertFalse(v["all_compiled_blobs_exact"])
 def test_upstream_drift_refuses_even_if_compiled_exact(self):
  u,p,h=self.fixture();(u/"bridge/src/util/util_ipcchannel.h").write_bytes(b"fake")
  with patch.dict(m.FILENAMES,h,clear=True):v=m.verify(u,p)
  self.assertEqual(v["source_status"],"SOURCE_DRIFT_REFUSE")
 def test_missing_upstream_file(self):
  u,p,h=self.fixture();(u/"bridge/src/util/util_ipcchannel.h").unlink()
  with patch.dict(m.FILENAMES,h,clear=True):v=m.verify(u,p)
  self.assertFalse(v["all_upstream_blobs_exact"])
 def test_single_byte_hash_changes(self):
  self.assertNotEqual(m.blob(b"abc"),m.blob(b"abd"))
 def test_seven_fingerprints_belong_only_nvidia(self):
  self.assertEqual(len(m.FILENAMES),7)
  self.assertEqual(len(set(m.FILENAMES.values())),7)
  self.assertEqual(m.UPSTREAM_SHA,"9aa74f8dfad2188efbd0f717c64d9f8fa909787e")
if __name__=="__main__":unittest.main()

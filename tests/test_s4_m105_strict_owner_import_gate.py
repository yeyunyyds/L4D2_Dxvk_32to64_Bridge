# SPDX-License-Identifier: MIT
import importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_strict_owner_import_gate.py"
spec=importlib.util.spec_from_file_location("strictowner",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
BASE=b"""class OriginalD3D9S3Device {
 bool proveOldEpochDrained(uint32_t nextEpoch)noexcept {
  if(!binding_.quiescent())return false;
  if(verified_.reset(identity_,next)!=ldb_m102::Status::Ok)return false;
  retiredEpoch_=true;
  return true;
 }
};"""
S3=b"class VerifiedDeviceRegistry { Status resetAfterRetirement(); };"
class Gate(unittest.TestCase):
 def test_observed_m_generic_reset_is_blocker(self):
  self.assertTrue(any("generic reset" in x for x in m.inspect(BASE,S3)))
 def test_strict_owner_passes_source_gate(self):
  fixed=BASE.replace(b"verified_.reset(",b"verified_.resetAfterRetirement(")
  self.assertEqual(m.inspect(fixed,S3),[])
 def test_fake_global_symbol_not_accepted(self):
  bogus=BASE+b"\nvoid other(){verified_.resetAfterRetirement(identity_,next);}"
  self.assertTrue(m.inspect(bogus,S3))
 def test_missing_s3_api(self):
  fixed=BASE.replace(b"verified_.reset(",b"verified_.resetAfterRetirement(")
  self.assertTrue(any("S3 strict" in x for x in m.inspect(fixed,b"legacy")))
 def test_missing_method(self):
  self.assertIn("M original proveOldEpochDrained method absent",m.inspect(b"missing",S3))
 def test_missing_original_binding_check(self):
  fixed=BASE.replace(b"verified_.reset(",b"verified_.resetAfterRetirement(")
  fixed=fixed.replace(b"binding_.quiescent()",b"no_guard()")
  self.assertTrue(any("quiescence" in x for x in m.inspect(fixed,S3)))
 def test_missing_retired_commit(self):
  fixed=BASE.replace(b"verified_.reset(",b"verified_.resetAfterRetirement(")
  fixed=fixed.replace(b"retiredEpoch_=true",b"retiredEpoch_=false")
  self.assertTrue(any("commit retired" in x for x in m.inspect(fixed,S3)))
if __name__=="__main__":unittest.main()

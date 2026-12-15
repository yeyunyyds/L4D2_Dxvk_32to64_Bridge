# SPDX-License-Identifier: MIT
import importlib.util,pathlib,sys,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_poststage_semantic_gate.py"
sys.path.insert(0,str(p.parent))
spec=importlib.util.spec_from_file_location("s4post",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class S2Staged(unittest.TestCase):
 def test_original_host_case_exact(self):
  x="      case IDirect3DIndexBuffer9_Unlock:\n        code();\n      default:\n"
  self.assertEqual(m.host_case(x,"IDirect3DIndexBuffer9_Unlock"),
      "      case IDirect3DIndexBuffer9_Unlock:\n        code();\n")
 def test_duplicate_host_case_refused(self):
  x="      case X:\n a();\n      case X:\n b();\n      default:\n"
  with self.assertRaises(ValueError):m.host_case(x,"X")
 def test_unterminated_host_case_refused(self):
  with self.assertRaises(ValueError):m.host_case("      case X:\n", "X")
 def test_original_client_region_exact(self):
  x="PRE-START-body\nEND-post"
  self.assertEqual(m.region(x,"START","\nEND"),"START-body")
 def test_original_client_missing_end(self):
  with self.assertRaises(ValueError):m.region("START-body","START","\nEND")
 def test_original_client_ambiguous_start(self):
  with self.assertRaises(ValueError):m.region("START START","START",None)
 def test_zero_optimizations_not_a_perf_claim(self):
  self.assertEqual(m.digest("abc"),m.digest("abc"))
  self.assertNotEqual(m.digest("abc"),m.digest("abd"))
if __name__=="__main__":unittest.main()

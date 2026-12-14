# SPDX-License-Identifier: MIT
import importlib.util,pathlib,sys,tempfile,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_original_default_vs_lab_audit.py"
sys.path.insert(0,str(p.parent))
sp=importlib.util.spec_from_file_location("s4default",p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
HEADER='''static constexpr size_t kDefaultClientChannelMemSize = 96 << 20;
 clientChannelMemSize = bridge_util::Config::getOption<uint32_t>(
       "clientChannelMemSize", kDefaultClientChannelMemSize);
 commandTimeout = bridge_util::Config::getOption<uint32_t>("commandTimeout", 1'000);
 commandRetries = bridge_util::Config::getOption<uint32_t>("commandRetries", 300);
 useSharedHeap = bridge_util::Config::getOption<bool>("useSharedHeap", false);
'''
LAB='''lab=WORK/(("real-resource-stress-" if args.stress else "real-resource-")+str(1))
 if args.stress and not args.trace_host:
  raise ValueError("trace required")
 if args.stress:
  f.write("clientChannelMemSize = 1048576\\n")
  f.write("useSharedHeap = False\\n")
 f.write("sendCreateFunctionServerResponses = True\\n")
'''
def audit(header=HEADER,lab=LAB):
 with tempfile.TemporaryDirectory() as t:
  h=pathlib.Path(t)/"global_options.h";h.write_text(header,encoding="utf8")
  s=pathlib.Path(t)/"resource.py";s.write_text(lab,encoding="utf8")
  return m.audit(h,s)
class DefaultLab(unittest.TestCase):
 def test_verified_default_distinct_from_lab_not_runtime(self):
  x=audit()
  self.assertEqual(x["original_compiled_NVIDIA_options"]["original_client_channel_bytes"],96<<20)
  self.assertEqual(x["S2_lab_overrides"]["client_channel_bytes"],1<<20)
  self.assertFalse(x["game_default_no_reader_backpressure_passed"])
 def test_wrong_upstream_default_refused(self):
  with self.assertRaises(ValueError):audit(HEADER.replace("96 << 20","128 << 20"))
 def test_wrong_retry_default_refused(self):
  with self.assertRaises(ValueError):audit(HEADER.replace('"commandRetries", 300','"commandRetries", 30'))
 def test_missing_lab_ring_override_refused(self):
  with self.assertRaises(ValueError):audit(lab=LAB.replace("clientChannelMemSize = 1048576","clientChannelMemSize = 67108864"))
 def test_unfenced_lab_refused(self):
  with self.assertRaises(ValueError):audit(lab=LAB.replace("sendCreateFunctionServerResponses = True","sendCreateFunctionServerResponses = False"))
 def test_missing_test_only_host_refused(self):
  with self.assertRaises(ValueError):audit(lab=LAB.replace("if args.stress and not args.trace_host:","if False:"))
 def test_default_shared_heap_changed_refused(self):
  with self.assertRaises(ValueError):audit(HEADER.replace('"useSharedHeap", false','"useSharedHeap", true'))
if __name__=="__main__":unittest.main()

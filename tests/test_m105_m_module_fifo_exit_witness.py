#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import m105_m_stage_module_fifo_exit_witness as m

def fixture():
    return ('void processModuleCommandQueue(std::atomic<bool>* const pbSignalEnd) {\n'
      '  bool destroyReceived=false;\n'
      + m.WAIT + '\n'
      '    const Header rpcHeader = ModuleBridge::pop_front();\n'
      '    ModuleBridge::end_read_data();\n'
      '  }\n'
      '  // Check if we exited unexpectedly\n'
      + m.EXIT + '\n'
      '    Logger::debug("The module command processing loop was exited unexpectedly");\n'
      '  }\n'
      '}\n')

class Tests(unittest.TestCase):
 def test_source_shape(self):
  s=m.patch_module(fixture())
  self.assertEqual(s.count(m.MARK),1)
  self.assertIn('#else\n'+m.WAIT+'\n#endif',s)
  self.assertIn('signal_end=',s)
  self.assertIn('module_healthy=',s)
  self.assertEqual(s.count('    ModuleBridge::end_read_data();'),1)
 def test_no_overwrite(self):
  with self.assertRaises(ValueError):m.patch_module(m.patch_module(fixture()))
 def test_original_wait_required(self):
  with self.assertRaises(ValueError):m.patch_module(fixture().replace('Bridge_Any','Bridge_Response'))
 def test_original_gate_required(self):
  with self.assertRaises(ValueError):m.patch_module(fixture().replace(m.EXIT,'  if (false) {'))
 def test_original_finalizer_required(self):
  with self.assertRaises(ValueError):m.patch_module(fixture().replace('    ModuleBridge::end_read_data();',''))
if __name__=='__main__':unittest.main()

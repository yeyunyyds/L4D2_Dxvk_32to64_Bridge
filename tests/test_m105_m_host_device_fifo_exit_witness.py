#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import m105_m_stage_host_device_fifo_exit_witness as m
def fixture():
    return ('void ProcessDeviceCommandQueue() {\n'
       '  bool done = false;\n'
       +m.WAIT+'\n'
       '    const Header rpcHeader = DeviceBridge::pop_front();\n'
       +m.TERMINATE+'\n'
       '        break;\n'
       '      }\n'
       '  }\n'
       +m.END+'\n'
       '    Logger::debug("The device command processing loop was exited unexpectedly");\n'
       '  }\n'
       '}\n'
       'int main(){\n'
       '  std::atomic<bool> bSignalDone(false);\n'
       '  auto thread=std::thread([&](){\n'
       '    processModuleCommandQueue(&bSignalDone);\n'
       '  });\n'
       '  ProcessDeviceCommandQueue();\n'
       +m.STOP+'\n'
       '  thread.join();\n'
       '}\n')
class DeviceFirstExit(unittest.TestCase):
 def test_order_and_original_behavior_off(self):
  s=m.patch_host(fixture())
  self.assertEqual(s.count(m.MARK),1)
  self.assertIn('#else\n'+m.WAIT+'\n#endif',s)
  self.assertLess(s.index(m.MARK),s.index('  ProcessDeviceCommandQueue();'))
  self.assertLess(s.index('  ProcessDeviceCommandQueue();'),s.index(m.STOP))
  self.assertLess(s.index(m.STOP),s.index('M105_M_HOST_MODULE_STOP_AFTER_DEVICE'))
  self.assertIn('terminal_wait_result=',s)
  self.assertIn('explicit_terminate=',s)
  self.assertIn('before_module_stop=1 no_retry=1',s)
  self.assertIn('done?-1:static_cast<int>(m105DeviceLastWaitResult)',s)
 def test_no_duplicate(self):
  with self.assertRaises(ValueError):m.patch_host(m.patch_host(fixture()))
 def test_module_signal_required(self):
  with self.assertRaises(ValueError):m.patch_host(fixture().replace(m.STOP,'bSignalDone.store(false);'))
 def test_device_reader_required(self):
  with self.assertRaises(ValueError):m.patch_host(fixture().replace(m.WAIT,'while (true) {'))
 def test_terminate_required(self):
  with self.assertRaises(ValueError):m.patch_host(fixture().replace(m.TERMINATE,'case Bridge_Terminate:\n{\n        done = true;'))
 def test_end_notice_required(self):
  with self.assertRaises(ValueError):m.patch_host(fixture().replace(m.END,'if (true) {'))
 def test_does_not_modify_com_or_queue(self):
  s=m.patch_host(fixture())
  self.assertNotIn('DeviceBridge::push(',s)
  self.assertNotIn('->Release(',s)
  self.assertNotIn('Sleep(',s)
  self.assertEqual(s.count('  ProcessDeviceCommandQueue();'),1)
  self.assertEqual(s.count('  bSignalDone.store(true);'),1)
if __name__=='__main__':unittest.main()

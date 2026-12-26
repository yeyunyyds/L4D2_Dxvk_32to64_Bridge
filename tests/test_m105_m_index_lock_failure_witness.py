#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import m105_m_stage_index_lock_failure_witness as m

class IndexLockSourceContract(unittest.TestCase):
 def test_exact_real_original_patch_anchors(self):
  p=(Path(__file__).resolve().parents[1]/'patches/l4d2-bridge.patch').read_text(encoding='utf8')
  for a in ('#include "buffer_shadow.h"','SharedHeap::allocate(m_desc.Size)',
            'm_mappedShadow->acquire()', 'm_lockInfos.push({ offset, size',
            'diff --git a/bridge/src/client/d3d9_indexbuffer.cpp'):
   self.assertIn(a,p)
  self.assertNotIn('M105_M_CLIENT_INDEX_LOCK_FAIL',p)
 def test_branch_count_and_fail_only(self):
  s=m.patch_header(FAKE_HEADER)
  self.assertEqual(s.count('m105ReportIndexLockFailure("'),9)
  self.assertIn('stage=%s nth=%u hr=0x%08x',s)
  self.assertIn('if constexpr (!bIsVertexBuffer)',s)
  self.assertIn('if(n<8u)',s)
  self.assertIn('device_bridge_healthy=%u',s)
  self.assertNotIn('m105ReportIndexLockFailure("success"',s)
 def test_double_stage_failclosed(self):
  with self.assertRaises(ValueError):m.patch_header(m.patch_header(FAKE_HEADER))
 def test_fail_closed_on_missing_branch(self):
  with self.assertRaises(ValueError):m.patch_header(FAKE_HEADER.replace('m_mappedShadow->acquire()','synthetic-mapping()'))
 def test_wrapper_separately_labels_hresult(self):
  s=m.patch_source(FAKE_SOURCE)
  self.assertIn('M105_M_INDEX_LOCK_HRESULT hr=0x%08x',s)
  self.assertIn('DeviceBridge::healthy()',s)
  with self.assertRaises(ValueError):m.patch_source(s)

FAKE_HEADER=(
 '#include "buffer_shadow.h"\n#include <queue>\n'
 'class X {\n  static constexpr bool bIsVertexBuffer=false;\n'
 'private:\n  static bool getSharedHeapPolicy(int x) {return false;}\n'
 '  void lock(int offset,int size,int flags) {\n'
 '    if (ppbData == nullptr) {\n      // NV-DXVK start:\n    }\n'
 '    if (offset > m_desc.Size) {\n      m_dataTrace.lock\n    }\n'
 '    if (!DeviceBridge::healthy()) { return D3DERR_DEVICELOST; }\n'
 '      const auto nextBufId = SharedHeap::allocate(m_desc.Size);\n'
 '      if (nextBufId == SharedHeap::kInvalidId) {\n        std::stringstream ss;\n      }\n'
 '      if (!buffer) {\n        if (nextBufId != m_bufferId)\n      }\n'
 '        auto* view = m_mappedShadow->acquire();\n'
 '        if (!view) {\n          const auto error = GetLastError();\n        }\n'
 '        if (!blobAddr) { *ppbData = nullptr; return D3DERR_DEVICELOST; }\n'
 '        if (c.finish() != Result::Success) { *ppbData = nullptr; return D3DERR_DEVICELOST; }\n'
 '        m_lockInfos.push({ offset, size, *ppbData, flags, checkPtr });\n'
 '      } catch (const std::bad_alloc&) {\n        if (m_mappedShadow) {\n          m_mappedShadow->release();\n      }\n'
 '  }\n};\n'
)
FAKE_SOURCE=(
 '#include "api_wait_diagnostics.h"\n'
 'HRESULT Direct3DIndexBuffer9_LSS::Lock() {\n'
 '    if (!SUCCEEDED(hresult)) {\n      std::stringstream ss;\n'
 '      ss << "[Direct3DIndexBuffer9_LSS][Lock] Failed: {";\n'
 '    }\n}\n')
if __name__=='__main__':unittest.main()

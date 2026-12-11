# SPDX-License-Identifier: MIT
"""Verify exact two-buffer probe injection without real game sources."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_pscs_host_replay_probe import instrument

HEADER = '''
enum class Metric { Serialize, BlobReserve, BlobCommit, PayloadCopy, PayloadCopyHash, Count };
const char* names[] = { "data_serialize", "blob_reserve", "blob_commit", "payload_copy", "payload_copy_hash" };
'''
CASES = """case IDirect3DVertexBuffer9_Unlock:
{
        const auto resource = lookupHostHandle(gpD3DResources, pHandle);
        const auto pVertexBuffer = resource && resource->GetType() == D3DRTYPE_VERTEXBUFFER
          ? static_cast<IDirect3DVertexBuffer9*>(resource) : nullptr;
        const bool copied = l4d2_upload::copyBuffer(pbData, data, SizeToLock);
}
case IDirect3DIndexBuffer9_Unlock:
{
        const auto resource = lookupHostHandle(gpD3DResources, pHandle);
        const auto pIndexBuffer = resource && resource->GetType() == D3DRTYPE_INDEXBUFFER
          ? static_cast<IDirect3DIndexBuffer9*>(resource) : nullptr;
        const bool copied = l4d2_upload::copyBuffer(pbData, data, SizeToLock);
}
case IDirect3DIndexBuffer9_GetDesc:
{}
"""

class ProbeTests(unittest.TestCase):
    def test_two_buffer_sites_and_metric_pair(self):
        h, s = instrument(HEADER, CASES)
        self.assertIn("HostResourceLookup, HostBufferCopy, Count", h)
        self.assertIn('"host_resource_lookup", "host_buffer_copy"', h)
        self.assertEqual(s.count("Metric::HostResourceLookup"), 2)
        self.assertEqual(s.count("Metric::HostBufferCopy"), 2)
        self.assertEqual(s.count("l4d2_upload::copyBuffer("), 2)
        self.assertEqual(s.count("lookupHostHandle("), 2)
    def test_fail_closed_on_changed_backend_site(self):
        with self.assertRaises(ValueError):
            instrument(HEADER, CASES.replace("copyBuffer(", "changedCopy("))
    def test_fail_closed_on_changed_metric_layout(self):
        with self.assertRaises(ValueError):
            instrument(HEADER.replace("PayloadCopyHash, Count", "PayloadCopyHash, Something, Count"), CASES)

if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: MIT
"""Apply after LDB DXVK overlays. D3D9 x64 DXVK 2.6.1 only."""
from pathlib import Path
import sys

def once(src, before, after):
    if src.count(before) != 1:
        raise ValueError('DXVK Present seam changed: ' + before)
    return src.replace(before, after)

def stage(root):
    folder=Path(root)/'src/d3d9'
    cpp=folder/'d3d9_swapchain.cpp'
    exports=folder/'d3d9.def'
    src=cpp.read_text()
    defs=exports.read_text()
    src=once(src,'namespace dxvk {','''// Per-call state, scoped to the synchronous D3D9 entry point.
namespace {
  thread_local uint32_t hev2Outputs = 1;
}
extern "C" int32_t LdbHev2PresentBatchV2(uint32_t count, void* opaque,
                                         int32_t (*present)(void*)) {
  if (!present || !count || count > 4 || hev2Outputs != 1)
    return int32_t(0x80070057u);
  struct Restore { ~Restore() { hev2Outputs = 1; } } restore;
  hev2Outputs = count;
  return present(opaque);
}
namespace dxvk {''')
    src=once(src,'    // Retrieve the image and image view to present','''    // Single game frame, multiple WSI acquisitions. Never rotate the D3D
    // buffers between outputs. Preserve one latency-tracker boundary.
    const uint32_t repeats = m_latencyTracker ? 1u : hev2Outputs;
    hev2Outputs = 1;
    // Retrieve the image and image view to present''')
    src=once(src,'    // Presentation semaphores and WSI swap chain image','''    for (uint32_t output = 0; output < repeats; ++output) {
    // Presentation semaphores and WSI swap chain image''')
    src=once(src,'''      m_parent->FlushCsChunk();
    }

    if (m_latencyTracker)''','''      m_parent->FlushCsChunk();
    }
    if (status != VK_SUCCESS) break;
    if (output + 1 < repeats) SyncFrameLatency();
    }

    if (m_latencyTracker)''')
    if 'LdbHev2PresentBatchV2' in defs:
        raise ValueError('duplicate export')
    cpp.write_text(src)
    exports.write_text(defs.rstrip()+'\n  LdbHev2PresentBatchV2\n')

if __name__=='__main__':
    stage(sys.argv[1])

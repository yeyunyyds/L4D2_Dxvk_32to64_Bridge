# SPDX-License-Identifier: MIT
"""Observe the pinned DXVK submission queue without issuing GPU work."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def stage(root):
    src = Path(root) / 'src'
    for name in ('backend/hev2_submit.h','sdk/v2/ldb_submit.h'):
        f = ROOT / 'plugins' / name
        (src / 'dxvk' / f.name).write_bytes(f.read_bytes())
    def insert(path, key, new):
        p = src / path
        s = p.read_text()
        if s.count(key) != 1 or new in s:
            raise ValueError(path + ' unexpected queue stage: ' + key)
        p.write_text(s.replace(key, new))
    import hev2_links
    hev2_links.stage(src)
    h = 'dxvk/dxvk_queue.h'
    cpp = 'dxvk/dxvk_queue.cpp'
    insert(h, 'namespace dxvk {', '#include "hev2_submit.h"\nnamespace dxvk {')
    insert(h, 'struct DxvkSubmitEntry {', 'struct DxvkSubmitEntry {\n    hev2submit::Ticket hev2Ticket{};')
    key = '// Submit command buffer to device'
    insert(cpp, key, '''if (entry.submit.cmdList != nullptr && hev2submit::active.load(std::memory_order_acquire))
        entry.hev2Ticket = hev2submit::begin(m_device->vkd()->device(),entry.latency.frameId,&entry.submit.cmdList->hev2Draws);

      ''' + key)
    key = '      if (entry.status)\n        entry.status->result = entry.result;'
    insert(cpp, key, '''      if (entry.hev2Ticket.subscribers)
        hev2submit::report(entry.hev2Ticket,LDB_Q_RESULT,entry.result,entry.latency.frameId,
          entry.result == VK_SUCCESS ? entry.timelines.graphics : 0,
          entry.result == VK_SUCCESS ? entry.timelines.transfer : 0);

''' + key)
    key = '        if (status != VK_SUCCESS) {\n          m_lastError = status;'
    insert(cpp, key, '''        if (entry.hev2Ticket.subscribers)
          hev2submit::report(entry.hev2Ticket,LDB_Q_FINISH,status,entry.latency.frameId,
            entry.timelines.graphics,entry.timelines.transfer);

''' + key)
    p = src / 'd3d9/d3d9_device.cpp'
    p.write_text(p.read_text() + """
#include "../dxvk/hev2_submit.h"
extern "C" uint32_t LdbHev2WatchQueueV2(uint64_t o,void* d,uint64_t g) {
  return dxvk::hev2submit::watch(o,d,g);
}
extern "C" uint32_t LdbHev2ReadQueueV2(uint64_t o,void* d,LdbSubmitEvent* e,uint32_t n,uint32_t* c,uint64_t* m) {
  return dxvk::hev2submit::readEvents(o,d,e,n,c,m);
}
extern "C" uint32_t LdbHev2ReadDrawLinksV2(uint64_t o,void* d,LdbDrawLink* e,uint32_t n,uint32_t* c,uint64_t* m) {
  return dxvk::hev2submit::readLinks(o,d,e,n,c,m);
}
extern "C" uint32_t LdbHev2StopQueueV2(uint64_t o,void* d) {
  return dxvk::hev2submit::stop(o,d);
}
""")
    p = src / 'd3d9/d3d9.def'
    p.write_text(p.read_text().rstrip()+'\n  LdbHev2WatchQueueV2\n  LdbHev2ReadQueueV2\n  LdbHev2StopQueueV2\n  LdbHev2ReadDrawLinksV2\n')


if __name__ == '__main__':
    stage(sys.argv[1])

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Create isolated allocator variants from verified v1.3.7 pool source."""
import hashlib
import json
from pathlib import Path
import shutil
from extract_pscs_production_pool import main as extract, ROOT, OUT

def replace_once(text, old, new):
    if text.count(old)!=1:
        raise RuntimeError("unexpected production source seam: "+old[:100])
    return text.replace(old,new,1)

def main():
    extract()
    src=OUT/"ipc_full/upload_pool.h"
    original=src.read_text(encoding="utf-8")
    code=replace_once(original,'#include <vector>', '#include <vector>\n#include "free_spans.h"')
    code=replace_once(code,
        '  std::vector<uint16_t> m_owner; // producer-local page ownership; no reader writes',
        '  ldb_pscs::FreeSpans<Slots> m_free;\n  std::array<uint32_t, Slots> m_freeSlots{};\n  uint32_t m_freeCount = 0;')
    code=replace_once(code,'  uint32_t m_capacity, m_search = 0;', '  uint32_t m_capacity;')
    code=replace_once(code,
        '''      for (uint32_t p = l.offset / PageBytes; p < l.offset / PageBytes + l.pages; ++p) {
        m_owner[p] = 0;
      }
      l.state.store(0, std::memory_order_relaxed);''',
        '''      m_free.put(l.offset / PageBytes, l.pages);
      l.state.store(0, std::memory_order_relaxed);
      if (m_freeCount >= Slots) throw std::logic_error("free slot overflow");
      m_freeSlots[m_freeCount++] = slot;''')
    start=code.index('  bool spanFree(')
    end=code.index('\npublic:',start)
    code=code[:start]+code[end:]
    code=replace_once(code,'      m_owner.resize(m_capacity / PageBytes);',
        '''      m_free.init(m_capacity / PageBytes);
      m_inflight.reserve(Slots);
      for (uint32_t i = 0; i < Slots; ++i) m_freeSlots[m_freeCount++] = Slots - 1 - i;''')
    start=code.index('    reap();',code.index('  bool allocate('))
    end=code.index('    ++l.generation;',start)
    code=code[:start]+'''    const uint32_t pages = (bytes + PageBytes - 1) / PageBytes;
    uint32_t first = 0;
    // Reclaim in batches only when credits/spans are exhausted. No full
    // in-flight scan or per-page ownership writes on the uncontended path.
    if (!m_freeCount || !m_free.take(pages, first)) {
      reap();
      if (!m_freeCount || !m_free.take(pages, first)) return false;
    }
    const uint32_t slot = m_freeSlots[--m_freeCount];
    auto &l = m_leases[slot];
    if (l.state.load(std::memory_order_relaxed) != 0 || l.generation == UINT32_MAX) {
      m_free.put(first, pages);
      m_freeSlots[m_freeCount++] = slot;
      throw std::runtime_error("upload slot identity exhausted");
    }
'''+code[end:]
    code=replace_once(code,
        '''    for (uint32_t p = first; p < first + pages; ++p) {
      m_owner[p] = static_cast<uint16_t>(slot + 1);
    }
    l.state.store(1, std::memory_order_relaxed);
    m_search = (slot + 1) % Slots;''',
        '''    l.state.store(1, std::memory_order_relaxed);''')
    code=replace_once(code,
        '''    reap();
    if (spanFree(l.offset / PageBytes, pages, d.slot + 1)) {
      for (uint32_t p = l.offset / PageBytes + l.pages; p < l.offset / PageBytes + pages; ++p) {
        m_owner[p] = static_cast<uint16_t>(d.slot + 1);
      }
      l.pages = pages;
      return true;
    }''',
        '''    const auto tail = l.offset / PageBytes + l.pages;
    const auto extra = pages - l.pages;
    if (!m_free.extend(tail, extra)) {
      reap();
      if (m_free.extend(tail, extra)) {
        l.pages = pages;
        return true;
      }
    } else {
      l.pages = pages;
      return true;
    }''')
    code=replace_once(code,
        '''    for (uint32_t p = l.offset / PageBytes; p < l.offset / PageBytes + l.pages; ++p) {
      m_owner[p] = 0;
    }
    l.state.store(0, std::memory_order_relaxed);''',
        '''    m_free.put(l.offset / PageBytes, l.pages);
    l.state.store(0, std::memory_order_relaxed);
    if (m_freeCount >= Slots) throw std::logic_error("free slot overflow");
    m_freeSlots[m_freeCount++] = d.slot;''')
    if 'm_owner' in code or 'm_search' in code:raise RuntimeError("unreplaced bookkeeping")
    # Variant identity differs even though the shared structure has the same layout.
    code=replace_once(code,'version = 4, capacity = 0','version = 5, capacity = 0')
    code=replace_once(code,'m_header.version != 4','m_header.version != 5')
    target=OUT.parent/"span-include"
    shutil.copytree(OUT,target,dirs_exist_ok=True)
    (target/"ipc_full/upload_pool.h").write_text(code,encoding="utf-8")
    helper=ROOT/"experiments/ipc-3.0/free_spans.h"
    shutil.copy2(helper,target/"ipc_full/free_spans.h")
    # Isolate command-channel identity as well.
    stamp=target/"ipc_v2/ipc_v2_build.h"
    stamp.write_text(stamp.read_text().replace('0x6ccf1e23u','0x6ccf1e24u'),encoding="utf-8")
    manifest={p.relative_to(target).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(target.rglob("*.h"))}
    (OUT.parent/"span-source-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
if __name__=="__main__":main()

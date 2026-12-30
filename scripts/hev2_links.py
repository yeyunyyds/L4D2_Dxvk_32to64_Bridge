# SPDX-License-Identifier: MIT
"""Carry subscribed D3D9 operations into the exact list recording the draw."""
from pathlib import Path


def stage(src):
    def patch(file, key, value):
        unit = src / 'dxvk' / ('dxvk_' + file)
        s = unit.read_text()
        if s.count(key) != 1:
            raise ValueError(key)
        unit.write_text(s.replace(key,value))

    patch('cmdlist.h', '#include <limits>', '#include <limits>\n#include "hev2_submit.h"')
    key = '  class DxvkCommandList : public RcObject {'
    patch('cmdlist.h',key,key+'\n  public:\n    hev2submit::DrawLog hev2Draws;\n  private:')
    key = '  void DxvkCommandList::reset() {'
    patch('cmdlist.cpp',key,key+'\n    hev2Draws.reset();')
    for suffix in ('','Indexed'):
        kind = 'VkDraw' + suffix + 'IndirectCommand'
        key = 'const ' + kind + '* draws);'
        patch('context.h',key,key[:-2]+', uint64_t operation = 0);')
        key = 'const ' + kind + '* draws) {'
        patch('context.cpp',key,key[:-3]+', uint64_t operation) {')
        key = 'drawGeneric<'+('true' if suffix else 'false')+'>(count, draws);'
        patch('context.cpp',key,key[:-2]+', operation);')
    key = '    void drawGeneric(\n            uint32_t              count,\n      const T*                    draws);'
    patch('context.h',key,key[:-2]+', uint64_t operation);')
    key = '  void DxvkContext::drawGeneric(\n          uint32_t                  count,\n    const T*                        draws) {'
    patch('context.cpp',key,key[:-3]+', uint64_t operation) {')
    key = '        m_cmd->addStatCtr(DxvkStatCounter::CmdDrawCalls, 1u);\n      } else if (unlikely(needsDrawBarriers()))'
    patch('context.cpp',key,'''        if (unlikely(operation != 0))
          m_cmd->hev2Draws.record(operation);
''' + key)

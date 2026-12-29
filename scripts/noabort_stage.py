# SPDX-License-Identifier: MIT
from pathlib import Path
import sys
from shutil import copyfile

root = Path(sys.argv[1]) / 'util'
copyfile(Path(__file__).with_name('noabort_trace.h'), root/'noabort_trace.h')

def patch(file, old, new):
    p = root/file
    text = p.read_text(encoding='utf8')
    if text.count(old) != 1:
        raise ValueError(old)
    p.write_text(text.replace(old, new), encoding='utf8')

patch('exception_diagnostics.cpp', '#include "exception_diagnostics.h"',
      '#include "exception_diagnostics.h"\n#include "noabort_trace.h"')
patch('exception_diagnostics.cpp', '  append("process_path=', '  noabort::dump(append);\n  append("process_path=')
patch('util_bridgecommand.h', 'lease.template grant<Raw>(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed);',
      '''{
              lease.template grant<Raw>(calls->kind==ldb_m101_callsite::CallKind::DrawIndexed);
              if constexpr(Raw) lease.snapshot(uint32_t(s_cmdUID),s.header.blockSequence,s.count(),s.header.payloadBytes);
            }''')
patch('util_bridgecommand.h', '      return append126(id,uid,emit);',
      '''#ifdef LDB_NOABORT_C
      LdbLease120::Probe observation(*span);
#endif
      return append126(id,uid,emit);''')
patch('m115_gate.h','    normal.unlock();','''#ifdef LDB_NOABORT_C
    lease120.leaveNormal();
#endif
    normal.unlock();''')

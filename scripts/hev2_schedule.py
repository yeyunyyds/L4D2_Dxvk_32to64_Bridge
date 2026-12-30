# SPDX-License-Identifier: MIT
from m105_stage_resource_capacity import swap

def patch_wait(s):
    key='    Header header = getReaderChannel().commands->peek(result, peekTimeoutMS, pbEarlyOutSignal);'
    return '''#if defined(_WIN64) && !defined(REMIX_BRIDGE_CLIENT)
#include "hev2_schedule.h"
#endif
''' + swap(s,key,'''#if defined(_WIN64) && !defined(REMIX_BRIDGE_CLIENT)
    Header header = ldb_host::idle.callback && command==Commands::Bridge_Any && !pbEarlyOutSignal
      ? ldb_host::idlePeek(peekTimeoutMS,
          [&](uint32_t ms) {return getReaderChannel().commands->peek(result,ms,pbEarlyOutSignal);},
          [](){return GetTickCount64();},
          [&](){return result==Result::Timeout && gbBridgeRunning.load(std::memory_order_acquire);})
      : getReaderChannel().commands->peek(result, peekTimeoutMS, pbEarlyOutSignal);
#else
'''+key+'''
#endif''')

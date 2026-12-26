#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only one-shot original C53 Host Device FIFO exit witness.

Original callsite is the single true DeviceBridge reader. Its return precedes
bSignalDone, which normally ends the original Host Module reader. Default OFF.
"""
import argparse,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'.deps/dxvk-remix/bridge/src/server/main.cpp'
OUT=ROOT/'work/m105-host-device-fifo-exit.json'
FLAG='LDB_M105_DEVICE_QUEUE_EXIT_REASON_LAB'
GUARD='#if defined('+FLAG+') && '+FLAG
MARK='M105_M_HOST_DEVICE_FIFO_EXIT_WITNESS'
WAIT='  while (!done && DeviceBridge::waitForCommand() == Result::Success) {'
TERMINATE='      case Bridge_Terminate:\n      {\n        done = true;'
END='  if (!done && gbBridgeRunning) {'
STOP='  bSignalDone.store(true);'

def one(s,old,new):
    if s.count(old)!=1:
        raise ValueError('original real Host Device queue anchor drift: '+old[:85]+' n='+str(s.count(old)))
    return s.replace(old,new,1)

def patch_host(s):
    if MARK in s or 'm105DeviceLastWaitResult' in s:
        raise ValueError('Device FIFO exit source already staged')
    # The actual one-reader source must retain all physical source-order anchors.
    for anchor in (WAIT,TERMINATE,END,STOP,'  ProcessDeviceCommandQueue();',
                   '    processModuleCommandQueue(&bSignalDone);'):
        if s.count(anchor)!=1:
            raise ValueError('real Device vs Module reader source drift: '+anchor[:85])
    s=one(s,WAIT,
       GUARD+'\n'
       '  bridge_util::Result m105DeviceLastWaitResult=bridge_util::Result::Success;\n'
       '  bool m105DeviceSawTerminate=false;\n'
       '  while (!done && (m105DeviceLastWaitResult=DeviceBridge::waitForCommand())==Result::Success) {\n'
       '#else\n'+WAIT+'\n#endif')
    s=one(s,TERMINATE,
       '      case Bridge_Terminate:\n      {\n'
       '      '+GUARD+'\n'
       '        m105DeviceSawTerminate=true;\n'
       '      #endif\n'
       '        done = true;')
    diagnostic=(
       GUARD+'\n'
       '  // This log is BEFORE the normal bSignalDone Module stop; no retry.\n'
       '  Logger::info("'+MARK+' done="+std::to_string(uint32_t(done))+\n'
       '    " explicit_terminate="+std::to_string(uint32_t(m105DeviceSawTerminate))+\n'
       '    " terminal_wait_result="+std::to_string(done?-1:static_cast<int>(m105DeviceLastWaitResult))+\n'
       '    " bridge_running="+std::to_string(uint32_t(gbBridgeRunning.load()))+\n'
       '    " device_healthy="+std::to_string(uint32_t(DeviceBridge::healthy()))+\n'
       '    " before_module_stop=1 no_retry=1");\n'
       '#endif\n')
    s=one(s,END,diagnostic+END)
    # Dispatch/source ordering: the Device reader has returned when we
    # instruct the Module reader to stop. No change to bSignalDone semantics.
    s=one(s,STOP,STOP+'\n'+GUARD+'\n'
      '  Logger::info("M105_M_HOST_MODULE_STOP_AFTER_DEVICE signal="+\n'
      '    std::to_string(uint32_t(bSignalDone.load(std::memory_order_relaxed)))+\n'
      '    " device_loop_returned=1 module_join_not_yet_done=1");\n'
      '#endif')
    if (s.count(MARK)!=1 or s.count('M105_M_HOST_MODULE_STOP_AFTER_DEVICE')!=1 or
        s.count(WAIT)!=1 or s.count('DeviceBridge::waitForCommand())==Result::Success')!=1):
        raise ValueError('wrong DeviceQueue/ModuleQueue original source count')
    return s

def patch_ledger(source):
    """Scan once on an already rejected resource event, never on Draw."""
    anchor='  bool faulted()const noexcept{return faulted_;}'
    if 'm105StopInventory' in source:
        raise ValueError('duplicate inventory')
    # Instrument only failing returns. Keep the original predicates and side effects.
    start=source.index('  bool created(')
    end=source.index('  bool current(',start)
    block=source[start:end]
    reasons=iter(['create-input','create-slot','register','create-reply',
                  'retire-input','retire-slot','retire','retire-reply'])
    if block.count('return false;') != 8:
        raise ValueError('unexpected Ledger rejection paths')
    def reject(_):
        reason=next(reasons)
        if reason=='create-slot':
            expr='(!s ? "no-slot" : s->active ? "duplicate-live" : s->poisoned ? "poisoned" : "generation-limit")'
        else:
            expr='"'+reason+'"'
        return ('\n'+GUARD+'\n      return m105Rejected('+expr+');\n#else\n      return false;\n#endif\n')
    source=source[:start]+re.sub('return false;',reject,block)+source[end:]
    return one(source,anchor,anchor+'\n'+GUARD+"""
  static const char*& m105LastRejection() noexcept {
    static thread_local const char* reason="none";
    return reason;
  }
  static bool m105Rejected(const char* reason) noexcept {
    m105LastRejection()=reason;
    return false;
  }
  void m105StopInventory(uint32_t& live,uint32_t& poisoned,uint32_t& capacity) const noexcept {
    capacity=static_cast<uint32_t>(N);
    for(const auto& entry:slots_) {
      if(entry.active) ++live;
      if(entry.poisoned) ++poisoned;
    }
  }
#endif""")

def patch_stop_sites(source):
    """Tag actual done assignments in the single Device loop, including early break."""
    start=source.index(WAIT)
    end=source.index(END,start)
    body=source[start:end]
    sites=[]
    def replace(match):
        before=body[:match.start()]
        if before.endswith('case Bridge_Terminate:\n      {\n        '):
            return match[0]
        prev=before.rsplit('case ',1)[-1]
        case=prev.split(':',1)[0].strip()
        if not re.fullmatch(r'[A-Za-z0-9_]+',case):
            case='dispatch'
        tail=prev[-430:]
        resource=False
        reason='other'
        for needle,label in [('OriginalLifetimeResult::StopNoReplay','lifetime'),
                             ('observeOriginalControlHint(', 'hint'),
                             ('originalResetMustStop(', 'reset'),
                             ('consumeOriginalHeadWithLoanFence(', 'typed-head'),
                             ('M105_M_NEXT_HOST_COMMIT_TERMINAL', 'commit')]:
            if needle in tail:
                reason=label
                resource=label in ('lifetime','hint')
                break
        if reason=='commit': case='next_offer'
        line=source.count('\n',0,start+match.start())+1
        sites.append(dict(line=line,case=case,reason=reason))
        label=f'M105_M_DEVICE_INTERNAL_STOP site={line} op={case} reason={reason}'
        if resource:
            msg="""uint32_t m105Live=0,m105Poison=0,m105Capacity=0;
          const char* m105Rejection="unavailable";
          auto* m105Endpoint=ldb_m105_host_runtime::active().load(std::memory_order_acquire);
          if(m105Endpoint && m105Endpoint->lifecycle) {
            m105Rejection=m105Endpoint->lifecycle->m105LastRejection();
            m105Endpoint->lifecycle->m105StopInventory(m105Live,m105Poison,m105Capacity);
          }
          Logger::info("@LABEL@ uid="+std::to_string(uint32_t(currentUID))+
            " live="+std::to_string(m105Live)+" capacity="+std::to_string(m105Capacity)+
            " poisoned="+std::to_string(m105Poison)+" last_rejection="+m105Rejection);"""
        else:
            msg='Logger::info("@LABEL@");'
        return ('{ '+match[0]+'\n'+GUARD+'\n        try { '+msg.replace('@LABEL@',label)+
                ' } catch (...) {}\n#endif\n        }')
    body=re.sub(r'(?m)(?<![\w.])done\s*=\s*true;',replace,body)
    if sum(x['reason']=='lifetime' for x in sites)!=6 or sum(x['reason']=='hint' for x in sites)!=6:
        raise ValueError('original resource stop set changed: '+repr(sites))
    return source[:start]+body+source[end:],sites

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--source',type=Path,default=SRC)
    a.add_argument('--receipt',type=Path,default=OUT)
    v=a.parse_args()
    before=v.source.read_bytes().replace(b'\r\n',b'\n')
    ledger=v.source.parent.parent/'util/ipc_full/m105_host_source_lifecycle_receipts.h'
    original=ledger.read_bytes().replace(b'\r\n',b'\n')
    patched=patch_ledger(original.decode('utf8')).encode('utf8')
    staged,sites=patch_stop_sites(before.decode('utf8'))
    after=patch_host(staged).encode('utf8')
    from m105_stage_resource_capacity import stage,CAPACITY
    ledger.write_bytes(patched)
    indexed=stage(ledger.parent)
    patched=ledger.read_bytes()
    v.source.write_bytes(after)
    from m105_stage_draw_path import stage as stage_draw
    draw_sources=stage_draw(v.source.parent.parent)
    after=v.source.read_bytes()
    v.receipt.parent.mkdir(parents=True,exist_ok=True)
    sha=lambda b:hashlib.sha256(b).hexdigest()
    v.receipt.write_text(json.dumps({
      'schema':'ldb.m105.original-host64-device-to-module-stop-v1',
      'default_off':True,'source_sha256_before':sha(before),
      'source_sha256_after':sha(after),'game_executed':False,
      'draw_sources':draw_sources,'resource_capacity':CAPACITY,'indexed_headers':indexed,
      'stop_sites':sites,'ledger_before':sha(original),'ledger_after':sha(patched),
      'additional_host_commands':0,'device_wait_calls_added':0,
      'module_signal_order_unchanged':True,'root_cause_proven':False
    },indent=2,sort_keys=True)+'\n')
    print('M105_HOST_DEVICE_FIFO_EXIT_SOURCE_STAGED default_off=1 original_reader=1')
if __name__=='__main__':main()

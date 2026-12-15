#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only one-shot original C53 Host Device FIFO exit witness.

Original callsite is the single true DeviceBridge reader. Its return precedes
bSignalDone, which normally ends the original Host Module reader. Default OFF.
"""
import argparse,hashlib,json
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

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--source',type=Path,default=SRC)
    a.add_argument('--receipt',type=Path,default=OUT)
    v=a.parse_args()
    before=v.source.read_bytes().replace(b'\r\n',b'\n')
    after=patch_host(before.decode('utf8')).encode('utf8')
    v.source.write_bytes(after)
    v.receipt.parent.mkdir(parents=True,exist_ok=True)
    sha=lambda b:hashlib.sha256(b).hexdigest()
    v.receipt.write_text(json.dumps({
      'schema':'ldb.m105.original-host64-device-to-module-stop-v1',
      'default_off':True,'source_sha256_before':sha(before),
      'source_sha256_after':sha(after),'game_executed':False,
      'additional_host_commands':0,'device_wait_calls_added':0,
      'module_signal_order_unchanged':True,'root_cause_proven':False
    },indent=2,sort_keys=True)+'\n')
    print('M105_HOST_DEVICE_FIFO_EXIT_SOURCE_STAGED default_off=1 original_reader=1')
if __name__=='__main__':main()

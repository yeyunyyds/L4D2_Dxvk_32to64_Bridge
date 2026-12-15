#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Default-off original Module FIFO exit-cause witness on pinned LDB source."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / '.deps/dxvk-remix/bridge/src/server/module_processing.cpp'
MARK = 'M105_M_ORIGINAL_HOST_MODULE_FIFO_EXIT_WITNESS'
FLAG = 'LDB_M105_MODULE_QUEUE_EXIT_REASON_LAB'
GUARD = '#if defined(' + FLAG + ') && ' + FLAG
WAIT = ('  while (RESULT_SUCCESS(ModuleBridge::waitForCommand(\n'
        '    Commands::Bridge_Any, 0, pbSignalEnd))) {')
EXIT = '  if (!destroyReceived && gbBridgeRunning) {'

def one(text, old, new):
    if text.count(old) != 1:
        raise ValueError('pinned original Module FIFO source drift: ' + old[:75])
    return text.replace(old, new, 1)

def patch_module(source):
    if MARK in source or 'm105ModuleWaitResult' in source:
        raise ValueError('Module FIFO exit witness already staged')
    if source.count(WAIT) != 1 or source.count(EXIT) != 1:
        raise ValueError('original wait loop or unexpected-exit gate changed')
    if source.count('    ModuleBridge::end_read_data();') != 1:
        raise ValueError('actual original LDB Module FIFO finalizer absent')
    original_wait = (
        GUARD + '\n'
        '  // Same original Module FIFO wait; capture only its terminal result.\n'
        '  decltype(ModuleBridge::waitForCommand(Commands::Bridge_Any,0,pbSignalEnd))\n'
        '      m105ModuleWaitResult{};\n'
        '  while (RESULT_SUCCESS((m105ModuleWaitResult=ModuleBridge::waitForCommand(\n'
        '    Commands::Bridge_Any, 0, pbSignalEnd)))) {\n'
        '#else\n' + WAIT + '\n#endif')
    source = one(source, WAIT, original_wait)
    extra = (
        GUARD + '\n'
        '  if (!destroyReceived && gbBridgeRunning) {\n'
        '    Logger::info("'+MARK+' wait_result="+\n'
        '      std::to_string(static_cast<int>(m105ModuleWaitResult))+\n'
        '      " signal_end="+std::to_string(uint32_t(pbSignalEnd &&\n'
        '        pbSignalEnd->load(std::memory_order_relaxed)))+\n'
        '      " module_healthy="+std::to_string(uint32_t(ModuleBridge::healthy()))+\n'
        '      " destroy_received=0 bridge_running=1 no_retry=1");\n'
        '  }\n'
        '#endif\n')
    source = one(source, EXIT, extra + EXIT)
    if source.count(MARK) != 1 or source.count(WAIT) != 1:
        raise ValueError('Module exit instrumentation malformed')
    return source

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,default=DEFAULT)
    parser.add_argument('--receipt',type=Path,default=ROOT/'work/m105-module-fifo-exit-witness.json')
    a=parser.parse_args()
    raw=a.source.read_bytes().replace(b'\r\n',b'\n')
    updated=patch_module(raw.decode('utf-8')).encode('utf-8')
    a.source.write_bytes(updated)
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    a.receipt.write_text(json.dumps({
        'schema':'ldb.m105.original-host-module-fifo-terminal-wait-readonly-v1',
        'macro':FLAG,'default_off':True,'queue_retry':False,'new_ipc':0,
        'game_executed':False,'crash_cause_proven':False,
        'source_sha256_before':hashlib.sha256(raw).hexdigest(),
        'source_sha256_after':hashlib.sha256(updated).hexdigest()
    },indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print('M105_ORIGINAL_MODULE_FIFO_EXIT_WITNESS_STAGED default_off=1 game=0')
if __name__=='__main__':main()

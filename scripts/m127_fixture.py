# SPDX-License-Identifier: MIT
"""Prepare an independent x86 consumer of the M126 rendering fixture."""
from pathlib import Path
import m106_stage as m
from m127_x86 import local_abi
from m105_stage_resource_capacity import swap

def prepare(root):
    src=root/'experiments/ipc-3.0/direct-span'
    for file,fn in [('m100_contract.h',m.wire),('m105_dxvk_uid_v2.h',m.fingerprint),('m101_direct_writer.h',m.writer)]:
        p=src/file
        p.write_bytes(fn(p.read_text(encoding='utf8')).encode())
    local_abi(src,probe=True)
    for p in src.glob('m10*.h'):
        s=p.read_text(encoding='utf8')
        if '#if !defined(_WIN64)' in s:
            p.write_bytes(s.replace('#if !defined(_WIN64)','#if !defined(_M_IX86)').encode())
    p=root/'tests/ipc-3.0/direct-span/m105_m102_m103_real_dxvk.cpp'
    s=swap(p.read_text(encoding='utf8'),'#include "m105_dxvk_uid_v2.h"',
           '#include "m105_dxvk_uid_v2.h"\n#include "m101_direct_writer.h"')
    a='    require(colored>500,"M103 baseline no real textured triangle");'
    s=swap(s,a,a+'\n'+m.inc('pixel'))
    s=s.replace('int wmain(',r"""
LONG WINAPI diagnose127(EXCEPTION_POINTERS* e){
  auto pc=e->ExceptionRecord->ExceptionAddress;
  HMODULE base=nullptr;char name[MAX_PATH]={};
  GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
      reinterpret_cast<LPCSTR>(pc),&base);
  GetModuleFileNameA(base,name,MAX_PATH);
  printf("M127 fault %lx %s offset %lx\n",e->ExceptionRecord->ExceptionCode,name,
      (unsigned long)pc-(unsigned long)base);
  return EXCEPTION_EXECUTE_HANDLER;
}
int wmain(""").replace('  try{\n    require(argc','  SetUnhandledExceptionFilter(diagnose127);\n  try{\n    require(argc')
    s=s.replace('    run(module,readGolden(argv[2]));', '    puts("M127 run");run(module,readGolden(argv[2]));').replace('    api.p=factory', '    puts("M127 factory");api.p=factory').replace('    checked(api->CreateDevice','    puts("M127 device");checked(api->CreateDevice')
    s=s.replace('  }catch(const std::exception& e){', '  }catch(const dxvk::DxvkError& e){puts(e.message().c_str());return 5;}catch(const std::exception& e){')
    s='#include "util_error.h"\n'+s
    a='    require(direct==original,"M103 direct output vs ordinary full pixel mismatch");'
    p.write_bytes(swap(s,a,a+"""
    using Read=void(__cdecl*)(unsigned long long*,unsigned long long*);
    auto counters=reinterpret_cast<Read>(GetProcAddress(module,"LdbM107ReadThreadCounters"));
    require(counters!=nullptr,"missing M107 counters");
    unsigned long long records=0,publicCalls=0;
    counters(&records,&publicCalls);
    require(records>=11 && publicCalls==0,"M107 public replay or missing native records");
    std::printf("M127_NATIVE_PIXEL_PASS records=%llu public_calls=%llu\\n",records,publicCalls);
""").encode())

if __name__=='__main__':prepare(Path.cwd())

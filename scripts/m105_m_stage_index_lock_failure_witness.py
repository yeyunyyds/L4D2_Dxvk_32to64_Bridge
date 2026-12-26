#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only, bounded actual original x86 IndexBuffer Lock failure witness.

Stage AFTER LDB's pinned bridge patch, BEFORE compiling the source-matched
original x86 client. Does not change Lock's HRESULT/pointer/queue semantics.
"""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT/'.deps/dxvk-remix/bridge/src/client/lockable_buffer.h'
SOURCE=ROOT/'.deps/dxvk-remix/bridge/src/client/d3d9_indexbuffer.cpp'
OUT=ROOT/'work/m105-index-lock-failure-witness.json'
FLAG='LDB_M105_INDEX_LOCK_FAILURE_LAB'
MARK='M105_M_CLIENT_INDEX_LOCK_FAIL'
GUARD='#if defined('+FLAG+') && '+FLAG
def one(s,old,new):
    if s.count(old)!=1:raise ValueError('original x86 Lock source drift: '+old[:105]+' n='+str(s.count(old)))
    return s.replace(old,new,1)

def trace(stage,hr,indent='    '):
    return (indent+GUARD+'\n'+indent+'m105ReportIndexLockFailure("'+stage+'",offset,size,flags,'+hr+');\n'
            +indent+'#endif\n')

def patch_header(s):
    if MARK in s or 'm105ReportIndexLockFailure' in s:raise ValueError('duplicate IndexLock witness')
    for v in ('#include "buffer_shadow.h"','m_mappedShadow->acquire()',
              'SharedHeap::allocate(m_desc.Size)','m_lockInfos.push({ offset, size',
              'if (!DeviceBridge::healthy()) { return D3DERR_DEVICELOST; }'):
        if v not in s:raise ValueError('original LDB buffer implementation changed: '+v)
    s=one(s,'#include <queue>','#include <queue>\n'+GUARD+'\n#include <atomic>\n#endif')
    helper=(GUARD+'\n'
      '  // A FIRST-FAILURE classification. Never change lock return, pointer or FIFO.\n'
      '  void m105ReportIndexLockFailure(const char* stage,UINT offset,UINT size,\n'
      '                                 DWORD flags,HRESULT result) const {\n'
      '    if constexpr (!bIsVertexBuffer) {\n'
      '      static std::atomic<uint32_t> shown{0};\n'
      '      const uint32_t n=shown.fetch_add(1,std::memory_order_relaxed);\n'
      '      if(n<8u)\n'
      '        Logger::err(format_string("'+MARK+' stage=%s nth=%u hr=0x%08x"\n'
      '          " offset=%u size=%u buffer_bytes=%u usage=0x%08x flags=0x%08x"\n'
      '          " shared_heap=%u mapped_shadow=%u device_bridge_healthy=%u",\n'
      '          stage,n,static_cast<unsigned>(result),offset,size,m_desc.Size,\n'
      '          static_cast<unsigned>(m_desc.Usage),static_cast<unsigned>(flags),\n'
      '          static_cast<unsigned>(m_bUseSharedHeap),\n'
      '          static_cast<unsigned>(bool(m_mappedShadow)),\n'
      '          static_cast<unsigned>(DeviceBridge::healthy())));\n'
      '    }\n'
      '  }\n'
      '#endif\n')
    s=one(s,'private:\n  static bool getSharedHeapPolicy(', 'private:\n'+helper+'  static bool getSharedHeapPolicy(')
    s=one(s,'    if (ppbData == nullptr) {\n      // NV-DXVK start:',
          '    if (ppbData == nullptr) {\n'+trace('null-output','D3DERR_INVALIDCALL')+'      // NV-DXVK start:')
    s=one(s,'    if (offset > m_desc.Size) {\n      m_dataTrace.lock',
          '    if (offset > m_desc.Size) {\n'+trace('offset-out-of-bounds','D3DERR_INVALIDCALL')+'      m_dataTrace.lock')
    s=one(s,'    if (!DeviceBridge::healthy()) { return D3DERR_DEVICELOST; }',
          '    if (!DeviceBridge::healthy()) {\n'+trace('device-bridge-unhealthy','D3DERR_DEVICELOST')+'      return D3DERR_DEVICELOST;\n    }')
    s=one(s,'      if (nextBufId == SharedHeap::kInvalidId) {\n        std::stringstream ss;',
          '      if (nextBufId == SharedHeap::kInvalidId) {\n'+trace('sharedheap-allocation','E_FAIL','        ')+'        std::stringstream ss;')
    s=one(s,'      if (!buffer) {\n        if (nextBufId != m_bufferId)',
          '      if (!buffer) {\n'+trace('sharedheap-buffer-mapping','E_FAIL','        ')+'        if (nextBufId != m_bufferId)')
    s=one(s,'        if (!view) {\n          const auto error = GetLastError();',
          '        if (!view) {\n'+trace('section-map-view','E_OUTOFMEMORY','          ')+'          const auto error = GetLastError();')
    s=one(s,'        if (!blobAddr) { *ppbData = nullptr; return D3DERR_DEVICELOST; }',
          '        if (!blobAddr) {\n'+trace('reserved-blob-null','D3DERR_DEVICELOST','          ')+'          *ppbData = nullptr; return D3DERR_DEVICELOST;\n        }')
    s=one(s,'        if (c.finish() != Result::Success) { *ppbData = nullptr; return D3DERR_DEVICELOST; }',
          '        if (c.finish() != Result::Success) {\n'+trace('reserved-lock-commit','D3DERR_DEVICELOST','          ')+'          *ppbData = nullptr; return D3DERR_DEVICELOST;\n        }')
    s=one(s,'      } catch (const std::bad_alloc&) {\n        if (m_mappedShadow) {\n          m_mappedShadow->release();',
          '      } catch (const std::bad_alloc&) {\n'+trace('lock-metadata-bad-alloc','E_OUTOFMEMORY','        ')+'        if (m_mappedShadow) {\n          m_mappedShadow->release();')
    if s.count('m105ReportIndexLockFailure("')!=9 or s.count(MARK)!=1:
        raise ValueError('not all exact original Index Lock failure branches instrumented')
    return s

def patch_source(s):
    if MARK in s or 'M105_M_INDEX_LOCK_HRESULT' in s:raise ValueError('duplicate IndexLock wrapper')
    if s.count('[Direct3DIndexBuffer9_LSS][Lock] Failed:')!=1:
        raise ValueError('original error wrapper not found')
    s=one(s,'#include "api_wait_diagnostics.h"','#include "api_wait_diagnostics.h"\n'+GUARD+'\n#include <atomic>\n#endif')
    old='    if (!SUCCEEDED(hresult)) {\n      std::stringstream ss;'
    extra=(GUARD+'\n'
      '      // Record the actual HRESULT that triggers Source CMeshDX8 fatal.\n'
      '      static std::atomic<uint32_t> m105LockFailureCount{0};\n'
      '      if(m105LockFailureCount.fetch_add(1,std::memory_order_relaxed)<8u)\n'
      '        Logger::err(format_string("M105_M_INDEX_LOCK_HRESULT hr=0x%08x"\n'
      '          " offset=%u size=%u flags=0x%08x desc_size=%u device_bridge_healthy=%u",\n'
      '          static_cast<unsigned>(hresult),OffsetToLock,SizeToLock,\n'
      '          static_cast<unsigned>(Flags),m_desc.Size,\n'
      '          static_cast<unsigned>(DeviceBridge::healthy())));\n'
      '#endif\n')
    s=one(s,old,'    if (!SUCCEEDED(hresult)) {\n'+extra+'      std::stringstream ss;')
    return s

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--header',type=Path,default=HEADER)
    p.add_argument('--source',type=Path,default=SOURCE)
    p.add_argument('--receipt',type=Path,default=OUT)
    a=p.parse_args()
    before1=a.header.read_bytes().replace(b'\r\n',b'\n')
    before2=a.source.read_bytes().replace(b'\r\n',b'\n')
    after1=patch_header(before1.decode()).encode()
    after2=patch_source(before2.decode()).encode()
    a.header.write_bytes(after1);a.source.write_bytes(after2)
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    sha=lambda v:hashlib.sha256(v).hexdigest()
    a.receipt.write_text(json.dumps({
      'schema':'ldb.m105.original-client32-index-lock-reason-readonly-v1',
      'compiled_default_off':True,'bounded_to_first_failures':8,'new_ipc':0,
      'new_com':0,'modified_return_codes':False,'game_executed':False,
      'real_failure_witness_observed':False,'source_sha256':{
        'buffer_header_before':sha(before1),'buffer_header_after':sha(after1),
        'index_wrapper_before':sha(before2),'index_wrapper_after':sha(after2)}
    },indent=2,sort_keys=True)+'\n')
    print('M105_M_CLIENT_INDEX_LOCK_FAILURE_STAGED bounded=8 no_game=1')
if __name__=='__main__':main()

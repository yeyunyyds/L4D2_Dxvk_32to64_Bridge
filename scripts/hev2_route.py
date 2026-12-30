# SPDX-License-Identifier: MIT
"""Wrap the D3D9 invocation only. Keep Bridge response and semaphore logic intact."""
import re

def route(s):
    include = '#include "m129_host.h"'
    if s.count(include) != 1:
        raise ValueError(include)
    s = s.replace(include, include + '\n#include "hev2_route.h"')
    for obj, args in [
        ('pD3DDevice', 'pD3DDeviceHandle,currentUID,pD3DDevice,nullptr,0'),
        ('pSwapChain', 'extensionId,currentUID,extensionDevice,pSwapChain,dwFlags'),
    ]:
        pattern = r'return (' + obj + r'->Present\([^;]+\));'
        def wrap(match):
            return ('return static_cast<HRESULT>(ldb_host::routePresent('
                    'ldb_host::presentHandler(' + args.split(',')[0] + '),' + args + ',[&](){return ' +
                    match[1] + ';},ldb_host::disablePresent,ldb_host::outputBatch));')
        s, n = re.subn(pattern, wrap, s)
        if n != 1:
            raise ValueError((obj, n))
    return s

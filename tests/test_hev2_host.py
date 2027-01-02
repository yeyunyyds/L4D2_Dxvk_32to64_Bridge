# SPDX-License-Identifier: MIT
"""Compile the real event and routing code on Linux with ABI-only Win32 types."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class Hev2Host(unittest.TestCase):
    def test_host(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'windows.h').write_text("""#pragma once
#include <stdint.h>
#include <strings.h>
#define _stricmp strcasecmp
#define WINAPI
#define STDMETHODCALLTYPE
#define TRUE 1
#define FALSE 0
#define S_OK 0
#define E_FAIL (-1)
#define E_INVALIDARG (-2147024809)
#define SUCCEEDED(code) ((code)>=0)
#define FAILED(code) ((code)<0)
typedef int BOOL;
typedef void* HMODULE;
typedef int32_t HRESULT;
typedef struct GUID { uint32_t a; uint16_t b,c; uint8_t d[8]; } GUID;
""")
            (p/'d3d9.h').write_text("""#pragma once
typedef struct IDirect3DDevice9 IDirect3DDevice9;
typedef struct IDirect3DResource9 IDirect3DResource9;
typedef struct IDirect3DSwapChain9 IDirect3DSwapChain9;
#ifdef __cplusplus
#define MOCK_EXCHANGE
#define MOCK_SWAPCHAIN
struct IDirect3DSwapChain9 {
  int refs=1;
  void AddRef() {++refs;}
  void Release() {--refs;}
};
struct IDirect3DDevice9 {
  IDirect3DSwapChain9* primary=nullptr;
  int getSwapChainCalls=0;
  int getSwapChainFail=0;
  int32_t GetSwapChain(unsigned index,IDirect3DSwapChain9** out) {
    ++getSwapChainCalls;
    if (getSwapChainFail || index || !primary) { if (out) *out=nullptr; return -1; }
    *out=primary;
    primary->AddRef();
    return 0;
  }
  void Release() {}
};
struct IDirect3DResource9 {
  IDirect3DDevice9* device;
  int refs=1;
  int GetDevice(IDirect3DDevice9** out){*out=device;return 0;}
  void AddRef(){++refs;}
  void Release(){--refs;}
};
#endif
""")
            (p/'unknwn.h').write_text('struct IUnknown {};')
            includes=['-I'+str(x) for x in (p,ROOT/'plugins/host',ROOT/'scripts')]
            subprocess.run(['gcc','-std=c11',*includes,'-fsyntax-only','-x','c','-'],
                           input=b'#include "hev2.h"\n',check=True)
            subprocess.run(['g++','-std=c++17','-pthread','-Wall','-Wextra','-Werror','-D_WIN64',
                            *includes,str(ROOT/'tests/hev2_host.cpp'),'-o',str(p/'host')],check=True)
            subprocess.run([str(p/'host')],check=True)

if __name__=='__main__':unittest.main()

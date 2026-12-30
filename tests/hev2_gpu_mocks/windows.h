// SPDX-License-Identifier: MIT
#pragma once
#define WINAPI
#define STDMETHODCALLTYPE
#include <cstdint>
using HRESULT=int32_t;
using HMODULE=void*;
using FARPROC=void(*)();
struct GUID { uint32_t a; uint16_t b,c; uint8_t d[8]; };
constexpr HRESULT S_OK=0,S_FALSE=1,E_INVALIDARG=-1,E_NOINTERFACE=-2,
  E_UNEXPECTED=-3,E_ABORT=-4,E_FAIL=-5;
#define FAILED(hr) ((hr)<0)
inline HMODULE GetModuleHandleW(const wchar_t*) { static int module; return &module; }
FARPROC GetProcAddress(HMODULE,const char*);

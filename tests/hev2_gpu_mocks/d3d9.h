// SPDX-License-Identifier: MIT
#pragma once
#include "windows.h"
constexpr int D3DERR_DEVICELOST=-6,D3DERR_WASSTILLDRAWING=-7;
constexpr uint32_t D3DPOOL_DEFAULT=0,D3DRTYPE_SURFACE=1,D3DRTYPE_TEXTURE=3;
#define MAKEFOURCC(a,b,c,d) ((a)|((b)<<8)|((c)<<16)|((d)<<24))
struct D3DSURFACE_DESC { uint32_t Width,Height,Pool,Format; };
struct IUnknown {
  virtual HRESULT QueryInterface(const GUID&,void**) {return E_NOINTERFACE;}
  virtual void AddRef() {++refs;}
  virtual void Release() {--refs;}
  int refs=1;
};
struct IDirect3DDevice9 : IUnknown {};
struct IDirect3DResource9 : IUnknown {
  virtual HRESULT GetDevice(IDirect3DDevice9**)=0;
  virtual uint32_t GetType()=0;
};
struct IDirect3DSurface9 : IDirect3DResource9 {
  virtual HRESULT GetDesc(D3DSURFACE_DESC*)=0;
};
struct IDirect3DTexture9 : IDirect3DResource9 {
  virtual HRESULT GetLevelDesc(int,D3DSURFACE_DESC*)=0;
};

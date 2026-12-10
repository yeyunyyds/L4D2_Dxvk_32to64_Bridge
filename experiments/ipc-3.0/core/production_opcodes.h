// SPDX-License-Identifier: MIT
#pragma once
#include "device_dispatch.h"
#include "util_commands.h"
namespace pscs_core {
inline DeviceOpcodes productionOpcodes(){
  using namespace Commands;
  DeviceOpcodes out{{IDirect3DDevice9Ex_SetRenderState,IDirect3DDevice9Ex_SetStreamSource,
    IDirect3DDevice9Ex_SetIndices,IDirect3DDevice9Ex_SetTexture,IDirect3DDevice9Ex_SetVertexShader,
    IDirect3DDevice9Ex_SetPixelShader,IDirect3DDevice9Ex_DrawPrimitive,IDirect3DDevice9Ex_DrawIndexedPrimitive}};
  out.validate();return out;
}
}

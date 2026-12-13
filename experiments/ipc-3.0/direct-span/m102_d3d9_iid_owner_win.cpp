// SPDX-License-Identifier: MIT
// Opt-in Win64 Host link-only GUID owner for native D3D9 QI attestation.
// Compile THIS translation unit exactly once per Host binary when not linking
// the SDK's dxguid.lib. d3d9.lib alone does not define IID_IDirect3D*9.
// Never include initguid.h from a public header or multiple source files.
#if !defined(_WIN64)
#error "S3 D3D9 IID owner is native Host x64 only"
#endif
#include <initguid.h>
#include <d3d9.h>

// SPDX-License-Identifier: MIT
#pragma once
#include <windows.h>
#include <d3d9.h>
#include <cstdint>
namespace ldb_host {
constexpr uint32_t Version=1;
enum Kind:uint32_t { DeviceCreated=1,DeviceDestroy=2,BeforePresent=3,AfterPresent=4,BeforeReset=5,AfterReset=6 };
enum Flags:uint32_t { SwapChain=1,ResetEx=2 };
#pragma pack(push,8)
struct Event {
 uint32_t size=sizeof(Event),version=Version,kind=0,deviceId=0,uid=0;
 int32_t result=0;
 uint32_t flags=0,reserved=0;
 IDirect3DDevice9* device=nullptr;
 IDirect3DSwapChain9* swapchain=nullptr;
};
using OnEvent=void(WINAPI*)(const Event*);
struct Api {
 uint32_t size=sizeof(Api),version=Version;
 OnEvent onEvent=nullptr;
};
#pragma pack(pop)
// Optional separately resolved export; V1 lifecycle layout stays unchanged.
#pragma pack(push,8)
struct Message {
 uint32_t size=sizeof(Message),version=Version,deviceId=0,uid=0;
 uint32_t channel=0,type=0,bytes=0,reserved=0;
 IDirect3DDevice9* device=nullptr;
 const void* data=nullptr;
};
#pragma pack(pop)
using OnMessage=void(WINAPI*)(const Message*);
using Query=BOOL(WINAPI*)(uint32_t,Api*);
#ifdef _WIN64
static_assert(sizeof(Event)==48 && sizeof(Api)==16 && sizeof(Message)==48,"host ABI x64");
#endif
}

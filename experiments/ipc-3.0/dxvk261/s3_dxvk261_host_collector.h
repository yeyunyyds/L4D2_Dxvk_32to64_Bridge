// SPDX-License-Identifier: MIT
// S3 x64 Host drop-in: versioned, fail-closed DXVK261 telemetry bridge.
// Link compiled s3_dxvk261_host_collector.obj or .lib from this same source.
// No x86 IPC, no engine headers, no original DXVK calls on failure.
#pragma once
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <cstddef>
#include <cstdint>
#include "s3_dxvk261_global_staging.h"
#include "s3_dxvk261_per_draw_up.h"
#include "s3_dxvk261_integration_contract.h"
namespace ldb_s3_host261 {
enum class Result:uint32_t {
  Ok=0,Disabled=1,BadArgument=2,WrongModule=3,MissingExport=4,
  WrongIdentity=5,WrongAbi=6,ReadFailed=7,CounterReset=8,
  BufferTooSmall=9,WrongEpoch=10
};
using ReadBuild=uint32_t(__cdecl*)(
    ldb_s3_integrated261::Identity*,uint32_t);
using ReadStaging=uint32_t(__cdecl*)(ldb_s3_261::Snapshot*,uint32_t);
using ReadUp=uint32_t(__cdecl*)(ldb_s3_up261::Snapshot*,uint32_t);
struct Session {
  uint32_t size=sizeof(Session),version=1u;
  HMODULE loadedDxvk=nullptr; // never AddRef/FreeLibrary; M owns lifetime
  ReadBuild readBuild=nullptr;
  ReadStaging readStaging=nullptr;
  ReadUp readUp=nullptr;
  ldb_s3_integrated261::Identity identity{};
  ldb_s3_261::Snapshot baseStaging{};
  ldb_s3_up261::Snapshot baseUp{};
  uint64_t hostSession=0,deviceEpoch=0;
  DWORD hostPid=0;
  bool enabledStaging=false,enabledUp=false,attached=false;
};
struct Delta {
  ldb_s3_261::Snapshot staging{};
  ldb_s3_up261::Snapshot up{};
};
using WriteLine=void(*)(void*,const char*,size_t); // existing Host logger
// Attach AFTER the intended DXVK DLL was loaded, BEFORE first sampled
// scene. expectedC62DeviceSha is required for exact M/S1 binary handoff.
// The exact M79 manifest SHA from this same package is also required.
// M must keep the module loaded until Close; never cache stale pointers
// across DXVK unload/reload.
Result Attach(Session* session,HMODULE actualDxvk,uint64_t hostSession,
              uint64_t deviceEpoch,const char* expectedC62DeviceSha,
              const char* expectedM79ManifestSha) noexcept;
// M calls Rebase only AFTER successful actual D3D9 Reset/recreation;
// passing a stale epoch to Capture is an explicit error, never silent reuse.
Result Rebase(Session* session,uint64_t newDeviceEpoch) noexcept;
Result Capture(const Session* session,uint64_t actualDeviceEpoch,
               Delta* output) noexcept;
// Emit exactly one bounded JSONL record via M's existing logger at a
// QUIESCENT POINT, not per Draw or inside device locks.
// All metric fields are deltas since Attach/Rebase; unit names explicit.
Result Emit(const Session* session,uint64_t actualDeviceEpoch,
            WriteLine writer,void* writerCtx) noexcept;
void Close(Session* session) noexcept;
} // namespace ldb_s3_host261

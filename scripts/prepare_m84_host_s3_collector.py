#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M84 real x64 Host S3 official-DXVK-261 collector connection.

Run after M81 Host, S2 and M78-S3 readout source overlays and before
native SHA freeze/build. M's Host loads *d3d9vk_x64.dll*, while S3's
independent D3D9 probe used *d3d9.dll*; M owns this file-name adaptation.
No x86 IPC modifications, no per-Draw queries or S3 staging policy changes.
"""
import hashlib,json,shutil
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT,UTIL
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SRC=ROOT/"experiments/ipc-3.0/m84-host"
OUT=ROOT/"work/m84-s3-host"
C62="7cdb209d40315bdf89da330ba978b628a5f96fc55dba66342f9f9ea397122153"
M79="ddf70c7600e9a26a1f659dfb05db3e1ffc6f81796d90d529f61a06c7ee72a5d5"
FILES=("s3_dxvk261_host_collector.cpp","s3_dxvk261_host_collector.h",
       "s3_dxvk261_global_staging.h","s3_dxvk261_per_draw_up.h",
       "s3_dxvk261_integration_contract.h")
def once(text,old,new):
    count=text.count(old)
    if count!=1:raise RuntimeError("M84 Host source seam drift "+
                                    str(count)+" "+old[:130])
    return text.replace(old,new,1)
def main():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    host=UTIL.parent/"server/main.cpp"
    key=host.relative_to(ROOT).as_posix()
    old=host.read_text(encoding="utf-8")
    if manifest.get(key,{}).get("after")!=hashlib.sha256(old.encode()).hexdigest():
        raise RuntimeError("M84 Host refuses non-M81/S2/S3 prepared source")
    patched=old
    patched=once(patched,'#include "ipc_full/m78_s3_host_readout.h"',
        '#include "ipc_full/m78_s3_host_readout.h"\n'
        '#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)\n'
        '#include "ipc_full/s3_dxvk261_host_collector.cpp"\n'
        '#endif')
    helpers=r"""#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
static ldb_s3_host261::Session gM84S3Collector{};
static bool gM84S3Attached=false;
static uint64_t gM84S3Epoch=0;
static uint64_t m84_guid_token(const std::string& id) {
  uint64_t h=14695981039346656037ull;
  for(const unsigned char b:id) {h^=b;h*=1099511628211ull;}
  return h?h:1ull;
}
static void m84_line(void*,const char* bytes,size_t length) {
  Logger::info(std::string("M84_S3_DXVK261_HOST ")+std::string(bytes,length));
}
static void m84_emit(const char* reason) {
  if(!gM84S3Attached)return;
  const auto result=ldb_s3_host261::Emit(
    &gM84S3Collector,gM84S3Epoch,m84_line,nullptr);
  Logger::info(std::string("M84_S3_CAPTURE reason=")+reason+
    " epoch="+std::to_string(gM84S3Epoch)+
    " result="+std::to_string(static_cast<uint32_t>(result)));
}
static void m84_attach() {
  if(!Config::getOption<bool>("experimental.m84S3Telemetry",false) ||
     !ghModule)return;
  const auto result=ldb_s3_host261::Attach(
    &gM84S3Collector,ghModule,
    m84_guid_token(gUniqueIdentifier.toString()),0,
    "7cdb209d40315bdf89da330ba978b628a5f96fc55dba66342f9f9ea397122153",
    "ddf70c7600e9a26a1f659dfb05db3e1ffc6f81796d90d529f61a06c7ee72a5d5");
  gM84S3Attached=result==ldb_s3_host261::Result::Ok;
  gM84S3Epoch=0;
  Logger::info(std::string("M84_S3_ATTACH module=actual_loaded_host_dxvk")+
    " status="+std::to_string(static_cast<uint32_t>(result))+
    " attached="+std::to_string(unsigned(gM84S3Attached)));
}
static void m84_reset_success() {
  if(!gM84S3Attached)return;
  m84_emit("reset_completed_old_epoch");
  const auto result=ldb_s3_host261::Rebase(
    &gM84S3Collector,++gM84S3Epoch);
  if(result!=ldb_s3_host261::Result::Ok) {
    Logger::info("M84_S3_RESET_REBASE_FAILED status="+
      std::to_string(static_cast<uint32_t>(result)));
    ldb_s3_host261::Close(&gM84S3Collector);
    gM84S3Attached=false;
  }
}
static void m84_close() {
  if(!gM84S3Attached)return;
  m84_emit("quiescent_shutdown");
  ldb_s3_host261::Close(&gM84S3Collector);
  gM84S3Attached=false;
  Logger::info("M84_S3_HOST_COLLECTOR_CLOSED");
}
#endif
"""
    # Host namespace imports and core globals are declared AFTER the first
    # gC55 static. Install helper functions after genuine global declarations
    # so Logger, Config, ghModule and gUniqueIdentifier are all visible.
    patched=once(patched,"HANDLE hWait;","HANDLE hWait;\n"+helpers)
    # This hook is before the ONLY matching backend LoadLibrary, not DllMain.
    patched=once(patched,"bool InitializeD3D() {",r"""bool InitializeD3D() {
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  const bool m84Requested=Config::getOption<bool>(
    "experimental.m84S3Telemetry",false);
  SetEnvironmentVariableA("LDB_S3_DXVK261_OBSERVER",
    m84Requested?"1":"0");
  SetEnvironmentVariableA("LDB_S3_DXVK261_UPDRAW",
    m84Requested?"1":"0");
#endif""")
    patched=once(patched,"  CheckD3D9Type(ghModule);",
        """  CheckD3D9Type(ghModule);
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  // Only attach to the exact loaded same-process DXVK after COM startup.
  m84_attach();
#endif""")
    # This existing M75 marker means the original real Reset succeeded.
    patched=once(patched,
      "          gM75Routes.reset_success(reinterpret_cast<uint64_t>(pD3DDevice));",
      """          gM75Routes.reset_success(reinterpret_cast<uint64_t>(pD3DDevice));
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
          m84_reset_success();
#endif""")
    # Existing bounded quiescent shutdown is after all commands and before
    # process/module teardown, never in the Draw hot path.
    anchor="""  Logger::info(std::string("M75_ROUTE_SESSION ") + gM75Routes.json(
    gUniqueIdentifier.toString(),GetCurrentProcessId(),gM75ExpandedSummary()));"""
    patched=once(patched,anchor,anchor+"""
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  m84_close();
#endif""")
    host.write_text(patched,encoding="utf-8",newline="\n")
    manifest[key]["after"]=hashlib.sha256(patched.encode()).hexdigest()
    changed={key:manifest[key]}
    for name in FILES:
        source=SRC/name
        target=UTIL/"ipc_full"/name
        if not source.is_file() or target.exists():
            raise RuntimeError("M84 S3 source missing/duplicate "+name)
        shutil.copyfile(source,target)
        entry=target.relative_to(ROOT).as_posix()
        manifest[entry]={"before":hashlib.sha256(b"").hexdigest(),
                         "after":hashlib.sha256(target.read_bytes()).hexdigest()}
        changed[entry]=manifest[entry]
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
        json.dumps(changed,indent=2)+"\n",encoding="utf-8")
    print("M84_REAL_HOST_LOADED_DXVK261_S3_V8_V9_SOURCE_LOCK_AND_LIFECYCLE_PASS",
          len(changed))
if __name__=="__main__":main()

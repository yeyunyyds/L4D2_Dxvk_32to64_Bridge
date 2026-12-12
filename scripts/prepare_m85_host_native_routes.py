#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M85: add independently bounded v3/v4/v5 *executed* Dxvk Native route counts.

The M73/C54 diagnostic marker is conditional on a resource-in-this-prefix,
not a general versioned Draw count. This script records the M80 receiver
chosen ONLY after the actual DXVK receiver reported complete execution.
No per-Draw log/heap; disabled by default in bridge.conf.
"""
import hashlib,json,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL
SRC=ROOT/"experiments/ipc-3.0/core/m85_native_route_version.h"
DST=UTIL/"ipc_full/m85_native_route_version.h"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/m85-typed-host-route"
def once(s,a,b):
    count=s.count(a)
    if count!=1:raise RuntimeError("M85 Host source-lock seam "+str(count)+" "+a[:120])
    return s.replace(a,b,1)
def main():
    man=json.loads(MANIFEST.read_text())
    path=UTIL.parent/"server/main.cpp"
    key=path.relative_to(ROOT).as_posix()
    original=path.read_text(encoding="utf-8")
    if man.get(key,{}).get("after")!=hashlib.sha256(original.encode()).hexdigest():
        raise RuntimeError("M85 requires actual M84 prepared Host")
    s=original
    s=once(s,'#include "ipc_full/m78_s3_host_readout.h"',
           '#include "ipc_full/m78_s3_host_readout.h"\n'
           '#include "ipc_full/m85_native_route_version.h"')
    s=once(s,"static uint64_t m84_guid_token(",
           """static ldb_m85::Recorder gM85NativeVersion;
static bool m85_enabled() {
  static const bool enabled=bridge_util::Config::getOption<bool>(
    "experimental.m85RouteAudit",false);
  return enabled;
}
static uint64_t m84_guid_token(""")
    # This successful native prefix has already executed in the actual
    # DXVK backend. Version m80Selected / m74Active determines the precise
    # receiver->submit called, not a predicted or attempted Queue push.
    marker="""gM75Routes.draw(ldb_m75::Route::Direct,h.uid,
              reinterpret_cast<uint64_t>(found->second));"""
    s=once(s,marker,marker+"""
          if(m85_enabled() &&
             (command==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
              command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive))
            gM85NativeVersion.accepted(
              m80Selected?ldb_m85::Version::ShaderV5:
              m74Active?ldb_m85::Version::TextureV4:
                ldb_m85::Version::ResourceV3,
              gC55RealHostResetSeen.load(std::memory_order_acquire));""")
    # M84 closes all S3 snapshots on existing M75 quiescent Host exit.
    s=once(s,"  m84_close();",
           """  m84_close();
  if(m85_enabled())
    Logger::info("M85_NATIVE_RECEIVER_ROUTE_SESSION " +
      gM85NativeVersion.json(
        gUniqueIdentifier.toString(),GetCurrentProcessId()));""")
    if DST.exists():raise RuntimeError("M85 header already exists")
    shutil.copyfile(SRC,DST)
    path.write_text(s,encoding="utf-8",newline="\n")
    man[key]["after"]=hashlib.sha256(s.encode()).hexdigest()
    d=DST.relative_to(ROOT).as_posix()
    man[d]={"before":hashlib.sha256(b"").hexdigest(),
            "after":hashlib.sha256(DST.read_bytes()).hexdigest()}
    MANIFEST.write_text(json.dumps(man,indent=2)+"\n")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
      json.dumps({key:man[key],d:man[d]},indent=2)+"\n")
    print("M85_REAL_HOST_POST_EXECUTE_VERSION_V3_V4_V5_BOUNDED_RECEIPT_SOURCE_PASS")
if __name__=="__main__": main()

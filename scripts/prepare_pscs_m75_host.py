#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M75: source-locked, x64 Host bounded route observer after M73 before C63.

Builds into the disposable public Bridge checkout ONLY. Unlike the M73 proof,
it never performs per-Draw formatting/logging. All three actual executed
Host Draw routes are recorded independently; one receipt is emitted on
graceful device-command-loop termination, even with summary toggle OFF.
"""
from pathlib import Path
import hashlib
import json
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SOURCE=ROOT/"experiments/ipc-3.0/dxvk-direct/m75_host_route_counters.h"
OUT=ROOT/"work/pscs-m75-host"

def replace_one(s,needle,replacement):
    if s.count(needle)!=1:
        raise RuntimeError("M75 source seam drift: "+needle[:115])
    return s.replace(needle,replacement,1)

def main():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    host=UTIL.parent/"server/main.cpp"
    key=host.relative_to(ROOT).as_posix()
    s=host.read_text(encoding="utf-8")
    if manifest.get(key,{}).get("after")!=hashlib.sha256(s.encode()).hexdigest():
        raise RuntimeError("M75 refuses non-M73 source")

    s=replace_one(s, '#include "ipc_full/c53_host_resource_snapshot.h"',
        '#include "ipc_full/c53_host_resource_snapshot.h"\n'
        '#include "ipc_full/m75_host_route_counters.h"')

    s=replace_one(s,
        "static std::atomic<bool> gC55RealHostResetSeen{false};",
        """static std::atomic<bool> gC55RealHostResetSeen{false};
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
static ldb_m75::Recorder gM75Routes;
// Exactly one environment query per Host process, never in Draw().
static const bool gM75ExpandedSummary=[] {
  char flag[4]{};
  return GetEnvironmentVariableA("LDB_M75_SUMMARY",flag,sizeof(flag))==1
    && flag[0]=='1';
}();
#endif""")

    # This is inside the acknowledged C51 v3 receiver branch, AFTER a
    # successful complete native execution and UID map preflight. The
    # original loop already walks every real record to acknowledge it.
    # Never count receiver calls or batches as individual Draws.
    marker="""          const auto* body=blockBytes+cursor+sizeof(h);
          const auto command=static_cast<Commands::D3D9Command>(h.opcode);"""
    s=replace_one(s,marker,marker+"""
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
          if(command==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
             command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive)
            gM75Routes.draw(ldb_m75::Route::Direct,h.uid,
              reinterpret_cast<uint64_t>(found->second));
#endif""")

    # Original Host NativeScalar is a distinct COM route, not the ordinary
    # generic switch. M73 first exposed this difference in actual CI.
    needles=[
        """hr=l4d2_api_wait::backend([&]() { return device->DrawPrimitive(static_cast<D3DPRIMITIVETYPE>(a[0]),a[1],a[2]); });""",
        """hr=l4d2_api_wait::backend([&]() { return device->DrawIndexedPrimitive(static_cast<D3DPRIMITIVETYPE>(a[0]),
          static_cast<INT>(a[1]),a[2],a[3],a[4],a[5]); });"""
    ]
    for needle in needles:
        s=replace_one(s,needle,needle+"""
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
        gM75Routes.draw(ldb_m75::Route::NativeScalar,h.uid,
          reinterpret_cast<uint64_t>(device));
#endif""")

    # Four generic Draw variants share currentUID and a Host-local device
    # pointer after GET_RES; no Client-issued integer pointer crosses IPC.
    for opcode in (
        "IDirect3DDevice9Ex_DrawPrimitive",
        "IDirect3DDevice9Ex_DrawIndexedPrimitive",
        "IDirect3DDevice9Ex_DrawPrimitiveUP",
        "IDirect3DDevice9Ex_DrawIndexedPrimitiveUP",
    ):
        begin=f"      case {opcode}:\n      {{"
        start=s.index(begin)
        end=s.find("      case ",start+len(begin))
        if end<0: raise RuntimeError("M75 generic Draw switch end drift: "+opcode)
        section=s[start:end]
        # Count only *after* the real D3D9 Draw call has completed.
        # Counting immediately after GET_RES would misclassify a future
        # failed input pull or malformed user-pointer DrawUP as executed.
        anchor="        SEND_OPTIONAL_SERVER_RESPONSE(hresult, currentUID);"
        section=replace_one(section,anchor,"""#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
        gM75Routes.draw(ldb_m75::Route::GenericScalar,
          static_cast<uint32_t>(currentUID),
          reinterpret_cast<uint64_t>(pD3DDevice));
#endif
"""+anchor)
        s=s[:start]+section+s[end:]

    # This is the same successful actual D3D9 Reset event already used by
    # C55; a rejected Reset MUST NOT move the epoch.
    s=replace_one(s,
        """        if(SUCCEEDED(hresult))
          gC55RealHostResetSeen.store(true,std::memory_order_release);""",
        """        if(SUCCEEDED(hresult)) {
          gC55RealHostResetSeen.store(true,std::memory_order_release);
          gM75Routes.reset_success(reinterpret_cast<uint64_t>(pD3DDevice));
        }""")

    # Session summary emitted *once* at shutdown, not in per-Draw hotpath.
    s=replace_one(s,
        """  // Check if we exited the command processing loop unexpectedly while the bridge is still enabled""",
        """#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  Logger::info(std::string("M75_ROUTE_SESSION ") + gM75Routes.json(
    gUniqueIdentifier.toString(),GetCurrentProcessId(),gM75ExpandedSummary));
#endif
  // Check if we exited the command processing loop unexpectedly while the bridge is still enabled""")

    host.write_text(s,encoding="utf-8",newline="\n")
    manifest[key]["after"]=hashlib.sha256(s.encode()).hexdigest()
    dest=UTIL/"ipc_full/m75_host_route_counters.h"
    if dest.exists():
        raise RuntimeError("M75 duplicate Host header")
    shutil.copyfile(SOURCE,dest)
    newkey=dest.relative_to(ROOT).as_posix()
    manifest[newkey]={"before":hashlib.sha256(b"").hexdigest(),
                      "after":hashlib.sha256(dest.read_bytes()).hexdigest()}
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
        json.dumps({key:manifest[key],newkey:manifest[newkey]},indent=2)+"\n",
        encoding="utf-8")
    print("M75_HOST_SINGLE_SESSION_SUMMARY_SOURCE_LOCK_PASS",2)

if __name__=="__main__":
    main()

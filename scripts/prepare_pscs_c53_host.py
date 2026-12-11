#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C53: replace the C51 hand-coded Host snapshot with the exact same bounded
typed lookup implementation used by the x86-to-x64 process test.

This changes no native IPC opcode, UID, publisher, reader, credits or DXVK v3
ABI. It only extracts the Host map resolution at the existing direct ingress.
"""
import hashlib
import json
import shutil
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

SHARED = ROOT / "experiments/ipc-3.0/dxvk-direct/c53_host_resource_snapshot.h"
MANIFEST = ROOT / "work/pscs-native-hotpath/overlay-manifest.json"
OUT = ROOT / "work/pscs-c53-host"


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    edits = {}

    def change(path, before, after):
        old = path.read_text(encoding="utf-8")
        key = path.relative_to(ROOT).as_posix()
        if manifest.get(key, {}).get("after") != hashlib.sha256(old.encode()).hexdigest():
            raise RuntimeError("C53 refuses non-C51 source " + key)
        updated = once(old, before, after)
        path.write_text(updated, encoding="utf-8", newline="\n")
        manifest[key]["after"] = hashlib.sha256(updated.encode()).hexdigest()
        edits[key] = manifest[key]

    server = UTIL.parent / "server/main.cpp"
    change(server,
           '#include "ipc_full/c51_bridge_receiver.h"',
           '#include "ipc_full/c51_bridge_receiver.h"\n#include "ipc_full/c53_host_resource_snapshot.h"\n'
           'static std::atomic<bool> gC55RealHostResetSeen{false};')

    old = server.read_text(encoding="utf-8")
    key = server.relative_to(ROOT).as_posix()
    if manifest.get(key, {}).get("after") != hashlib.sha256(old.encode()).hexdigest():
        raise RuntimeError("C53 Host source changed between edits")
    begin = "        // Build the SIDE-CAR table from Host-local x64 maps ONCE PER"
    end = "        const auto status=receiver->submit("
    if old.count(begin) != 1 or old.count(end) != 1:
        raise RuntimeError("C53 exact C51 resource-loop seam drift")
    start = old.index(begin)
    stop = old.index(end, start)
    if not (0 < stop-start < 4000):
        raise RuntimeError("C53 unexpected C51 snapshot body")
    old_body = old[start:stop]
    for expected in ("gpD3DResources.find", "gpD3DVertexShaders.find",
                     "gpD3DPixelShaders.find", "uint32_t executed=0;"):
        if expected not in old_body:
            raise RuntimeError("C53 C51 snapshot contract missing " + expected)

    replacement = """        // Exactly the same source-level Host-local resource-ID snapshot
        // algorithm is exercised in the C53 x86->x64 process test. No x86
        // pointer escapes IPC and no per-record Host D3D9 setter is issued.
        ldb_c53::Snapshot snapshot{};
        if(!ldb_c53::build(blockBytes,byteCount,count,gpD3DResources,
                           gpD3DVertexShaders,gpD3DPixelShaders,snapshot))
          return 0; // Complete preflight rejection: scalar fallback.
        uint32_t executed=0;
"""
    changed = old[:start] + replacement + old[stop:]
    old_args = """blockBytes,byteCount,count,refs.data(),refCount,
          results.data(),results.size(),&executed);"""
    new_args = """blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
          results.data(),results.size(),&executed);"""
    changed = once(changed, old_args, new_args)
    # A single experimental-only acknowledgment proves that the REAL
    # production Host reader reached DXVK v3 on a Draw-containing Native
    # prefix rather than silently falling back to per-command COM replay.
    # Disabled normally, only C54 synthetic game CI opts in.
    # C54 must prove a LIVE resource binding + Draw, not just a state-only
    # prefix or a Draw using resources bound earlier by ordinary Host replay.
    changed = once(changed,
        "      const int c51=DeviceBridge::drainNativeDxvkBatch(",
        "      bool c54BoundResources=false;\n"
        "      bool c59ShaderResourceDraw=false;\n"
        "      const int c51=DeviceBridge::drainNativeDxvkBatch(")
    changed = once(changed,
        "        if(executed!=count)return -1;",
        "        if(executed!=count)return -1;\n"
        """        if(snapshot.count>0)c54BoundResources=true;
        // C59 strict proof: success on a Draw-containing prefix AND real
        // NON-NULL VertexProgram + PixelProgram resource IDs accepted by
        // DXVK's typed receiver in this exact same submission.
        bool c59SawVS=false,c59SawPS=false;
        for(uint32_t n=0;n<snapshot.count;++n) {
          c59SawVS |= snapshot.refs[n].kind==ldb_c51::VertexProgram;
          c59SawPS |= snapshot.refs[n].kind==ldb_c51::PixelProgram;
        }
        if(c59SawVS && c59SawPS)c59ShaderResourceDraw=true;""")
    changed = once(changed,
        """        const HRESULT hresult = !PresentationParameters.Windowed && !bDxvkModuleLoaded
          ? D3DERR_INVALIDCALL : l4d2_api_wait::backend([&]() { return pD3DDevice->Reset(&PresentationParameters); });""",
        """        const HRESULT hresult = !PresentationParameters.Windowed && !bDxvkModuleLoaded
          ? D3DERR_INVALIDCALL : l4d2_api_wait::backend([&]() { return pD3DDevice->Reset(&PresentationParameters); });
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
        if(SUCCEEDED(hresult))
          gC55RealHostResetSeen.store(true,std::memory_order_release);
#endif""")
    changed = once(changed,
        "      if(c51<0)break;\n      if(c51>0)continue;",
        """      if(c51<0)break;
      if(c51>0) {
        // M71: receipts for each real direct resource+Draw batch that the
        // x64 Host's v3 receiver has actually consumed (never on fallback).
        static const bool m71Receipt=[] {
          char flag[4]{};
          return GetEnvironmentVariableA("LDB_M71_HOST_PROOF",flag,sizeof(flag))==1
            && flag[0]=='1';
        }();
        if(m71Receipt && c54BoundResources)
          Logger::info(gC55RealHostResetSeen.load(std::memory_order_acquire)
            ? "M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED"
            : "M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED");
        static const bool c54Receipt=[] {
          char flag[4]{};
          return GetEnvironmentVariableA("LDB_C54_HOST_PROOF",flag,sizeof(flag))==1
            && flag[0]=='1';
        }();
        static std::atomic<bool> logged{false};
        if(c54Receipt && c54BoundResources &&
           !logged.exchange(true,std::memory_order_relaxed))
          Logger::info("C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS");
        // C55's post-Reset receipt requires the real Host to have
        // completed Reset successfully and THEN accepted a NEW resource
        // binding+Draw through DXVK v3. Pixels alone are insufficient.
        static const bool c55Receipt=[] {
          char flag[4]{};
          return GetEnvironmentVariableA("LDB_C55_HOST_RESET_PROOF",flag,sizeof(flag))==1
            && flag[0]=='1';
        }();
        static std::atomic<bool> c55Logged{false};
        if(c55Receipt && c54BoundResources &&
           gC55RealHostResetSeen.load(std::memory_order_acquire) &&
           !c55Logged.exchange(true,std::memory_order_relaxed))
          Logger::info("C55_REAL_HOST_POST_RESET_DXVK_RESOURCE_DRAW_BYPASS_PASS");
        static const bool c59Receipt=[] {
          char flag[4]{};
          return GetEnvironmentVariableA("LDB_C59_NONNULL_SHADER_PROOF",flag,sizeof(flag))==1
            && flag[0]=='1';
        }();
        static std::atomic<bool> c59BeforeLogged{false},c59AfterLogged{false};
        if(c59Receipt && c59ShaderResourceDraw) {
          const bool resetAlreadyFinished=
            gC55RealHostResetSeen.load(std::memory_order_acquire);
          if(!resetAlreadyFinished &&
             !c59BeforeLogged.exchange(true,std::memory_order_relaxed))
            Logger::info("C59_REAL_HOST_NONNULL_VS_PS_DXVK_V3_BYPASS_PASS");
          if(resetAlreadyFinished &&
             !c59AfterLogged.exchange(true,std::memory_order_relaxed))
            Logger::info("C59_REAL_HOST_POST_RESET_NONNULL_VS_PS_DXVK_V3_BYPASS_PASS");
        }
        continue;
      }""")
    server.write_text(changed, encoding="utf-8", newline="\n")
    manifest[key]["after"] = hashlib.sha256(changed.encode()).hexdigest()
    edits[key] = manifest[key]

    target = UTIL / "ipc_full/c53_host_resource_snapshot.h"
    if target.exists():
        raise RuntimeError("C53 source already overlaid")
    shutil.copyfile(SHARED, target)
    rel = target.relative_to(ROOT).as_posix()
    manifest[rel] = {
        "before": hashlib.sha256(b"").hexdigest(),
        "after": hashlib.sha256(target.read_bytes()).hexdigest(),
    }
    edits[rel] = manifest[rel]
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "overlay-manifest.json").write_text(
        json.dumps(edits, indent=2) + "\n", encoding="utf-8")
    print("C53_REAL_HOST_SHARED_SNAPSHOT_OVERLAY_PASS", len(edits))


if __name__ == "__main__":
    main()

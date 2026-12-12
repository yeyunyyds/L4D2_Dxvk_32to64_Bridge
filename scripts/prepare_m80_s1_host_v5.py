#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M80: actual x64 Host selects genuine S1 Shader+Texture DXVK v5 receiver.

Runs immediately after prepare_m80_s1_native_wire and before native build.
No Host COM setter replay on successful v5. Every resource ID resolves ONLY
against x64 Host maps. Missing ABI/prefight means scalar fallback, and
partial/backend failure is fatal; no duplicate replay.
"""
import hashlib
import json
import shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL

MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
OUT=ROOT/"work/m80-host-v5"

def once(s,needle,replacement):
    n=s.count(needle)
    if n!=1:raise RuntimeError("M80 Host seam drift "+str(n)+" "+needle[:110])
    return s.replace(needle,replacement,1)

def main():
    man=json.loads(MANIFEST.read_text(encoding="utf-8"))
    changes={}
    path=UTIL.parent/"server/main.cpp"
    key=path.relative_to(ROOT).as_posix()
    old=path.read_text(encoding="utf-8")
    if man.get(key,{}).get("after")!=hashlib.sha256(old.encode()).hexdigest():
        raise RuntimeError("M80 Host source digest not M80 native-wire output")
    s=old
    s=once(s,'#include "ipc_full/m80_native_shader_wire.h"',
           '#include "ipc_full/m80_native_shader_wire.h"\n'
           '#include "ipc_full/s1_v5_shader_receiver.h"\n'
           '#include "ipc_full/m80_host_shader_snapshot.h"')
    s=once(s,"      bool m74BoundTexture=false;",
           "      bool m80V5Done=false;\n      bool m74BoundTexture=false;")
    s=once(s,'static std::atomic<bool> gC55RealHostResetSeen{false};' ,
        r"""static std::atomic<bool> gC55RealHostResetSeen{false};
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
static std::atomic<uint64_t> gM80V5ConstantRecords{0};
static std::atomic<uint64_t> gM80V5DirectDraws{0};
static std::atomic<uint64_t> gM80V5NativeBatches{0};
#endif""")
    s=once(s,
           "        const bool m74Active=m74Requested && ldb_c61::compatible(m74Receiver);",
           r"""        const bool m74Active=m74Requested && ldb_c61::compatible(m74Receiver);
        // v5 is an independent ABI. It is NEVER silently selected for A/B/C;
        // both the genuine M74 texture route and the M80 opt-in are required.
        static const bool m80Requested=[] {
          char flag[4]{};
          return GetEnvironmentVariableA("LDB_M80_SHADER_V5",flag,sizeof(flag))==1
            && flag[0]=='1';
        }();
        static const auto m80Query=ghModule?
          reinterpret_cast<ldb_s1v5::QueryV5>(
            GetProcAddress(ghModule,"LdbDxvkQueryShaderTextureDrawBatchV5")):nullptr;
        const auto* m80Receiver=m80Query?
          m80Query(ldb_s1v5::Abi,ldb_s1v5::Fingerprint):nullptr;
        const bool m80Active=m80Requested && m74Active &&
          ldb_s1v5::compatible(m80Receiver);
        if(m80Requested && !m80Active)return 0;""")
    s=once(s,r"""        const bool m74Built=m74Active?
          ldb_m74::build(blockBytes,byteCount,count,gpD3DResources,
                         gpD3DVertexShaders,gpD3DPixelShaders,snapshot):
          ldb_c53::build(blockBytes,byteCount,count,gpD3DResources,
                         gpD3DVertexShaders,gpD3DPixelShaders,snapshot);
        if(!m74Built)return 0; // Pure preflight rejection; no native effects.""",
         r"""        // v5 accepts an ENTIRE prefix only when it contains at least one
        // bounded variable float4 record and Draw. Otherwise preserve v4/v3.
        bool m80Selected=m80Active &&
          ldb_m80::build(blockBytes,byteCount,count,gpD3DResources,
                         gpD3DVertexShaders,gpD3DPixelShaders,snapshot);
        const bool built=m80Selected || (m74Active?
          ldb_m74::build(blockBytes,byteCount,count,gpD3DResources,
                         gpD3DVertexShaders,gpD3DPixelShaders,snapshot):
          ldb_c53::build(blockBytes,byteCount,count,gpD3DResources,
                         gpD3DVertexShaders,gpD3DPixelShaders,snapshot));
        if(!built)return 0; // Scalar fallback before any DXVK execution.""")
    s=once(s,r"""        const auto status=m74Active?
          m74Receiver->submit(found->second,first.object,
            blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
            results.data(),results.size(),&executed):
          receiver->submit(found->second,first.object,
            blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
            results.data(),results.size(),&executed);""",
         r"""        const auto status=m80Selected?
          m80Receiver->submit(found->second,first.object,
            blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
            results.data(),results.size(),&executed):
          m74Active?
          m74Receiver->submit(found->second,first.object,
            blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
            results.data(),results.size(),&executed):
          receiver->submit(found->second,first.object,
            blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
            results.data(),results.size(),&executed);""")
    s=once(s,"        if(executed!=count)return -1;",
           r"""        if(executed!=count)return -1;
        if(m80Selected) {
          m80V5Done=true;
          gM80V5NativeBatches.fetch_add(1,std::memory_order_relaxed);
        }""")
    marker=r"""          const auto* body=blockBytes+cursor+sizeof(h);
          const auto command=static_cast<Commands::D3D9Command>(h.opcode);"""
    s=once(s,marker,marker+r"""
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
          if(m80Selected) {
            if(ldb_m80::isConstant(h.opcode))
              gM80V5ConstantRecords.fetch_add(1,std::memory_order_relaxed);
            if(command==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
               command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive)
              gM80V5DirectDraws.fetch_add(1,std::memory_order_relaxed);
          }
#endif""")
    # The v3-only and v4-only receipts must not gain a false positive for
    # a v5 submission; M75's Direct counter DOES count v5 direct Draws.
    s=once(s,"if(m71Receipt && c54BoundResources && !m74BoundTexture)",
           "if(m71Receipt && c54BoundResources && !m74BoundTexture && !m80V5Done)")
    s=once(s,"if(c54Receipt && c54BoundResources && !m74BoundTexture &&",
           "if(c54Receipt && c54BoundResources && !m74BoundTexture && !m80V5Done &&")
    s=once(s,"if(c55Receipt && c54BoundResources && !m74BoundTexture &&",
           "if(c55Receipt && c54BoundResources && !m74BoundTexture && !m80V5Done &&")
    s=once(s,"if(m74BoundTexture &&\n             (command==Commands::IDirect3DDevice9Ex_DrawPrimitive",
           "if(m74BoundTexture && !m80V5Done &&\n             (command==Commands::IDirect3DDevice9Ex_DrawPrimitive")
    s=once(s,'  Logger::info(std::string("M75_ROUTE_SESSION ") +',
          r"""  // Independent actual execution proof, NOT a synthetic queue count.
  if(gM80V5NativeBatches.load(std::memory_order_relaxed))
    Logger::info(format_string(
      "M80_V5_SESSION batches=%llu constant_records=%llu direct_draws=%llu",
      static_cast<unsigned long long>(gM80V5NativeBatches.load()),
      static_cast<unsigned long long>(gM80V5ConstantRecords.load()),
      static_cast<unsigned long long>(gM80V5DirectDraws.load())));
  Logger::info(std::string("M75_ROUTE_SESSION ") +""")
    path.write_text(s,encoding="utf-8",newline="\n")
    man[key]["after"]=hashlib.sha256(s.encode()).hexdigest()
    changes[key]={"before":hashlib.sha256(old.encode()).hexdigest(),
                  "after":man[key]["after"]}
    for filename in ("s1_v5_shader_receiver.h","m80_host_shader_snapshot.h"):
        dest=UTIL/"ipc_full"/filename
        if dest.exists():raise RuntimeError("M80 duplicate Host receiver header")
        shutil.copyfile(SRC/filename,dest)
        rel=dest.relative_to(ROOT).as_posix()
        man[rel]={"before":hashlib.sha256(b"").hexdigest(),
                  "after":hashlib.sha256(dest.read_bytes()).hexdigest()}
        changes[rel]=man[rel]
    MANIFEST.write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
      json.dumps(changes,indent=2)+"\n",encoding="utf-8")
    print("M80_REAL_X64_HOST_DXVK_S1_SHADER_V5_ROUTE_SOURCE_PASS",len(changes))

if __name__=="__main__":main()

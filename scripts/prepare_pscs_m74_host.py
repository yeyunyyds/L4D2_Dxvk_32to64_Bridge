#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M74: real x64 Host optional v4 native SetTexture + resource Draw handoff.

Source-locked overlay AFTER M73 and BEFORE C63. Existing C51/v3 path is
unchanged when LDB_M74_TEXTURE_V4 != 1. No x86 wire format changes or second
consumer. The x64 Host performs bounded typed resource-ID preflight and
synchronous submission to a separately negotiated v4 DXVK capability.
"""
import hashlib
import json
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

MANIFEST = ROOT / "work/pscs-native-hotpath/overlay-manifest.json"
SRC = ROOT / "experiments/ipc-3.0/dxvk-direct"
OUT = ROOT / "work/pscs-m74-host"


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    changed = {}

    def amend(path, before, after):
        old = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT).as_posix()
        if manifest.get(rel, {}).get("after") != hashlib.sha256(old.encode()).hexdigest():
            raise RuntimeError("M74 refuses non-M73 Host source " + rel)
        new = once(old, before, after)
        path.write_text(new, encoding="utf-8", newline="\n")
        manifest[rel]["after"] = hashlib.sha256(new.encode()).hexdigest()
        changed[rel] = manifest[rel]

    # The native codec is NOT the only whitelist. Client
    # DeviceBridge::submitNativeScalar has its own compile-time eligibility
    # check. Real CI #48901627156 proved an omitted SetTexture here causes
    # 'native-invalid-submit' at the very first SetTexture(0,null), before
    # any x64 Host/DXVK receiver could run.
    bridge=UTIL/"util_bridgecommand.h"
    amend(bridge,
          "    const bool allowed=(c==Commands::IDirect3DDevice9Ex_SetRenderState&&N==2)||",
          """    static const bool m74PublisherAllowed=[] {
      char flag[4]{};
      return GetEnvironmentVariableA("LDB_M74_TEXTURE_V4",flag,sizeof(flag))==1
        && flag[0]=='1';
    }();
    const bool allowed=(c==Commands::IDirect3DDevice9Ex_SetRenderState&&N==2)||""")
    amend(bridge,
          "(c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive&&N==6);",
          """(c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive&&N==6)||
                       (c==Commands::IDirect3DDevice9Ex_SetTexture&&N==2&&m74PublisherAllowed);""")

    q = UTIL / "ipc_full/message_queue.h"
    # Native framing is shared by the x86 Client and x64 Host. Adding a
    # Host reader opcode whitelist ALONE would never make SetTexture Native;
    # both endpoints must negotiate the exact same opt-in word width.
    amend(q,
          "case Commands::IDirect3DDevice9Ex_SetPixelShader: return 1;",
          """case Commands::IDirect3DDevice9Ex_SetPixelShader: return 1;
    case Commands::IDirect3DDevice9Ex_SetTexture: {
      static const bool m74NativeTexture=[] {
        char flag[4]{};
        return GetEnvironmentVariableA("LDB_M74_TEXTURE_V4",flag,sizeof(flag))==1
          && flag[0]=='1';
      }();
      return m74NativeTexture?2u:0u;
    }""")
    amend(q, "uint32_t cursor=start,n=0,owner=0;\n      bool c50HasDraw=false;",
          """uint32_t cursor=start,n=0,owner=0;
      static const bool m74AllowTexture=[] {
        char flag[4]{};
        return GetEnvironmentVariableA("LDB_M74_TEXTURE_V4",flag,sizeof(flag))==1
          && flag[0]=='1';
      }();
      bool c50HasDraw=false;""")
    amend(q,
          "h.opcode!=Commands::IDirect3DDevice9Ex_SetPixelShader) ||",
          """h.opcode!=Commands::IDirect3DDevice9Ex_SetPixelShader &&
            (!m74AllowTexture ||
             h.opcode!=Commands::IDirect3DDevice9Ex_SetTexture)) ||""")

    client = UTIL.parent / "client/d3d9_device.cpp"
    amend(client,
          """  UID currentUID = 0;
  {
    ClientMessage c(Commands::IDirect3DDevice9Ex_SetTexture, getId());
    currentUID = c.get_uid();
    c.send_many(Stage, (uint32_t) pD3DObject);
  }
  WAIT_FOR_OPTIONAL_SERVER_RESPONSE("SetTexture()", D3DERR_INVALIDCALL, currentUID);""",
          """  UID currentUID = 0;
  {
    static const bool m74ClientNativeTexture=[] {
      char flag[4]{};
      return GetEnvironmentVariableA("LDB_M74_TEXTURE_V4",flag,sizeof(flag))==1
        && flag[0]=='1';
    }();
    if(m74ClientNativeTexture) {
      // Original two DWORD payload, same UID and response semantics.
      // Nothing about the game-visible COM state cache is modified.
      if(DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetTexture,
          getId(),std::array<uint32_t,2>{Stage,(uint32_t)pD3DObject},
          currentUID)!=Result::Success)
        return D3DERR_DEVICELOST;
    } else {
      ClientMessage c(Commands::IDirect3DDevice9Ex_SetTexture, getId());
      currentUID = c.get_uid();
      c.send_many(Stage, (uint32_t) pD3DObject);
    }
  }
  WAIT_FOR_OPTIONAL_SERVER_RESPONSE("SetTexture()", D3DERR_INVALIDCALL, currentUID);""")

    server = UTIL.parent / "server/main.cpp"
    # A Native SetTexture with no subsequent Draw (e.g. unbind after the
    # frame) cannot enter v4's Draw-bearing prefix. It MUST still execute once
    # through the existing native scalar fallback, not poison the reader.
    amend(server,
          "} else if(command==Commands::IDirect3DDevice9Ex_DrawPrimitive) {",
          """} else if(command==Commands::IDirect3DDevice9Ex_SetTexture) {
        IDirect3DBaseTexture9* texture=nullptr;
        if(a[1]) {
          const auto it=gpD3DResources.find(a[1]);
          if(it==gpD3DResources.end()||!it->second)return false;
          texture=(IDirect3DBaseTexture9*)it->second;
        }
        hr=l4d2_api_wait::backend([&]() {
          return device->SetTexture(a[0],texture);
        });
      } else if(command==Commands::IDirect3DDevice9Ex_DrawPrimitive) {""")
    amend(server, '#include "ipc_full/c53_host_resource_snapshot.h"',
          '#include "ipc_full/c53_host_resource_snapshot.h"\n'
          '#include "ipc_full/c61_bridge_receiver_contract.h"\n'
          '#include "ipc_full/c74_host_texture_snapshot.h"')
    amend(server, "      bool c54BoundResources=false;",
          "      bool m74BoundTexture=false;\n      bool c54BoundResources=false;")
    amend(server, "        if(!ldb_c51::compatible(receiver))return 0;",
          """        // Query the independent v4 export only under a separate experimental
        // flag. Never reinterpret a v4 struct as a v3 receiver.
        static const bool m74Requested=[] {
          char flag[4]{};
          return GetEnvironmentVariableA("LDB_M74_TEXTURE_V4",flag,sizeof(flag))==1
            && flag[0]=='1';
        }();
        static const auto m74Query=ghModule?
          reinterpret_cast<ldb_c61::QueryV4>(
            GetProcAddress(ghModule,"LdbDxvkQueryTextureDrawBatchV4")):nullptr;
        const auto* m74Receiver=m74Query?
          m74Query(ldb_c61::Abi,ldb_c61::Fingerprint):nullptr;
        const bool m74Active=m74Requested && ldb_c61::compatible(m74Receiver);
        // Missing optional v4 DLL/export returns to the untouched scalar
        // Host handler BEFORE any record is executed. Never replay partial.
        if(m74Requested && !m74Active)return 0;
        if(!m74Active && !ldb_c51::compatible(receiver))return 0;""")
    amend(server,
          """        ldb_c53::Snapshot snapshot{};
        if(!ldb_c53::build(blockBytes,byteCount,count,gpD3DResources,
                           gpD3DVertexShaders,gpD3DPixelShaders,snapshot))
          return 0; // Complete preflight rejection: scalar fallback.""",
          """        ldb_c53::Snapshot snapshot{};
        const bool m74Built=m74Active?
          ldb_m74::build(blockBytes,byteCount,count,gpD3DResources,
                         gpD3DVertexShaders,gpD3DPixelShaders,snapshot):
          ldb_c53::build(blockBytes,byteCount,count,gpD3DResources,
                         gpD3DVertexShaders,gpD3DPixelShaders,snapshot);
        if(!m74Built)return 0; // Pure preflight rejection; no native effects.
        if(m74Active)
          for(uint32_t i=0;i<snapshot.count;++i)
            if(snapshot.refs[i].kind==ldb_c61::TextureKind)
              m74BoundTexture=true;""")
    amend(server,
          """        const auto status=receiver->submit(found->second,first.object,
          blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
          results.data(),results.size(),&executed);""",
          """        const auto status=m74Active?
          m74Receiver->submit(found->second,first.object,
            blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
            results.data(),results.size(),&executed):
          receiver->submit(found->second,first.object,
            blockBytes,byteCount,count,snapshot.refs.data(),snapshot.count,
            results.data(),results.size(),&executed);""")
    # M71's v3-only and C54/C55 v3-only proof markers must NEVER be
    # credited to a v4 texture receiver, even though both bypass Host COM.
    # Keep M73's *generic native-vs-scalar* routing marker for v4 as well.
    amend(server,
          "if(m71Receipt && c54BoundResources)",
          "if(m71Receipt && c54BoundResources && !m74BoundTexture)")
    amend(server,
          "if(c54Receipt && c54BoundResources &&",
          "if(c54Receipt && c54BoundResources && !m74BoundTexture &&")
    amend(server,
          "if(c55Receipt && c54BoundResources &&",
          "if(c55Receipt && c54BoundResources && !m74BoundTexture &&")
    # M79: this is one confirmed Draw record, not a Native batch.
    # Two texture Draws may legally coalesce into one v4 receiver prefix;
    # a once-per-prefix marker undercounts executed Draws.
    amend(server,
          """          const auto* body=blockBytes+cursor+sizeof(h);
          const auto command=static_cast<Commands::D3D9Command>(h.opcode);""",
          """          const auto* body=blockBytes+cursor+sizeof(h);
          const auto command=static_cast<Commands::D3D9Command>(h.opcode);
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
          if(m74BoundTexture &&
             (command==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
              command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive))
            Logger::info(gC55RealHostResetSeen.load(std::memory_order_acquire)
              ? "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
              : "M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED");
#endif""")

    h=UTIL / "ipc_full/c74_host_texture_snapshot.h"
    contract=UTIL / "ipc_full/c61_bridge_receiver_contract.h"
    for target,source in ((h,SRC/"c74_host_texture_snapshot.h"),
                          (contract,SRC/"c61_bridge_receiver_contract.h")):
        if target.exists():
            raise RuntimeError("M74 refuses duplicate Host header " + str(target))
        shutil.copyfile(source,target)
        rel=target.relative_to(ROOT).as_posix()
        manifest[rel]={"before":hashlib.sha256(b"").hexdigest(),
                       "after":hashlib.sha256(target.read_bytes()).hexdigest()}
        changed[rel]=manifest[rel]
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
        json.dumps(changed,indent=2)+"\n",encoding="utf-8")
    print("M74_REAL_HOST_OPTIONAL_V4_TEXTURE_RESOURCE_DRAW_OVERLAY_PASS",len(changed))


if __name__=="__main__":
    main()

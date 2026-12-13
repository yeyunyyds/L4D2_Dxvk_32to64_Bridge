#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Inject *actual* Host D3D9 VB/IB/Tex Create and Destroy and Reset guards.
AFTER M105 original Host V2 source staging. Default-off and no live game bind.
No second queue or extra wire. The original Host COM resource handlers are
changed only in the disposable pinned prepared DXVK-Remix source tree.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT,UTIL,once

SRC=ROOT/"experiments/ipc-3.0/direct-span"
HOST=UTIL.parent/"server/main.cpp"
DEST=UTIL/"ipc_full"
PREV=ROOT/"work/m105-host-original-head-v2-overlay.json"
OUT=ROOT/"work/m105-original-resource-callsites-overlay.json"
HEADER="m105_original_host_resource_callsites.h"
BLOB="1c8dcf42e257ab3ceeda97af7a755c13496140c7"
WITNESS="m105_original_control_uid_witness.h"
WITNESS_BLOB="f76f9c05d5796f563bb024cdc00f0a2d9c09106c"
SENDER="m105_original_host_reply_sender.h"
SENDER_BLOB="84dba4881cc934ca49769afd75307e2604199253"
SESSION="m105_original_host_session_bundle.h"
SESSION_BLOB="667eb3d7adb19f2f7fef641faa45cb9882f70f86"
GUARD='#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK'
def sha(v):return hashlib.sha256(v).hexdigest()
def gitblob(v):
 return hashlib.sha1(b"blob "+str(len(v)).encode()+b"\0"+v).hexdigest()
def main():
 manifest=json.loads(PREV.read_text("utf-8"))
 key=HOST.relative_to(ROOT).as_posix()
 old=HOST.read_bytes()
 if manifest["source_sha"][key]["after"]!=sha(old):
  raise RuntimeError("M105 Host original queue-gate source drift")
 if manifest["host_v2_binding_in_game"] or manifest["game_resource_lifecycle_registered"] or manifest["runtime_compiled_by_default"]:
  raise RuntimeError("M105 Host resource injection refuses active game")
 header=(SRC/HEADER).read_bytes().replace(b"\r\n",b"\n")
 if gitblob(header)!=BLOB:
  raise RuntimeError("M105 Host Original Resource Hook blob drift")
 target=DEST/HEADER
 if target.exists():raise RuntimeError("M105 Host original resource hook duplicate")
 target.write_bytes(header)
 sender=(SRC/SENDER).read_bytes().replace(b"\r\n",b"\n")
 if gitblob(sender)!=SENDER_BLOB:
  raise RuntimeError("M105 original Host reply publisher blob drift")
 sender_target=DEST/SENDER
 if sender_target.exists():raise RuntimeError("M105 Host sender duplicate")
 sender_target.write_bytes(sender)
 witness=(SRC/WITNESS).read_bytes().replace(b"\r\n",b"\n")
 if gitblob(witness)!=WITNESS_BLOB:
  raise RuntimeError("M105 original Client command UID witness source drift")
 witness_target=DEST/WITNESS
 if witness_target.exists():raise RuntimeError("M105 Host witness duplicate")
 witness_target.write_bytes(witness)
 bundle=(SRC/SESSION).read_bytes().replace(b"\r\n",b"\n")
 if gitblob(bundle)!=SESSION_BLOB:
  raise RuntimeError("M105 Host original authenticated session bundle drift")
 bundle_target=DEST/SESSION
 if bundle_target.exists():raise RuntimeError("M105 Host bundle duplicate")
 bundle_target.write_bytes(bundle)
 s=old.decode("utf-8")
 s=once(s,'#include "ipc_full/m105_host_ordered_v2_runtime.h"',
    '#include "ipc_full/m105_host_ordered_v2_runtime.h"\n'
    '#include "ipc_full/m105_original_host_resource_callsites.h"\n'
    '#include "ipc_full/m105_original_host_reply_sender.h"\n'
    '#include "ipc_full/m105_original_host_session_bundle.h"')
 for name,kind in (
     ("pTexture","Texture2D"),
     ("pVertexBuffer","VertexBuffer"),
     ("pIndexBuffer","IndexBuffer")):
  # Match only the real resource-table assignment; C50/C53 may have
  # legitimately rewritten response macros, which must remain preserved.
  original=f"          gpD3DResources[pHandle] = {name};"
  replacement=(original+"\n"
    +GUARD+"\n"
    +f"          const auto m105Created=ldb_m105_host_runtime::onOriginalCreated(\n"
    +f"              pD3DDeviceHandle,pHandle,ldb_m100::Kind::{kind},\n"
    +f"              {name},currentUID);\n"
    +"          if(m105Created==ldb_m105_host_runtime::OriginalLifetimeResult::StopNoReplay) {\n"
    +"            done=true;break; // no legacy replay after S3 side effects\n"
    +"          }\n"
    +"          if(m105Created==ldb_m105_host_runtime::OriginalLifetimeResult::ExtendedReceiptSent)\n"
    +"            break; // authenticated reply already sent; no duplicate HRESULT\n"
    +"#endif")
  s=once(s,original,replacement)
 for name,iface in (
     ("pTexture","IDirect3DTexture9"),
     ("pVertexBuffer","IDirect3DVertexBuffer9"),
     ("pIndexBuffer","IDirect3DIndexBuffer9")):
  original=(f"        const auto& {name} = ({iface}*) gpD3DResources[pHandle];\n"
            f"        safeDestroy({name}, pHandle);")
  replacement=(f"        const auto& {name} = ({iface}*) gpD3DResources[pHandle];\n"
    +GUARD+"\n"
    +"        if(ldb_m105_host_runtime::onOriginalRetired(pHandle,currentUID)==\n"
    +"           ldb_m105_host_runtime::OriginalLifetimeResult::StopNoReplay) {\n"
    +"          done=true;break; // keep COM live if verified S3 retire failed\n"
    +"        }\n"
    +"#endif\n"
    +f"        safeDestroy({name}, pHandle);")
  s=once(s,original,replacement)
 # Original lifecycle hint is appended as a size-prefixed blob to the SAME
 # original DeviceBridge Command AFTER the game's existing argument payload.
 # The Host consumes it only if M's authenticated single-stream ingress was
 # actually installed. No extra command or second queue.
 for suffix,kind in (("Texture","Texture2D"),
                     ("VertexBuffer","VertexBuffer"),
                     ("IndexBuffer","IndexBuffer")):
  anchor=f"      case IDirect3DDevice9Ex_Create{suffix}:\n"
  start=s.index(anchor)
  end=s.index("      case ",start+len(anchor))
  section=s[start:end]
  observed=(GUARD+"\n"
    "        if(ldb_m105_host_runtime::originalCreateHintRequired(pD3DDeviceHandle)) {\n"
    "          void* m105Raw=nullptr;\n"
    "          const auto m105Bytes=DeviceBridge::get_data(&m105Raw);\n"
    "          if(!ldb_m105_host_runtime::observeOriginalControlHint(\n"
    f"             currentUID,pHandle,ldb_m100::Kind::{kind},\n"
    "             ldb_m105_control::Event::Create,m105Raw,m105Bytes)) {\n"
    "            done=true;break;\n"
    "          }\n"
    "        }\n"
    "#endif\n")
  # The LDB CreateTexture source has already been transformed into
  # TextureRequest::read2D and has NO old PULL_HND; its "pHandle" is
  # decoded by that source. VB/IB still use the old PULL_HND macro.
  oldTail=("        const auto Pool = static_cast<D3DPOOL>(request.pool);\n"
           if suffix=="Texture" else "        PULL_HND(pHandle);\n")
  section=once(section,oldTail,oldTail+observed)
  s=s[:start]+section+s[end:]
 for prefix,kind in (("IDirect3DTexture9","Texture2D"),
                     ("IDirect3DVertexBuffer9","VertexBuffer"),
                     ("IDirect3DIndexBuffer9","IndexBuffer")):
  anchor=f"      case {prefix}_Destroy:\n"
  start=s.index(anchor);end=s.index("      case ",start+len(anchor))
  section=s[start:end]
  observed=(GUARD+"\n"
    "        if(ldb_m105_host_runtime::originalRetireHintRequired(pHandle)) {\n"
    "          void* m105Raw=nullptr;\n"
    "          const auto m105Bytes=DeviceBridge::get_data(&m105Raw);\n"
    "          if(!ldb_m105_host_runtime::observeOriginalControlHint(\n"
    f"              currentUID,pHandle,ldb_m100::Kind::{kind},\n"
    "              ldb_m105_control::Event::Retire,m105Raw,m105Bytes)) {\n"
    "            done=true;break;\n"
    "          }\n"
    "        }\n"
    "#endif\n")
  section=once(section,"        GET_HND(pHandle);\n",
               "        GET_HND(pHandle);\n"+observed)
  s=s[:start]+section+s[end:]
 # The experimental original Client ALWAYS waits for a reply on all
 # authenticated Create requests, including a failed backend D3D9 Create.
 # Existing vanilla/LDB replies may be configured OPTIONAL. Force the
 # real original UID-correlated HRESULT on failure ONLY for armed M105,
 # without adding a fake token or duplicating the existing response.
 for suffix in ("Texture","VertexBuffer","IndexBuffer"):
  anchor=f"      case IDirect3DDevice9Ex_Create{suffix}:\n"
  start=s.index(anchor);end=s.index("      case ",start+len(anchor))
  section=s[start:end]
  legacy="        SEND_OPTIONAL_CREATE_FUNCTION_SERVER_RESPONSE(hresult, currentUID);"
  forced=(GUARD+"\n"
    "        if(ldb_m105_host_runtime::originalCreateHintRequired(pD3DDeviceHandle) && FAILED(hresult)) {\n"
    "          ServerMessage response(Commands::Bridge_Response,currentUID);\n"
    "          response.send_data(hresult);\n"
    "          break; // original source consumes HRESULT without a token\n"
    "        }\n"
    "#endif\n"+legacy)
  section=once(section,legacy,forced)
  s=s[:start]+section+s[end:]
 for op in ("Reset","ResetEx"):
  original=(f"      case IDirect3DDevice9Ex_{op}:\n"
            "      {\n"
            "        GET_RES(pD3DDevice, gpD3DDevices);")
  replacement=(f"      case IDirect3DDevice9Ex_{op}:\n"
    "      {\n"
    "        GET_RES(pD3DDevice, gpD3DDevices);\n"
    +GUARD+"\n"
    +"        if(ldb_m105_host_runtime::originalResetMustStop(pD3DDeviceHandle)) {\n"
    +"          done=true;break; // cannot re-use old epoch until new handshake\n"
    +"        }\n"
    +"#endif")
  s=once(s,original,replacement)
 HOST.write_text(s,encoding="utf-8",newline="\n")
 OUT.write_text(json.dumps({
    "schema":"ldb.ipc3.m105.original-game-resource-callsites.sourceonly.v1",
    "real_original_host_vb_ib_tex_create_hook_count":3,
    "real_original_host_create_failure_forced_uid_replies":3,
    "authenticated_host_v2_session_bundle_staged":True,
    "authenticated_host_v2_session_installed_in_game":False,
    "real_original_host_vb_ib_tex_retire_hook_count":3,
    "real_reset_epoch_guards":2,
    "original_resource_hint_is_scoped_per_device":True,
    "original_retire_hint_requires_registered_resource":True,
    "unrelated_legacy_device_reset_unblocked":True,
    "original_create_ordinal_hint_readers":3,
    "original_retire_ordinal_hint_readers":3,
    "same_original_fifo_uid_witness":True,
    "original_uid_ordinal_required":True,
    "authenticated_client_reply_required":True,
    "real_game_endpoint_installed":False,
    "real_game_client_create_reply_hooked":False,
    "runtime_default_off":True,
    "source_sha":{key:{"before":sha(old),"after":sha(HOST.read_bytes())},
       target.relative_to(ROOT).as_posix():{"before":None,"after":sha(header)},
       sender_target.relative_to(ROOT).as_posix():{"before":None,"after":sha(sender)},
       witness_target.relative_to(ROOT).as_posix():{"before":None,"after":sha(witness)},
       bundle_target.relative_to(ROOT).as_posix():{"before":None,"after":sha(bundle)}},
    "source_git_blob":BLOB,
 },indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print("M105_ACTUAL_HOST_CREATE_RETIRE_RESET_SOURCE_HOOKS_STAGED_PASS"
       " create=3 retire=3 reset=2 endpoint=none default_off=1")
if __name__=="__main__":main()

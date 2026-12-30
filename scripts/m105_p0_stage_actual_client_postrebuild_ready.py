#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 P0: source-lock and patch ACTUAL prepared original game Client32
Reset/ResetEx rebuild readiness (S2 #140 defect) in the disposable C53 tree.

NEVER change patches/l4d2-bridge.patch, shipping/stable source or the
original x86 Writer's post-backend one-way reopening sequence. Only
compile-gated experimental Client32 sees this narrow readiness fix.
Backend Reset S_OK / local object non-null does NOT attest that the
real original Host processed new Link or that DWM pixels changed.
"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PATCH=ROOT/"patches/l4d2-bridge.patch"
HEADER=ROOT/".deps/dxvk-remix/bridge/src/util/device_reset.h"
DEVICE=ROOT/".deps/dxvk-remix/bridge/src/client/d3d9_device.cpp"
PREV=ROOT/"work/m105-original-create-device-activation-overlay.json"
OUT=ROOT/"work/m105-p0-client-postrebuild-ready-fence.json"
SCHEMA="ldb.m105.p0.actual-original-client32-reset-postrebuild-readiness.v1"
PINNED={
  "scripts/prepare_m105_original_create_device_runtime.py":"207911aaa3b10fc3d2241b992b3e725f7b553839",
}
GUARD=("#if defined(REMIX_BRIDGE_CLIENT) && "
       "defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && "
       "LDB_M105_EXPERIMENTAL_QUEUE_HOOK")
HEADER_ANCHOR="    commit();\n    m_ready.store(true);\n    return result;"
HEADER_MARK="M105_CLIENT_POSTREBUILD_TRANSPORT_FAILURE_FENCE"
CLIENT_MARK="M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE"
CLIENT_SOURCE="    initImplicitObjects(presParam);"
METHODS=("Reset","ResetEx")

def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def replace_once(src,old,new):
    if src.count(old)!=1:
        raise RuntimeError("actual original Client Reset source anchor drift count=%d: %s"%
                           (src.count(old),old[:120]))
    return src.replace(old,new,1)

def original_patch_header(patch):
    prefix=("diff --git a/bridge/src/util/device_reset.h "
            "b/bridge/src/util/device_reset.h\n")
    if patch.count(prefix)!=1:raise RuntimeError("pinned actual original LDB ClientState diff missing")
    section=patch.split(prefix,1)[1].split("\ndiff --git ",1)[0]
    if "new file mode 100644" not in section:
        raise RuntimeError("actual ClientState header source not a new file diff")
    added=[line[1:] for line in section.splitlines()
           if line.startswith("+") and not line.startswith("+++")]
    head="\n".join(added)+"\n"
    if (head.count("class ClientState {")!=1 or
        head.count(HEADER_ANCHOR)!=1 or
        head.count("No queue read/pop is allowed")!=1):
        raise RuntimeError("actual LDB ClientState original header unexpectedly changed")
    return head

def patch_header(h):
    if HEADER_MARK in h:raise RuntimeError("duplicate original x86 ClientState stage")
    before="  bool ready() const { return m_ready.load(); }"
    after=(
      "  bool ready() const {\n"
      +GUARD+"\n"
      "    return m_ready.load() && !m_transportFailed.load();\n"
      "#else\n"
      "    return m_ready.load();\n"
      "#endif\n"
      "  }")
    h=replace_once(h,before,after)
    rebuilt=(
      "    commit();\n"
      +GUARD+"\n"
      "    // The original void Client implicit rebuild callback may signal a\n"
      "    // Bridge error while emitting new Link commands. A backend Reset\n"
      "    // S_OK alone is NOT a completed Client rebuild.\n"
      "    if(transportFailed()) {\n"
      "      m_ready.store(false);\n"
      "      return D3DERR_DEVICELOST;\n"
      "    }\n"
      "#endif\n"
      "    m_ready.store(true);\n"
      +GUARD+"\n"
      "    // Close the immediately-after-ready concurrent failure window.\n"
      "    // This is local state only; it does not assert Host Link ACK.\n"
      "    if(transportFailed()) {\n"
      "      m_ready.store(false);\n"
      "      return D3DERR_DEVICELOST;\n"
      "    }\n"
      "#endif\n"
      "    return result;")
    h=replace_once(h,HEADER_ANCHOR,rebuilt)
    if (h.count(GUARD)!=3 or
        h.count("return D3DERR_DEVICELOST;")<3 or
        h.count("m_ready.store(true);")!=1 or
        h.count("commit();")!=1):
        raise RuntimeError("original Client state mutex-free postbuild failure guard incorrect")
    # Marker only in a comment: compiler emitted code is the two checks.
    h=replace_once(h,"    // Bridge error while emitting new Link commands. A backend Reset\n",
      "    // "+HEADER_MARK+": Bridge error while emitting new Link commands. A backend Reset\n")
    return h

def patch_device(src):
    if CLIENT_MARK in src:raise RuntimeError("duplicate M105 actual Reset/ResetEx rebuild gate")
    for method in METHODS:
        anchor="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::%s("%method
        if src.count(anchor)!=1:
            raise RuntimeError("original Client %s D3D9 method ambiguous"%method)
        first=src.index(anchor)
        following="template<bool EnableSync>"
        end=src.find(following,first+len(anchor))
        if end<0:raise RuntimeError("original Client %s function bound lost"%method)
        section=src[first:end]
        for text in (
           CLIENT_SOURCE,
           '  return m_resetState.complete(result, [&]() {',
           'm105CompleteOriginalBackendResetAfterReply('
        ):
            if section.count(text)!=1:
                raise RuntimeError("original actual Client %s Reset/ResetEx link+writer binding drift: %s"%(method,text))
        source=(
          CLIENT_SOURCE+"\n"
          +GUARD+"\n"
          "    if(m105ResetBackendExpected) {\n"
          "      // Only after releasing old local objects and issuing all\n"
          "      // actual new Link commands.  This verifies Client-local\n"
          "      // wrappers, NEVER an authenticated Host Link receipt.\n"
          "      const bool m105LocalImplicitRebuilt=\n"
          "        m_pSwapchain!=nullptr && m_pImplicitRenderTarget!=nullptr &&\n"
          "        (!presParam.EnableAutoDepthStencil || m_pImplicitDepthStencil!=nullptr);\n"
          "      const bool m105SourceStillLive=\n"
          "        gbBridgeRunning.load(std::memory_order_acquire) &&\n"
          "        DeviceBridge::healthy() &&\n"
          "        !m_resetState.transportFailed();\n"
          "      if(!m105LocalImplicitRebuilt || !m105SourceStillLive) {\n"
          "        m_resetState.failTransport();\n"
          "        ldb_m105_client_lifecycle::poison();\n"
          "      }\n"
          "      Logger::info(\""+CLIENT_MARK+" method="+method+
          " local_implicit_built=\"+\n"
          "         std::to_string(uint32_t(m105LocalImplicitRebuilt))+\n"
          "         \" source_alive=\"+std::to_string(uint32_t(m105SourceStillLive))+\n"
          "         \" backend_s_ok_not_host_link_ack=1 game_pixels=0\");\n"
          "    }\n"
          "#endif")
        if section.count("m105ResetBackendExpected")<3:
            raise RuntimeError("actual original Client %s M105 writer-before-rebuild source missing"%method)
        section=replace_once(section,CLIENT_SOURCE,source)
        src=src[:first]+section+src[end:]
    if (src.count(CLIENT_MARK)!=2 or
        src.count("m105CompleteOriginalBackendResetAfterReply(")!=2 or
        src.count("requestResetDrainOnOriginalQueue<DeviceBridge>")!=2 or
        src.count("m105LocalImplicitRebuilt=")!=2 or
        src.count("m_resetState.failTransport();")<2 or
        src.count("m_pImplicitDepthStencil!=nullptr")!=2 or
        src.count("DeviceBridge::healthy()")<2):
        raise RuntimeError("actual original Client32 both Reset and ResetEx guard integrity failed")
    return src

def main():
    from pscs_baseline import patch_blob
    pinned = {**PINNED, "patches/l4d2-bridge.patch": patch_blob(ROOT)}
    for rel,expected in pinned.items():
        raw=(ROOT/rel).read_bytes().replace(b"\r\n",b"\n")
        if blob(raw)!=expected:raise RuntimeError("strict genuine original Client source SHA drift: "+rel)
    receipt=json.loads(PREV.read_text("utf-8"))
    if (receipt.get("schema")!="ldb.ipc3.m105.original-create-device-same-fifo-hello-v1" or
        not receipt.get("default_legacy") or
        receipt.get("reset_protocol_runtime_gameplay_enabled") or
        receipt.get("host_stop_witness_positive_gate_enabled")):
        raise RuntimeError("original game activation branch unexpectedly positive")
    client_key=DEVICE.relative_to(ROOT).as_posix()
    h_before=HEADER.read_bytes().replace(b"\r\n",b"\n")
    d_before=DEVICE.read_bytes().replace(b"\r\n",b"\n")
    if (h_before.decode("utf-8")!=original_patch_header(PATCH.read_text("utf-8")) or
        sha(d_before)!=receipt.get("source_sha",{}).get(client_key,{}).get("after")):
        raise RuntimeError("prepared ORIGINAL game Client32 source not exactly pinned")
    h_after=patch_header(h_before.decode("utf-8")).encode("utf-8")
    d_after=patch_device(d_before.decode("utf-8")).encode("utf-8")
    HEADER.write_bytes(h_after)
    DEVICE.write_bytes(d_after)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "full_original_game_client32_source_patched":True,
      "original_game_client_executable_launched":False,
      "original_bridge_patch_unchanged":True,
      "M105_compile_guard_only":True,
      "original_writer_reopens_before_new_implicit_link_commands":True,
      "actual_ClientState_rejects_detected_failure_during_commit":True,
      "actual_Reset_and_ResetEx_verify_local_implicit_wrappers":True,
      "postbuild_client_local_only_no_host_link_receipt":True,
      "real_game_moving_pixels":False,
      "original_host_reset_positive_gate_default_off":True,
      "source_sha256":{
        HEADER.relative_to(ROOT).as_posix():{"before":sha(h_before),"after":sha(h_after)},
        client_key:{"before":sha(d_before),"after":sha(d_after)}
      },
      "pinned_original_source_git_blobs":pinned
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_ACTUAL_GAME_CLIENT32_RESET_RESETEX_POSTREBUILD_READY_GUARD_STAGED_PASS"
      " post_commit_transport_failclosed=1 local_implicit_objects=1"
      " old_writer_restore_untouched=1 host_link_ack_proven=0"
      " actual_game_run=0 default_reset_on=0")

if __name__=="__main__":
    main()

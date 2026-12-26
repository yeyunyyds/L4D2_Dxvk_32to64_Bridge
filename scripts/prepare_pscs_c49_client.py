#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C49 opt-in read-only Client shader overlap telemetry (PSCS Native).

Apply AFTER native overlay and BEFORE native source receipt; no packet is
deleted, coalesced, delayed, or given a different UID/HRESULT.
"""
from pathlib import Path
import hashlib
import json
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

BRIDGE=UTIL.parent.parent
SOURCE=ROOT/"experiments/ipc-3.0/core/c49_shader_overlap.h"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/pscs-c49-observer"
FLAG="LDB_PSCS_C49_AUDIT"

def overlay():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    edits={}
    def put(path:Path,new:str):
        rel=path.relative_to(ROOT).as_posix()
        old=path.read_text(encoding="utf-8") if path.exists() else ""
        digest=hashlib.sha256(old.encode()).hexdigest()
        if rel in manifest and manifest[rel]["after"]!=digest:
            raise RuntimeError("C49 refuses mismatched Native prepared source: "+rel)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(new,encoding="utf-8",newline="\n")
        newhash=hashlib.sha256(new.encode()).hexdigest()
        manifest[rel]={"before":manifest[rel]["before"] if rel in manifest else digest,
                       "after":newhash}
        edits[rel]=manifest[rel]
    h=UTIL/"ipc_full/c49_shader_overlap.h"
    if h.exists():raise RuntimeError("C49 audit header already exists")
    put(h,SOURCE.read_text(encoding="utf-8"))

    p=UTIL/"util_bridgecommand.h";s=p.read_text(encoding="utf-8")
    s=once(s,'#include "ipc_full/c39_native_observer.h"\n#endif',
      '#include "ipc_full/c39_native_observer.h"\n#endif\n'
      '#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT\n'
      '#include "ipc_full/c49_shader_overlap.h"\n#endif')
    s=once(s,"  static void apiEntry();",r"""  static void apiEntry();
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
  static pscs_experiment::C49ShaderOverlap& c49Overlap() {
    static pscs_experiment::C49ShaderOverlap instance;
    return instance;
  }
#endif""")
    s=once(s,"    const auto uid=static_cast<uint32_t>(s_cmdUID);uidOut=uid;",
      """    const auto uid=static_cast<uint32_t>(s_cmdUID);uidOut=uid;
#if defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
    c49Overlap().begin(uid);
#endif""")
    s=once(s,'    if(!ok)reportFault("native-submit",static_cast<uint32_t>(c),uid);',
      r'''    if(!ok)reportFault("native-submit",static_cast<uint32_t>(c),uid);
#if defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
    // Same writer mutex and UID order as generic Command destructor.
    const bool draw=(c==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
                     c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive);
    c49Overlap().complete(uid,ok,false,draw,!draw);
#endif''')
    put(p,s)

    p=UTIL/"util_bridgecommand.cpp";s=p.read_text(encoding="utf-8")
    s=once(s,"    m_exceptionContext.setUid(s_cmdUID);",
      r'''    m_exceptionContext.setUid(s_cmdUID);
#if defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
    if constexpr(std::is_same<BridgeId,::BridgeId::Device>::value)
      c49Overlap().begin(static_cast<uint32_t>(s_cmdUID));
#endif''')
    s=once(s,"DECL_COMMAND_FUNC(, ~Command) {",
      r'''DECL_COMMAND_FUNC(,~Command) {
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
  bool c49Finished=false;
#endif''')
    s=once(s,"    finish();\n    if (m_status != Result::Success) {",
      r'''    finish();
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
    c49Finished=true;
#endif
    if (m_status != Result::Success) {''')
    s=once(s,"#ifdef REMIX_BRIDGE_CLIENT\n  ++s_cmdUID;\n  s_commandOwned = false;\n  if (m_locked) {",
      r'''#ifdef REMIX_BRIDGE_CLIENT
#if defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
  if constexpr(std::is_same<BridgeId,::BridgeId::Device>::value) {
    // Constructor failure may not own the writer mutex. C49 is only an
    // observer, so skip instead of touching shared counters without ownership.
    if (m_locked) {
    // The shader payload was already recorded inside SetShaderConst while
    // this same Command owned the writer mutex; no double count here.
    const bool shader=
      m_command==Commands::IDirect3DDevice9Ex_SetVertexShaderConstantF ||
      m_command==Commands::IDirect3DDevice9Ex_SetVertexShaderConstantI ||
      m_command==Commands::IDirect3DDevice9Ex_SetVertexShaderConstantB ||
      m_command==Commands::IDirect3DDevice9Ex_SetPixelShaderConstantF ||
      m_command==Commands::IDirect3DDevice9Ex_SetPixelShaderConstantI ||
      m_command==Commands::IDirect3DDevice9Ex_SetPixelShaderConstantB;
    const bool draw=
      m_command==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
      m_command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive;
    const bool neutral=
      m_command==Commands::IDirect3DDevice9Ex_SetRenderState ||
      m_command==Commands::IDirect3DDevice9Ex_SetSamplerState ||
      m_command==Commands::IDirect3DDevice9Ex_SetTexture ||
      m_command==Commands::IDirect3DDevice9Ex_SetStreamSource ||
      m_command==Commands::IDirect3DDevice9Ex_SetIndices ||
      m_command==Commands::IDirect3DDevice9Ex_SetVertexShader ||
      m_command==Commands::IDirect3DDevice9Ex_SetPixelShader;
    auto& audit=c49Overlap();
    audit.complete(static_cast<uint32_t>(s_cmdUID),(c49Finished && m_status == Result::Success),
                   shader,draw,neutral);
    const auto& strict=audit.strict();
    const auto& upper=audit.drawOnly();
    if(strict.shaderCalls && (strict.shaderCalls&((1ull<<18)-1))==0 &&
       shader) {
      try {
        Logger::info(format_string(
          "LDB C49 read-only shader writes=%llu registers=%llu bytes=%llu strict_full=%llu strict_regs=%llu draw_upper_full=%llu draw_upper_regs=%llu draws=%llu strict_fences=%llu soft=%llu uid_gaps=%llu failed=%llu invalid=%llu",
          (unsigned long long)strict.shaderCalls,
          (unsigned long long)strict.registerWrites,
          (unsigned long long)strict.observedBytes,
          (unsigned long long)strict.fullCallOverwrites,
          (unsigned long long)strict.overwrittenRegisterWrites,
          (unsigned long long)upper.fullCallOverwrites,
          (unsigned long long)upper.overwrittenRegisterWrites,
          (unsigned long long)strict.draws,
          (unsigned long long)strict.barriers,
          (unsigned long long)strict.softBarriers,
          (unsigned long long)strict.uidGaps,
          (unsigned long long)strict.failed,
          (unsigned long long)strict.invalid));
      } catch (...) { /* telemetry must never affect the game */ }
    }
    }
  }
#endif
  ++s_cmdUID;
  s_commandOwned = false;
  if (m_locked) {''')
    put(p,s)

    p=BRIDGE/"src/client/d3d9_device.cpp";s=p.read_text(encoding="utf-8")
    original='#define SetShaderConst(func, StartRegister, pConstantData, Count, size, currentUID) \\'
    prefix=r'''#if defined(LDB_PSCS_C49_AUDIT) && LDB_PSCS_C49_AUDIT
#define LDB_C49_SHADER_NOTE(func, first, count, bytes) \
  do { try { DeviceBridge::c49Overlap().shader(static_cast<uint32_t>(getId()), \
    #func,static_cast<uint32_t>(first),static_cast<uint32_t>(count), \
    static_cast<uint32_t>(bytes)); } \
    catch (...) { DeviceBridge::c49Overlap().barrier(); } } while(0)
#else
#define LDB_C49_SHADER_NOTE(func, first, count, bytes) do {} while(0)
#endif

'''
    s=once(s,original,prefix+original)
    s=once(s,'    currentUID = c.get_uid(); \\\n    if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; } \\\n  }',
      '    currentUID = c.get_uid(); \\\n'
      '    LDB_C49_SHADER_NOTE(func, StartRegister, Count, size); \\\n'
      '    if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; } \\\n  }')
    put(p,s)

    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(edits,indent=2)+"\n",encoding="utf-8")
    print("C49_CLIENT_READ_ONLY_SHADER_OVERLAP_OVERLAY_PASS",len(edits))

if __name__=="__main__":
    overlay()

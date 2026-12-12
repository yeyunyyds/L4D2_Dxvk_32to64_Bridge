#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 FR3: source-locked, opt-in x86-only real Client counts-only overlay.

Apply AFTER the original PSCS Native overlay and BEFORE freezing its native
source hash receipt. Neither original UID allocation nor delivery/return path
is changed. New code is compiled only with LDB_PSCS_S2_READ_ONLY_AUDIT=1.
"""
from pathlib import Path
import hashlib
import json
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

BRIDGE=UTIL.parent.parent
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/s2-fr3-real-client"
FLAG="LDB_PSCS_S2_READ_ONLY_AUDIT"


def install():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    before_sha={}
    edits={}
    def put(path: Path, replacement: str, native: bool=True):
        relative=path.relative_to(ROOT).as_posix()
        original=path.read_text(encoding="utf-8") if path.exists() else ""
        before=hashlib.sha256(original.encode("utf-8")).hexdigest()
        # Some unchanged upstream TUs are not tracked by the Native overlay
        # manifest. Verify any previously instrumented TUs, but allow and
        # then source-lock an otherwise untouched original TU as C49 does.
        if native and relative in manifest and manifest[relative]["after"]!=before:
            raise RuntimeError("FR3 Native prepared file drift: "+relative)
        if original==replacement:
            raise RuntimeError("FR3 no-op overlay: "+relative)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(replacement,encoding="utf-8",newline="\n")
        after=hashlib.sha256(replacement.encode("utf-8")).hexdigest()
        if native:
            if relative in manifest:
                manifest[relative]["after"]=after
            else:
                manifest[relative]={"before":before,"after":after}
        edits[relative]={"before":before,"after":after}
    # A separate FR2 source identity is carried in the FR3 receipt. C49 and
    # the bounded FR2 collector remain source dependencies, but ONLY the
    # exact-only form is instantiated in the compiled x86 Client.
    source=ROOT/"experiments/ipc-3.0/core"
    helpers=("c49_shader_overlap.h","s2_client_publication_audit.h",
             "s2_client_capture_ring.h","s2_fr3_live_hooks.h")
    for name in helpers:
        dest=UTIL/"ipc_full"/name
        if dest.exists():
            raise RuntimeError("FR3 helper already exists: "+str(dest))
        put(dest,(source/name).read_text(encoding="utf-8"),native=False)

    # All seven original game-facing API entries. The per-API counter runs
    # BEFORE the original DeviceLost or invalid argument early return.
    p=BRIDGE/"src/client/d3d9_device.cpp"
    original=p.read_text(encoding="utf-8")
    text=once(original,'#include "d3d9_device.h"',
              '#include "d3d9_device.h"\n'
              '#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n'
              '#include "../util/ipc_full/s2_fr3_live_hooks.h"\n#endif')
    methods={
        "SetVertexShaderConstantF":"VSFloat",
        "SetVertexShaderConstantI":"VSInt",
        "SetVertexShaderConstantB":"VSBool",
        "SetPixelShaderConstantF":"PSFloat",
        "SetPixelShaderConstantI":"PSInt",
        "SetPixelShaderConstantB":"PSBool",
        "SetTexture":"Texture",
    }
    for method,op in methods.items():
        signature="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::"+method+"("
        if text.count(signature)!=1:
            raise RuntimeError("FR3 actual API signature nonunique: "+method)
        start=text.index(signature)
        finish=text.index("\ntemplate<bool EnableSync>",start)
        body=text[start:finish]
        if body.count(" try {")!=1:
            raise RuntimeError("FR3 unexpected API exception boundary: "+method)
        body=body.replace(" try {",
              " try {\n#if defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n"
              "  ldb_s2_fr3::original(ldb_s2::Op::"+op+");\n"
              "#endif",1)
        if method=="SetVertexShaderConstantF":
            # The *only* currently confirmed pre-existing ShaderConstant
            # early-return dedup branch is VS Float. Do not count equal values
            # seen in other setters as successful prior Client elimination.
            early="    if (skip && !l4d2_data::enabled.load(std::memory_order_relaxed)) {"
            late="    if (skip) { return DeviceBridge::healthy() ? D3D_OK : D3DERR_DEVICELOST; }"
            if body.count(early)!=1 or body.count(late)!=1:
                raise RuntimeError("FR3 original VSFloat dedup branch drift")
            body=body.replace(early,early+"\n#if defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n"
                         "      ldb_s2_fr3::existingSkip(ldb_s2::Op::VSFloat);\n#endif",1)
            body=body.replace(late,
              "    if (skip) {\n"
              "#if defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n"
              "      ldb_s2_fr3::existingSkip(ldb_s2::Op::VSFloat);\n#endif\n"
              "      return DeviceBridge::healthy() ? D3D_OK : D3DERR_DEVICELOST; }",1)
        text=text[:start]+body+text[finish:]
    put(p,text)

    p=UTIL/"util_bridgecommand.cpp";original=p.read_text(encoding="utf-8")
    text=once(original,'#include "util_bridgecommand.h"',
        '#include "util_bridgecommand.h"\n'
        '#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n'
        '#include "ipc_full/s2_fr3_live_hooks.h"\n#endif')
    text=once(text,"DECL_COMMAND_FUNC(, ~Command) {",
        "DECL_COMMAND_FUNC(, ~Command) {\n"
        "#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n"
        "  bool fr3ActuallyFinished=false;\n"
        "  std::optional<ldb_s2::CaptureRing<2,false>::ExactCounters> fr4Snapshot;\n"
        "  ldb_s2_fr3::Checkpoint fr4Checkpoint{};\n"
        "  uint32_t fr4CheckpointUid=0, fr4CheckpointDevice=0;\n#endif")
    text=once(text,"    finish();\n    if (m_status != Result::Success) {",
        "    finish();\n"
        "#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n"
        "    fr3ActuallyFinished=true;\n#endif\n"
        "    if (m_status != Result::Success) {")
    cases="\n".join(
        "    case Commands::IDirect3DDevice9Ex_"+method+": op=ldb_s2::Op::"+op+";break;"
        for method,op in methods.items())
    summary=" ".join(
        name+"=%llu" for name in [
            "raw_vsF","skipped_vsF","queued_vsF",
            "raw_vsI","skipped_vsI","queued_vsI",
            "raw_vsB","skipped_vsB","queued_vsB",
            "raw_psF","skipped_psF","queued_psF",
            "raw_psI","skipped_psI","queued_psI",
            "raw_psB","skipped_psB","queued_psB",
            "raw_tex","skipped_tex","queued_tex",
            "physical_blocks","physical_bytes","wire_records_unknown",
            "checkpoint_reason","checkpoint_uid","checkpoint_device",
            "client_pid","reset_commands_queued","present_commands_queued"])
    args=[]
    for op in methods.values():
        for category in ("originalByOp","existingSkippedByOp","op"):
            args.append("static_cast<unsigned long long>(snap."+category+
                        "[static_cast<size_t>(ldb_s2::Op::"+op+")])")
    args.extend([
        "static_cast<unsigned long long>(snap.actualBlocks)",
        "static_cast<unsigned long long>(snap.actualBlockBytes)",
        "static_cast<unsigned long long>(snap.wireUnknown)",
        "static_cast<unsigned long long>(static_cast<uint32_t>(checkpoint.reason))",
        "static_cast<unsigned long long>(fr4CheckpointUid)",
        "static_cast<unsigned long long>(fr4CheckpointDevice)",
        "static_cast<unsigned long long>(ldb_ipc_v2::processId())",
        "static_cast<unsigned long long>(checkpoint.queuedResetEpoch)",
        "static_cast<unsigned long long>(checkpoint.queuedPresentCount)"
    ])
    hook="""#ifdef REMIX_BRIDGE_CLIENT
#if defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT
  if constexpr(std::is_same<BridgeId,::BridgeId::Device>::value) {
    if(m_locked && fr3ActuallyFinished && m_status==Result::Success &&
       ldb_s2_fr3::enabled()) {
      ldb_s2::Op op=ldb_s2::Op::Unknown;
      switch(m_command) {
"""+cases+"""
      default: break;
      }
      bool volumeDue=false;
      if(op!=ldb_s2::Op::Unknown)
        volumeDue=ldb_s2_fr3::committed(op,
          static_cast<uint32_t>(s_cmdUID),static_cast<uint32_t>(m_handle));
      // Checkpoint only at queued Present, queued Reset/ResetEx, or Destroy.
      // A queued Present is NOT a screen-displayed frame, nor evidence
      // that Reset has completed successfully on the host.
      const bool present=
        m_command==Commands::IDirect3DDevice9Ex_Present ||
        m_command==Commands::IDirect3DSwapChain9_Present;
      const bool reset=
        m_command==Commands::IDirect3DDevice9Ex_Reset ||
        m_command==Commands::IDirect3DDevice9Ex_ResetEx;
      const bool destroy=
        m_command==Commands::IDirect3DDevice9Ex_Destroy;
      const auto checkpoint=ldb_s2_fr3::checkpoint(
        present,reset,destroy,volumeDue);
      if(checkpoint.reason!=ldb_s2_fr3::CheckpointReason::None) {
        // Copy a bounded, no-allocation snapshot ONLY under the original
        // Device writer mutex. Logging and formatting happen after unlock.
        fr4Snapshot.emplace(ldb_s2_fr3::summary());
        fr4Checkpoint=checkpoint;
        fr4CheckpointUid=static_cast<uint32_t>(s_cmdUID);
        fr4CheckpointDevice=static_cast<uint32_t>(m_handle);
        // std::optional remains disengaged on all non-checkpoint commands.
      }
    }
  }
#endif
  ++s_cmdUID;
  s_commandOwned = false;
  if (m_locked) {"""
    text=once(text,"#ifdef REMIX_BRIDGE_CLIENT\n  ++s_cmdUID;\n  s_commandOwned = false;\n  if (m_locked) {",hook)
    # Never format or call Logger while the original Client command gate is
    # held. Preserve all original UID increment, owner reset, mutex unlock
    # and s_cmdCounter updates before any bounded observation I/O.
    defer="""  ++s_cmdCounter;
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT
  if (fr4Snapshot.has_value()) {
    try {
      const auto& snap=*fr4Snapshot;
      const auto& checkpoint=fr4Checkpoint;
      Logger::info(format_string("LDB S2 FR3 counts """+summary+"""",
        """+",\n        ".join(args)+"""));
    } catch (...) { /* Diagnostics must not alter command result. */ }
  }
#endif"""
    text=once(text,"  ++s_cmdCounter;",defer)
    put(p,text)

    # Count REAL committed PSCS shared block bytes. Command commit is NOT
    # identical to physical publication; never claim they are one event.
    p=UTIL/"ipc_full/pscs_stream.h";original=p.read_text(encoding="utf-8")
    text=once(original,'#include "ipc_v2/transport.h"',
        '#include "ipc_v2/transport.h"\n'
        '#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n'
        '#include "s2_fr3_live_hooks.h"\n#endif')
    text=once(text,"    s.producer.published.store(++seq,std::memory_order_seq_cst);",
        "    s.producer.published.store(++seq,std::memory_order_seq_cst);\n"
        "#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n"
        "    ldb_s2_fr3::physical(used);\n#endif")
    put(p,text)

    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(edits,indent=2)+"\n",encoding="utf-8")
    print("S2_FR3_ACTUAL_PREPARED_CLIENT_ONLY_HOOKS_PASS",len(edits))

if __name__=="__main__":
    install()

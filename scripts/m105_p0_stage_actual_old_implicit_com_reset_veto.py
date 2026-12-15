#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""LAB ONLY: require ACTUAL LDB Host owned map empty AND S1 real Release
events all retired BEFORE existing original 0xfffc one-way Reset canary.

Must stage after M #131 S1 real trace -> M original canary composition.
M's normal original Host reset branch still returns S_FALSE by default.
Does not mutate any production tracked patch, game binary or M100 wire.
"""
import hashlib
import json
from pathlib import Path
import m105_p0_compose_implicit_trace_reset_canary as join
import s1_m105_audit_implicit_reset_lifetime as audit

ROOT=join.ROOT
HOST=join.HOST
PREV=join.OUT
OUT=ROOT/"work/m105-p0-old-implicit-com-before-reset-canary.json"
SOURCE=ROOT/"experiments/ipc-3.0/direct-span/m105_p0_old_implicit_com_reset_gate.h"
DEST=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full/m105_p0_old_implicit_com_reset_gate.h"
MAP=ROOT/".deps/dxvk-remix/bridge/src/server/swapchain_references.h"
SCHEMA="ldb.m105.p0.real-original-host-implicit-com-veto-before-reset.v1"
MAP_MARK="m105P0OwnedReferences()"
CASE_START=join.RESET_START
CASE_END=join.RESET_END
LAB_ANCHOR=("        const bool m105ResetPositiveGateEnabled=\n"
            "          m105ResetFrame && m105StopObserved && m105LoansReturned &&\n"
            "          m105Preflight==M105ResetGate::ReadyForOneWayFinalizer;")
S1_ANCHOR='#pragma message("S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED")'
PROOF_MARK="M105_P0_GAME_HOST_RESET_OLD_IMPLICIT_COM_ADMISSION"
INCLUDE='#include "ipc_full/m105_p0_old_implicit_com_reset_gate.h"'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def exactly(s,old,new):
    if s.count(old)!=1:
        raise RuntimeError("original Host real old-implicit map/Reset anchor drift "+old[:85])
    return s.replace(old,new,1)

def patch_map(src):
    orig='class SwapchainReferences {\npublic:\n'
    replacement=(orig+
      '  // Lab-only read-only inventory of ACTUAL adopted Host COM refs.\n'
      '  // Host single-owner original FIFO only; not a COM getter/Release.\n'
      '  auto m105P0OwnedReferences() const noexcept {return m_entries.size();}\n')
    if MAP_MARK in src:raise RuntimeError("repeated original LDB owned-ref-map patch")
    result=exactly(src,orig,replacement)
    if result.count("object->Release();")!=src.count("object->Release();") or \
       result.count("m_entries.emplace(")!=src.count("m_entries.emplace("):
        raise RuntimeError("original Host COM AddRef/Release source modified")
    return result

def patch_host(src):
    if (src.count(join.S1)!=1 or src.count(join.M)!=2 or
        src.count(LAB_ANCHOR)!=1 or src.count(CASE_START)!=1 or
        src.count(CASE_END)!=1 or src.count(S1_ANCHOR)!=1 or
        PROOF_MARK in src or INCLUDE in src):
        raise RuntimeError("must stage after TRUE S1+M original Host composition")
    # Header is visible ONLY when both lab macros compile. A default/off
    # original Host never needs the helper and retains S_FALSE.
    include=(
      S1_ANCHOR+'\n'+
      '#if defined(LDB_M105_P0_RESET_HOST_FINALIZER_CANARY) && LDB_M105_P0_RESET_HOST_FINALIZER_CANARY\n'+
      INCLUDE+'\n'+
      '#pragma message("M105_P0_ORIGINAL_HOST_IMPLICIT_COM_LAB_VETO_COMPILED")\n'
      '#endif')
    out=exactly(src,S1_ANCHOR,include)
    # This is inserted INSIDE M #127 x64-only canary body; only a verified
    # real Host pointer map and actual S1 Release/map-erase observation
    # can make the test-only positive branch eligible.
    guard=(
      '#if defined(LDB_S1_M105_P0_IMPLICIT_REF_TRACE) && LDB_S1_M105_P0_IMPLICIT_REF_TRACE\n'
      '        const auto m105OldImplicitAtReset=\n'
      '          s1_m105_actual_implicit::originalReaderTrace().inspect(m105ResetSource);\n'
      '        const bool m105OldImplicitCOMClean=\n'
      '          ldb_m105_p0_old_implicit::canAttemptOneWayHostReset(\n'
      '            m105OldImplicitAtReset,\n'
      '            s1_m105_actual_implicit::originalReaderTrace().originalLinks(),\n'
      '            s1_m105_actual_implicit::originalReaderTrace().actualOwnedReleases(),\n'
      '            gSwapchainReferences.m105P0OwnedReferences());\n'
      '#else\n'
      '        // Missing observer MUST disable even the experimental canary.\n'
      '        const bool m105OldImplicitCOMClean=false;\n'
      '#endif\n'+
      '        Logger::info("'+PROOF_MARK+'"\n'+
      '          " tracked_old_release_ok="+std::to_string(uint32_t(m105OldImplicitCOMClean))+\n'
      '          " production_reset_authorized=0 game_pixels=0");\n')
    modified=(guard+LAB_ANCHOR[:-1]+' &&\n'
              '          m105OldImplicitCOMClean;')
    out=exactly(out,LAB_ANCHOR,modified)
    case=out[out.index(CASE_START):out.index(CASE_END)]
    if (case.count("m105OldImplicitCOMClean;")!=1 or
        case.count("m105Owner.receiveOriginalResetDrain(")!=1 or
        case.count("ServerMessage reply(Commands::Bridge_Response,currentUID)")!=1 or
        case.count("#else\n"+join.canary.ORIGINAL+"\n#endif")!=1 or
        case.count(PROOF_MARK)!=1 or
        case.index(PROOF_MARK)>case.index("m105Owner.receiveOriginalResetDrain(") or
        not case.index("m105OldImplicitCOMClean;")<
          case.index("m105Owner.receiveOriginalResetDrain(")):
        raise RuntimeError("original FIFO one-way Host Reset predicate/ACK order unsafe")
    if (out.count("gSwapchainReferences.release(")!=src.count("gSwapchainReferences.release(") or
        out.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;")!=
          src.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;")):
        raise RuntimeError("actual original Host COM Release/Link mutated by safety veto")
    return out

def main():
    old=json.loads(PREV.read_text("utf-8"))
    original=HOST.read_bytes()
    if (old.get("schema")!=join.SCHEMA or
        old.get("host_sha_after")!=sha(original) or
        not old.get("original_host_owner_trace_and_reset_canary") or
        not old.get("default_off_original_s_false") or
        old.get("game_run") or
        old.get("moving_pixels") or
        DEST.exists()):
        raise RuntimeError("original M+S1 trace/canary staging not authentic")
    # Match the EXACT source-pinned stable LDB SwapchainReferences header.
    # Never silently substitute a hand-written surrogate COM inventory.
    audit.analyze()
    expected=audit.added_file(
      audit.PATCH.read_text(encoding="utf-8"),
      "bridge/src/server/swapchain_references.h")+"\n"
    raw=MAP.read_bytes().replace(b"\r\n",b"\n")
    if raw.decode("utf-8")!=expected:
        raise RuntimeError("actual prepared Host owned-COM source differs from pinned original LDB patch")
    helper=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    if (not helper or helper.count(b"canAttemptOneWayHostReset(")!=1 or
        helper.count(b"actualHostOwnedRefMapEntries==0")!=1):
        raise RuntimeError("bounded implicit COM canary gate source drift")
    mapped=patch_map(raw.decode("utf-8")).encode("utf-8")
    staged=patch_host(original.decode("utf-8")).encode("utf-8")
    # All source/receipt checks above complete BEFORE touching files.
    DEST.write_bytes(helper)
    MAP.write_bytes(mapped)
    HOST.write_bytes(staged)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "original_joint_receipt_sha256":sha(PREV.read_bytes()),
      "original_host_before_sha256":sha(original),
      "original_host_after_sha256":sha(staged),
      "original_ldb_swapchain_header_before_sha256":sha(raw),
      "original_ldb_swapchain_header_after_sha256":sha(mapped),
      "source_only_veto_header_sha256":sha(helper),
      "actual_host_adopted_com_map_refcount_read_only":True,
      "actual_s1_host_owned_release_event_receipts_required":True,
      "zero_live_chain_backbuffer_depth_required":True,
      "entire_production_game_server_executed":False,
      "original_game_reset_default_off":True,
      "native_game_pixels_proven":False,
      "player_package":False,
    },indent=2,sort_keys=True)+"\n")
    print("M105_P0_ACTUAL_ORIGINAL_HOST_OLD_IMPLICIT_COM_RESET_VETO_STAGED_PASS"
      " S1_owned_com_release=1 live_original_host_map=0"
      " reset_canary_veto=1 no_new_com_calls=1 production_reset=0 game=0")

if __name__=="__main__":main()

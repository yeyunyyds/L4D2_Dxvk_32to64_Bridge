#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Make ONE matched, source-locked original Client32/Host64/DXVK261 diagnostic ZIP.

This is NOT a gameplay-verified package. Explicitly keep original Reset
positive gate closed and bridge.conf session opt-in false. The old Mode0
Reset/main-menu freeze is KNOWN; a playable claim must not appear anywhere.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import package_m105_original_game as base

SCHEMA="ldb.m105.p0.unified-original-game-client-host-swaplink-diagnostic.v1"
CLIENT_MARKERS=(
    b"M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=",
    b"M105_GAME_CLIENT_SWAP_PRESENT_ENTER",
    b"M105_GAME_CLIENT_SWAP_PRESENT_RETURN",
)
HOST_MARKERS=(
    b"M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=",
    b"S1_M105_GAME_HOST_PRESENT_OWNER path=",
    b"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=",
    b"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=",
    b"M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN",
)
ANALYSERS=(
    "m105_p0_actual_host_swap_link_join.py",
    "m105_p0_client_host_swapchain_link_uid_join.py",
    "s1_m105_p0_present_identity_join.py",
    "analyze_m105_display_freeze.py",
)

def refuse(ok, message):
    if not ok: raise ValueError("M105 P0 UNIFIED BUNDLE REFUSED: "+message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def content_bytes(path):
    return path.read_bytes()

def verify_compiled_markers(data, markers,role):
    refuse(base.machine(data)==(0x014c if role=="Client32" else 0x8664),
           role+" is not the expected original PE architecture")
    missing=[x.decode("ascii") for x in markers if x not in data]
    refuse(not missing,
           role+" missing COMPILED original Link/Present/Reset audit literals: "+
           ", ".join(missing))

def validate_manifest(path,expected_schema,required):
    report=json.loads(path.read_text("utf-8"))
    refuse(report.get("schema")==expected_schema,"source-lock manifest schema changed")
    for key,value in required.items():
        refuse(report.get(key)==value,"unexpected source proof "+key)
    return report

def build(client,host,host32,dxvk,conf,out,source_commit,run_id,
          host_proof,client_proof,analysis_root):
    refuse(not out.exists(),"refuse replacing existing experimental ZIP")
    host_manifest=validate_manifest(host_proof,
        "ldb.m105.p0.actual-original-host-swap-link-provenance.v1",{
          "actual_production_gpD3DSwapChains_assignment":True,
          "actual_production_host_swapchain_present_reader":True,
          "s1_original_present_owner_reader_required":True,
          "mapped_actual_host_swapchain_and_verified_owner_compared":True,
          "reset_and_destroy_invalidate_stale_link":True,
          "read_only_preowner_link_preserved":True,
          "runtime_default_off":True,
          "actual_game_session_executed":False,
          "main_menu_pixels_changed_proven":False,
    })
    client_manifest=validate_manifest(client_proof,
        "ldb.m105.p0.original-client-implicit-link-uid-joined-v1",{
          "actual_original_client_swapchain_constructor":True,
          "actual_original_generic_LinkSwapchain_UID_only":True,
          "link_before_getbackbuffer_required":True,
          "original_link_command_body_unchanged":True,
          "link_source_scope_closed_does_not_claim_host_delivery":True,
          "original_queues_and_uid_unchanged":True,
          "runtime_default_off":True,
          "real_game_process_executed":False,
          "physical_game_pixels_proven":False,
    })
    refuse(client_manifest["real_host_gpD3DSwapChains_provenance_source_sha"]==
           host_manifest["host_source_sha_after"],
           "Client/Host source manifests not from same fully staged Host")
    verify_compiled_markers(content_bytes(client),CLIENT_MARKERS,"Client32")
    verify_compiled_markers(content_bytes(host),HOST_MARKERS,"Host64")
    refuse(base.machine(content_bytes(host32))==0x014c,
           "same-source legacy Host32 must remain x86")
    # Do not use source-only receipts as a substitute for backend DLL identity:
    # original packager checks actual x64 PE and public V2+DXVK exports.
    extra={}
    for name in ANALYSERS:
        data=(analysis_root/name).read_bytes()
        refuse(data.startswith(b"#!/usr/bin/env python3") and len(data)<128*1024,
               "missing/oversize auditable source-neutral analyser "+name)
        extra["M105-DIAGNOSTICS/"+name]=data
    guide=("M105 P0 UNIFIED ORIGINAL-GAME DIAGNOSTIC, NOT A PLAYABLE RELEASE\n"
       "\n"
       "CI compiled the actual original Client32 Link UID and Host64 map/\n"
       "authenticated SwapChain Presenter with identical source flags and\n"
       "original game producer and backend DXVK261, but NO game window or\n"
       "physically displayed pixels have been observed using this build.\n"
       "\n"
       "DEFAULT SAFE CONFIG: bin/.l4d2bridge/bridge.conf keeps\n"
       "client.m105OriginalGameSession = False, draw mode 0; legacy path.\n"
       "No file is automatically installed. Back up and rollback the whole\n"
       "previous bin/.l4d2bridge and bin/dxvk_d3d9.dll as one matched set.\n"
       "The separate M105-EXPLICIT-OPTIN.bridge.conf is a voluntary,\n"
       "HIGH RISK, controlled experiment and must not be silently enabled.\n"
       "Historical opt-in Mode0 main-menu Reset was denied by design,\n"
       "and an audio/input-live but image-FROZEN main menu occurred.\n"
       "Positive game Reset is still DISABLED. Do not benchmark FPS, enable\n"
       "Modes 1/2, or treat good Host Present/Backbuffer alone as recovery.\n"
       "\n"
       "During a separately approved single diagnostic run, preserve the\n"
       "original Client32 and Host64 logs from the SAME clean game start,\n"
       "plus independent physical screen change observations. Example:\n"
       "  py -3 M105-DIAGNOSTICS/m105_p0_client_host_swapchain_link_uid_join.py CLIENT_LOG HOST_LOG\n"
       "  py -3 M105-DIAGNOSTICS/m105_p0_actual_host_swap_link_join.py HOST_LOG\n"
       "These scripts ONLY assess original Link UID/HostOwner/Present return;\n"
       "they never establish DWM/compositor pixel changes or safety.\n"
       "\n"
       "Do not overwrite an existing experimental ZIP with another build.\n"
       "If menu display freezes, RESTORE THE PREVIOUS MATCHED DLL/EXE/CONF;\n"
       "do not rely on audio or FPS. Do not use this as a released mod.\n"
    ).encode("utf-8")
    extra["M105-DIAGNOSTICS/READ-ME.txt"]=guide
    extra["M105-DIAGNOSTICS/source-host-map-evidence.json"]=(
        json.dumps(host_manifest,sort_keys=True,indent=2)+"\n").encode()
    extra["M105-DIAGNOSTICS/source-client-link-evidence.json"]=(
        json.dumps(client_manifest,sort_keys=True,indent=2)+"\n").encode()

    # Reuse the old fail-closed original-game packager verbatim. It validates
    # all four genuine binaries, exact original config, full SHA provenance.
    # Build a TEMPORARY base archive only after source and PE audit acceptance.
    temp=out.with_name(out.name+".base-temp.zip")
    refuse(not temp.exists(),"refuse replacing temporary base package")
    try:
        base.build(client,host,host32,dxvk,conf,temp,source_commit,run_id)
        with zipfile.ZipFile(temp) as f:
            baseline={x.filename:f.read(x.filename) for x in f.infolist()}
        refuse(len(baseline)==len(zipfile.ZipFile(temp).namelist()),
               "duplicate baseline paths")
        embedded=json.loads(baseline["M105-BUILD-INFO.json"])
        refuse(embedded["source_commit"]==source_commit and
               embedded["default_opt_in_enabled"] is False and
               embedded["original_draw_mode_default"]==0 and
               embedded["gameplay_validated"] is False,
               "old fail-closed game manifest must still govern package")
        refuse(b"client.m105OriginalGameSession = False" in
               baseline["bin/.l4d2bridge/bridge.conf"],
               "default config must remain OFF")
        refuse(b"client.m105OriginalGameSession = True" in
               baseline["M105-EXPLICIT-OPTIN.bridge.conf"],
               "separate opt-in must exist, not auto-installed")
        refuse(b"Mode0 menu Reset" in baseline["M105-READ-ME-FIRST.txt"],
               "original known broken Reset warning missing")
        refuse(not set(extra).intersection(baseline),"audit paths collision")
        new_manifest={
            "schema":SCHEMA,"source_commit":source_commit,
            "github_actions_run":run_id,
            "actual_original_client32_link_source_compiled":True,
            "actual_original_host64_map_and_present_source_compiled":True,
            "matched_real_x86_client_and_x64_host":True,
            "official_dxvk261_public_v2_export_checked_by_original_packager":True,
            "default_game_original_session_enabled":False,
            "explicit_optin_separate_uninstalled":True,
            "positive_game_reset_enabled":False,
            "known_prior_main_menu_frozen":True,
            "game_window_pixels_observed":False,
            "gameplay_compatible_proven":False,
            "game_fps_tested":False,
            "compositor_physical_frame_change_proven":False,
            "log_match_requires_same_clean_game_start":True,
            "source_host_staged_sha256":host_manifest["host_source_sha_after"],
            "source_client_staged_sha256":client_manifest["original_client_sha_after"],
            "binary_sha256":{
               "Client32":sha(content_bytes(client)),
               "Host64":sha(content_bytes(host)),
               "Host32_legacy":sha(content_bytes(host32)),
               "DXVK261":sha(content_bytes(dxvk))},
            "auditors_sha256":{k:sha(v) for k,v in extra.items()},
        }
        extra["M105-DIAGNOSTIC-INFO.json"]=(
            json.dumps(new_manifest,sort_keys=True,indent=2)+"\n").encode()
        out.parent.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as f:
            for name,data in sorted({**baseline,**extra}.items()):
                f.writestr(name,data)
        print("M105_P0_REAL_CLIENT32_HOST64_DXVK261_ONE_MATCHED_GAME_DIAGNOSTIC_PASS"
              " original_link_uid=1 production_host_map=1"
              " actual_present_callsite=1 default_off=1 reset_positive_off=1"
              " game_pixels=0 gameplay_untested=1 sha256="+sha(out.read_bytes()),
              flush=True)
    finally:
        if temp.exists():temp.unlink()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("client","host","host32","dxvk","config","out","host-proof","client-proof","analysis-root"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--run-id",required=True)
    a=parser.parse_args()
    build(a.client,a.host,a.host32,a.dxvk,a.config,a.out,
          a.source_commit,a.run_id,a.host_proof,a.client_proof,a.analysis_root)

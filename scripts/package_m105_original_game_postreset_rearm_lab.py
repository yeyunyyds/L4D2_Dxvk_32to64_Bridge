#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 original C53 two-PE + official DXVK 2.6.1 matched lab game ZIP.

This wraps the existing strict M105 PE/DXVK261 V2 export packager and
adds actual compiled Client32 Reset/ResetEx next 0xfffd + Host64 commit
LAB bytecode checks. One self-contained complete bin ZIP, no "test copy"
pretending to be a released build. Default bridge.conf remains OFF, modes
0/1/2 are separate *explicit user opt-in files*, never auto-installed.

An offline PE/source check is not a live game, moving pixels, or FPS proof.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
import package_m105_original_game as base

SCHEMA="ldb.m105.original-c53-postreset-next-fffd-complete-game-lab-v2"
CLIENT_MARK=b"M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method="
HOST_MARK=b"M105_M_NEXT_HOST_COMMIT_TERMINAL"
OUT_CONFIG="bin/.l4d2bridge/bridge.conf"
MODE_SOURCE="M105-EXPLICIT-OPTIN.bridge.conf"
INFO="M105-BUILD-INFO.json"
README="M105-READ-ME-FIRST.txt"
KEY="client.m105OriginalDrawMode"

def make_modes(on):
    v=on.decode("utf-8")
    base.require(re.search(r"(?im)^\s*client\.m105OriginalGameSession\s*=\s*True\s*$",v)
                 is not None,"explicit source must enable original M105 session")
    m=re.findall(r"(?im)^\s*client\.m105OriginalDrawMode\s*=\s*([012])\s*$",v)
    base.require(m==["0"],"base opt-in must be mode0 before creating 1 and 2")
    return {n:re.sub(r"(?im)^(\s*"+re.escape(KEY)+r"\s*=\s*)0(\s*)$",
                     r"\g<1>"+str(n)+r"\g<2>",v,count=1).encode("utf-8")
            for n in (0,1,2)}

def package(client,host,host32,dxvk,config,out,source_commit,run_id):
    base.require(not out.exists(),"do not overwrite a prior full game build")
    # Fail closed BEFORE generating any intermediate output if one of the
    # two actual game binary lab call paths was optimized out / absent.
    cb=client.read_bytes()
    hb=host.read_bytes()
    base.require(base.machine(cb)==0x014c and CLIENT_MARK in cb,
                 "real original x86 Client Reset/ResetEx second 0xfffd LAB path absent")
    base.require(base.machine(hb)==0x8664 and HOST_MARK in hb,
                 "real original x64 Host next S3/S1/80B fail-stop LAB path absent")
    base.require(base.machine(host32.read_bytes())==0x014c,
                 "same-source compatibility Host32 not PE x86")
    # Source-locked original existing packager checks actual official DXVK
    # V2 export, original x64 module, config OFF, no legacy ABI revision.
    scratch=out.with_name(out.name+".original-c53-checked.tmp.zip")
    base.require(not scratch.exists(),"leftover prior intermediate artifact")
    try:
        base.build(client,host,host32,dxvk,config,scratch,source_commit,run_id)
        with zipfile.ZipFile(scratch) as zip_in:
            files={info.filename:zip_in.read(info.filename) for info in zip_in.infolist()}
        base.require(not any(n.startswith("../") or n.startswith("/") for n in files),
                     "unsafe original archive paths")
        conf=files[OUT_CONFIG].decode("utf-8")
        base.require(re.findall(r"(?im)^\s*client\.m105OriginalGameSession\s*=\s*(True|False)\s*$",conf)
                     ==["False"],"shipped default remains legacy OFF")
        modes=make_modes(files[MODE_SOURCE])
        for n,content in modes.items():
            files["M105-EXPLICIT-OPTIN-MODE"+str(n)+".bridge.conf"]=content
        info=json.loads(files[INFO].decode("utf-8"))
        base.require(info["source_commit"]==source_commit and
                     info["github_actions_run"]==run_id and
                     info["default_opt_in_enabled"] is False and
                     info["gameplay_validated"] is False,
                     "original packager provenance/unknown runtime proof changed")
        info.update({
          "schema":SCHEMA,
          "real_client32_Reset_and_ResetEx_new_fffd_lab_compiled":True,
          "real_host64_new_s3_dxvk261_S1_shadow_commit_lab_compiled":True,
          "independent_lab_macros_both_compiled_only_in_test_PEs":True,
          "official_261_public_UID_V2_export_present":True,
          "one_original_writer_UID_challenge_80B_ack_source_contract":True,
          "postbackend_new_implicit_owner_COM_s1_migration_source_contract":True,
          "new_Host_80B_Accept_after_verified_S3_S1_only_source_contract":True,
          "terminal_device_lost_on_new_original_reoffer_fail_source_contract":True,
          "Mode1_Mode2_restored_only_after_new_authenticated_Host_Accept":True,
          "original_Client32_Host64_same_C53_build_run":str(run_id),
          "original_default_bridged_game_opt_in_enabled":False,
          "original_lab_game_binary_software_automatically_installed":False,
          "real_game_executed":False,
          "new_epoch_UID_confirmed_by_real_game_logs":False,
          "moving_pixel_output_proven":False,
          "high_pressure_FPS_proven":False,
          "old_mode0_menu_Reset_known_frozen_screen_regression_resolved":None,
          "user_real_game_field_approval":False,
          "files_sha256":{p:base.sha(b) for p,b in sorted(files.items())
                          if p not in (INFO,README)},
        })
        files[README]=(
          "LDB M105 TRUE ORIGINAL C53 POST-RESET 0xfffd LAB -- NOT A RELEASE\n"
          "\n"
          "This is ONE complete source-matched original-game x86/x64/official\n"
          "DXVK 2.6.1 experiment, not a second standalone game executable.\n"
          "CI compiled both original Client32 and Host64 with their independent\n"
          "experimental macros, but NO REAL L4D2 GAME or moving-pixel/Frame\n"
          "test has yet been run. It is NOT proven playable or performant.\n"
          "\n"
          "SAFETY: CLOSE Steam game and Host. BACK UP your full current bin\n"
          "and especially bin/.l4d2bridge directory before touching files.\n"
          "Do NOT use the stable v1.3.8 release as evidence for this lab.\n"
          "\n"
          "INSTALL in a disposable L4D2 installation:\n"
          "1. Extract this ZIP preserving its bin/ subdirectories into the\n"
          "   game directory. This contains exactly the matched original\n"
          "   x86 dxvk_d3d9.dll, x64 Host64, x86 Host32 compatibility, and\n"
          "   public V2-export official DXVK261 d3d9vk_x64.dll.\n"
          "2. bin/.l4d2bridge/bridge.conf ships with\n"
          "   client.m105OriginalGameSession = False (safe default).\n"
          "   The game is NOT running the new path in this state.\n"
          "3. For ONE explicit local experiment, close the game/Host and\n"
          "   replace ONLY bin/.l4d2bridge/bridge.conf with\n"
          "   M105-EXPLICIT-OPTIN-MODE0.bridge.conf. Restart both.\n"
          "4. Modes 1 and 2 are separately provided as MODE1/MODE2 opt-in\n"
          "   configs for a LATER single controlled A/B experiment only.\n"
          "   Mode0 is an ACK/Reset baseline, not proven safe; previous M105\n"
          "   game experiments reported a frozen screen including menu.\n"
          "5. Observe real input/animated pixels, normal map entry, and one\n"
          "   bona fide Reset/ResetEx. Check original 0xfffc UID72 old ACK,\n"
          "   three new Link UIDs, new 0xfffd UID, new 80B Host ACK, S1 COM\n"
          "   promotion, S3/DXVK V2 attached and one Client Mode restore.\n"
          "   A success log alone does not prove the image changes.\n"
          "6. Capture the unified Host/client/dxvk logs once; on any freeze,\n"
          "   mismatched UID, timeout or DEVICELOST, STOP testing and restore\n"
          "   backed-up bin files. Do not retry repeatedly on the same\n"
          "   uncertain postReset session. No FPS claim without live display.\n"
          "\n"
          "CONFIG NOTE: If you installed DXVK in game ROOT rather than bin,\n"
          "avoid conflicting duplicate D3D9 loader DLLs. The checked lab\n"
          "bundle layout is bin/; the actual loaded module must be verified.\n"
          "\n"
          "The source/CI SHA and each packaged file SHA are in\n"
          "M105-BUILD-INFO.json. This archive does not modify stable tags.\n"
        ).encode("utf-8")
        files[INFO]=(json.dumps(info,indent=2,sort_keys=True)+"\n").encode("utf-8")
        with zipfile.ZipFile(out,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as target:
            for name,blob in sorted(files.items()):
                target.writestr(name,blob)
        print("M105_M_REAL_ORIGINAL_C53_RESET_REARM_COMPLETE_LAB_ZIP_SOURCE_PASS"
              " source_sha="+source_commit+" zip_sha="+base.sha(out.read_bytes())+
              " all4_PEs=1 default_off=1 real_game=0 pixels=0")
    finally:
        if scratch.exists():scratch.unlink()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("client","host","host32","dxvk","config","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--run-id",required=True)
    args=parser.parse_args()
    package(args.client,args.host,args.host32,args.dxvk,args.config,args.out,
            args.source_commit,args.run_id)

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 P0 ONE review-only Mode0 original C53 whole-program lab archive.

Assemble EXACT same-source original game Client32/Host64/Host32 PEs plus
pinned official DXVK261 V2 artifact. Archive is DEFAULT-OFF and NOT
playable-certified. M original Host64 compiler canary is explicitly present
and can *attempt* the one-way Reset ONLY when someone separately arms the
M105 x86 Client session and actual old FIFO STOP/Pool/S3/COM prove safe.
No initial game attempt or remote run is implied.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

import package_m105_original_game as original

SCHEMA="ldb.m105.p0.original-c53-one-mode0-review-candidate.v1"
SOURCE_SCHEMA="ldb.m105.p0.full-original-client32-host64-common-source-no-game.v1"
CLIENT_SCHEMA="ldb.m105.p0.actual-original-client32-reset-postrebuild-readiness.v1"
VETO_SCHEMA="ldb.m105.p0.real-original-host-implicit-com-veto-before-reset.v1"
JOIN_SCHEMA="ldb.m105.p0.original-host-trace-reset-joint-source-v1"
HOST_LINK_SCHEMA="ldb.m105.p0.actual-original-host-swap-link-provenance.v1"
CLIENT_LINK_SCHEMA="ldb.m105.p0.original-client-implicit-link-uid-joined-v1"
OFFICIAL261_COMMIT="2b1a284f8453baa2bd193709b67e5183074c74ba"
OFFICIAL261_SOURCE_RUN="49190113773"
OFFICIAL261_ARTIFACT="M105-OFFICIAL261-MATCHED-DXVK-BINARY"
OFFICIAL261_ARTIFACT_ARCHIVE_SHA256="90e1c260f5109b58b3a7d02466063880b1d6522d3b11aa684e4064e961276a35"
FILES={
  "client32":("bin/dxvk_d3d9.dll",0x14c),
  "host64":("bin/.l4d2bridge/L4D2Bridge64.exe",0x8664),
  "host32":("bin/.l4d2bridge/L4D2Bridge32.exe",0x14c),
  "official261":("bin/.l4d2bridge/d3d9vk_x64.dll",0x8664),
}
CLIENT_MARKERS=(
  b"M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE method=Reset ",
  b"M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE method=ResetEx ",
  b"M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED",
  b"M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=",
  b"M105_GAME_CLIENT_SWAP_PRESENT_ENTER",
)
HOST_MARKERS=(
  b"M105_P0_GAME_HOST_RESET_FINALIZER_CANARY",
  b"M105_P0_GAME_HOST_RESET_OLD_IMPLICIT_COM_ADMISSION",
  b"M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN",
  b"S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state=",
  b"S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=",
  b"M105_GAME_HOST_PRESENT_ENTER path=",
)
ANALYSERS=(
  "m105_p0_actual_host_swap_link_join.py",
  "m105_p0_client_host_swapchain_link_uid_join.py",
  "s1_m105_p0_present_identity_join.py",
  "analyze_m105_display_freeze.py",
)
def require(ok,why):
    if not ok:raise ValueError("M105 P0 MODE0 REVIEW-ONLY CANDIDATE REFUSED: "+why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def j(path,name,expected):
    x=json.loads(path.read_text("utf-8"))
    require(x.get("schema")==expected,name+" schema/source drift")
    return x
def read(path):return path.read_bytes()
def verify_binary(data,role,markers):
    require(original.machine(data)==FILES[role][1],role+" original PE machine")
    missing=[m.decode("ascii") for m in markers if m not in data]
    require(not missing,role+" missing actual COM/Reset/Link audit markers: "+", ".join(missing))
def parse_mode0(conf):
    require(len(re.findall(r"(?im)^client\.m105OriginalGameSession\s*=\s*False\s*$",conf))==1,
            "default config original M105 session must be OFF exactly once")
    require(len(re.findall(r"(?im)^client\.m105OriginalGameSession\s*=\s*True\s*$",conf))==0,
            "default config must NEVER turn session ON")
    require(len(re.findall(r"(?im)^client\.m105OriginalDrawMode\s*=\s*0\s*$",conf))==1,
            "only Mode0 source is permitted")
    require("client.m105OriginalDrawMode = 1" not in conf and
            "client.m105OriginalDrawMode = 2" not in conf,
            "Mode1/2 not selectable by candidate baseline")
def validate_proof(source,client,host,host32,veto,join,host_link,client_link,bytes_by_role):
    require(source.get("source_game") is False and
            source.get("game_reset_or_resetex_executed") is False and
            source.get("game_dwm_display_change_proven") is False and
            source.get("original_game_host_reset_default_off") is True and
            source.get("experimental_host_compiled_canary_lab_only") is True and
            source.get("S1_unverified_new_implicit_epoch_has_no_client_ack") is True and
            source.get("M_old_real_com_ref_gate_required") is True and
            source.get("S2_client_ready_requires_live_bridge_and_local_implicit") is True,
            "full C53 same-source provenance safety fields")
    actual=source.get("original_client32_host64_actual_pes",{})
    for role,key in (("client32","real_original_game_client32_d3d9_dll"),
                     ("host64","real_original_game_host64_exe")):
        require(actual.get(key,{}).get("sha256")==sha(bytes_by_role[role]) and
                actual[key].get("machine")==hex(FILES[role][1]),
                role+" not from current M/S1/S2 EXACT one-source compiled game PE")
    require(client.get("actual_ClientState_rejects_detected_failure_during_commit") is True and
            client.get("actual_Reset_and_ResetEx_verify_local_implicit_wrappers") is True and
            client.get("M105_compile_guard_only") is True and
            client.get("postbuild_client_local_only_no_host_link_receipt") is True and
            client.get("original_host_reset_positive_gate_default_off") is True and
            client.get("original_game_client_executable_launched") is False,
            "S2 real original postrebuild false-Ready source")
    require(veto.get("actual_host_adopted_com_map_refcount_read_only") is True and
            veto.get("actual_s1_host_owned_release_event_receipts_required") is True and
            veto.get("zero_live_chain_backbuffer_depth_required") is True and
            veto.get("original_game_reset_default_off") is True and
            veto.get("entire_production_game_server_executed") is False,
            "M true old COM owner0 zero references before Reset")
    require(veto.get("original_joint_receipt_sha256")==sha(join["raw"]) and
            veto.get("original_host_before_sha256")==join["parsed"].get("host_sha_after"),
            "S1/M real original Host Reset canary and final COM veto source receipt chain")
    require(join["parsed"].get("original_host_owner_trace_and_reset_canary") is True and
            join["parsed"].get("compile_x64_lab_only") is True and
            join["parsed"].get("game_run") is False,
            "one-way canary not staged in exact original Host64 source")
    require(host_link.get("actual_production_gpD3DSwapChains_assignment") is True and
            host_link.get("mapped_actual_host_swapchain_and_verified_owner_compared") is True and
            host_link.get("actual_game_session_executed") is False,
            "actual original Host64 true link source provenance")
    require(client_link.get("actual_original_generic_LinkSwapchain_UID_only") is True and
            client_link.get("original_queues_and_uid_unchanged") is True and
            client_link.get("real_host_gpD3DSwapChains_provenance_source_sha")==host_link.get("host_source_sha_after") and
            client_link.get("real_game_process_executed") is False,
            "actual original Client32 new implicit Link must share the exact source Host")
    require(original.machine(bytes_by_role["host32"])==0x14c,
            "legacy x86 Host32 must be an x86 PE")
def make_guide():
    return (
      "M105 P0 — SINGLE MODE0 REVIEW CANDIDATE / QUARANTINED / NOT A RELEASE\n"
      "\n"
      "This archive is for M/CENTRAL technical review, NOT installation or\n"
      "ordinary gameplay. These real original C53 Client32/Host64 binaries\n"
      "were built together. They have NOT completed a real in-game Reset,\n"
      "real new Host Link/Present or moving DWM pixels. Historical M105\n"
      "game sessions reproduced frozen menu display with sound/input alive.\n"
      "\n"
      "DEFAULT: client.m105OriginalGameSession = False; draw mode = 0.\n"
      "The opt-in file is separate and NOT installed. If someone explicitly\n"
      "installs that opt-in later, the experimental original Host64 binary\n"
      "contains the compiled M105 one-way Reset canary. It MAY accept a\n"
      "Reset only if original FIFO STOP, pool loans, verified S3 and actual\n"
      "old COM reference release are all proven; otherwise fail CLOSED.\n"
      "This is different from the old diagnostic whose positive Reset was\n"
      "always compiled out. Even accepting Reset is NOT proof of rendering.\n"
      "\n"
      "REVIEW ONLY: do not launch the game or ask players to test yet.\n"
      "Central must approve one controlled run. If approved, back up the\n"
      "ENTIRE original game's bin/.l4d2bridge directory AND the original\n"
      "bin/dxvk_d3d9.dll together. All four PE roles and bridge.conf must\n"
      "be installed/reverted as ONE matched set; NEVER mix generations.\n"
      "Restore all backups and fully restart the game and Host after any\n"
      "failed trial. No release, no FPS, no Mode1/2, no M106 claims.\n"
      "\n"
      "Unified trial stages: actual original Host owner0 COM retirement ->\n"
      "original 0xfffc Stop/Pool/S3 gate -> backend Reset or ResetEx ->\n"
      "matching x86 UID72 ACK -> original writer reopened -> new\n"
      "LinkSwapchain/Backbuffer/optional Depth -> Host Present -> S4\n"
      "physical changing displayed pixels. Keep both original Client32\n"
      "and Host64 logs from the SAME game session, otherwise no proof.\n"
      "See M105-P0-REVIEW-CANDIDATE-INFO.json and SOURCE-RECEIPTS/*.json.\n"
    ).encode("utf-8")
def package(client,host,host32,dxvk,config,output,source_commit,run_id,
            source_proof,client_ready_proof,veto_proof,join_proof,
            host_link_proof,client_link_proof,analysis_root):
    require(not output.exists(),"refuse overwriting existing lab candidate")
    require(re.fullmatch(r"[0-9a-f]{40}",source_commit)!=None,"source commit must be immutable")
    b={role:read(path) for role,path in {
       "client32":client,"host64":host,"host32":host32,"official261":dxvk
    }.items()}
    verify_binary(b["client32"],"client32",CLIENT_MARKERS)
    verify_binary(b["host64"],"host64",HOST_MARKERS)
    verify_binary(b["host32"],"host32",())
    verify_binary(b["official261"],"official261",
                  (original.EXPORT,b"Direct3DCreate9"))
    source=j(source_proof,"same prepared x86 Client + x64 Host",SOURCE_SCHEMA)
    ready=j(client_ready_proof,"actual Client32 Ready",CLIENT_SCHEMA)
    veto=j(veto_proof,"actual old COM Reset veto",VETO_SCHEMA)
    joint_raw=read(join_proof)
    join={"raw":joint_raw,
          "parsed":j(join_proof,"actual Host Reset one-way source joint",JOIN_SCHEMA)}
    host_l=j(host_link_proof,"actual original Host Link",HOST_LINK_SCHEMA)
    client_l=j(client_link_proof,"actual original Client Link",CLIENT_LINK_SCHEMA)
    validate_proof(source,ready,None,None,veto,join,host_l,client_l,b)
    conf=config.read_text("utf-8")
    parse_mode0(conf)
    # Verify source-neutral analysers, never execute/download other packages.
    analyzers={}
    for name in ANALYSERS:
        data=read(analysis_root/name)
        require(data.startswith(b"#!/usr/bin/env python3") and len(data)<131072,
                "missing or oversized source-neutral diagnostic "+name)
        analyzers["M105-DIAGNOSTICS/"+name]=data
    tmp=output.with_name(output.name+".original-base-tmp.zip")
    require(not tmp.exists(),"refuse overwriting old temporary ZIP")
    try:
        original.build(client,host,host32,dxvk,config,tmp,source_commit,run_id)
        with zipfile.ZipFile(tmp) as z:
            names=z.namelist()
            require(len(names)==len(set(names)),"duplicate source package entry")
            entries={n:z.read(n) for n in names}
        for role,(name,_) in FILES.items():
            require(entries.get(name)==b[role],
                    "source package inserted mixed or stale original binary "+role)
        baseinfo=json.loads(entries["M105-BUILD-INFO.json"])
        require(baseinfo.get("source_commit")==source_commit and
                baseinfo.get("default_opt_in_enabled") is False and
                baseinfo.get("gameplay_validated") is False,
                "old package baseline opt-in or game status changed")
        require(b"client.m105OriginalGameSession = True" in
                entries.get("M105-EXPLICIT-OPTIN.bridge.conf",b"") and
                b"client.m105OriginalGameSession = False" in
                entries.get("bin/.l4d2bridge/bridge.conf",b""),
                "original opt-in must remain uninstalled and default off")
        extra=dict(analyzers)
        manifest={
           "schema":SCHEMA,"source_commit":source_commit,"github_actions_run":run_id,
           "archive_for_central_review_only":True,
           "gameplay_validated":False,"game_process_launched":False,
           "game_reset_success_proven":False,"game_resetex_success_proven":False,
           "host_new_implicit_link_proven":False,"moving_displayed_pixels_proven":False,
           "historical_mode0_menu_frozen":True,
           "default_game_m105_enabled":False,"draw_mode_default":0,
           "one_separate_uninstalled_optin_config":True,
           "original_host64_experimental_canary_compiled":True,
           "canary_may_attempt_reset_only_after_full_real_host_proofs":True,
           "genuine_host_reset_positive_disabled_in_default_legacy_session":True,
           "old_s3_com_and_new_implicit_shadow_tested_source_only":True,
           "client_ready_local_only_not_host_link_proof":True,
           "one_original_c53_source_tree":True,
           "official_dxvk261_upstream_git_sha":OFFICIAL261_COMMIT,
           "official_dxvk261_artifact_run":OFFICIAL261_SOURCE_RUN,
           "official_dxvk261_artifact_name":OFFICIAL261_ARTIFACT,
           "official_dxvk261_artifact_zip_digest_sha256":OFFICIAL261_ARTIFACT_ARCHIVE_SHA256,
           "binary_sha256":{role:sha(raw) for role,raw in b.items()},
           "source_receipt_sha256":{
              "combined":sha(read(source_proof)),
              "client_ready":sha(read(client_ready_proof)),
              "host_old_com_veto":sha(read(veto_proof)),
              "host_reset_canary":sha(joint_raw),
              "host_link":sha(read(host_link_proof)),
              "client_link":sha(read(client_link_proof)),
           },
           "source_analysers_sha256":{k:sha(v) for k,v in analyzers.items()},
        }
        proof_paths={
           "combined":source_proof,"client-ready":client_ready_proof,
           "host-old-com-veto":veto_proof,"host-reset-oneway-canary":join_proof,
           "host-link":host_link_proof,"client-link":client_link_proof
        }
        for name,path in proof_paths.items():
            extra["SOURCE-RECEIPTS/"+name+".json"]=read(path)
        extra["M105-P0-REVIEW-CANDIDATE-INFO.json"]=(
            json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
        extra["M105-READ-ME-FIRST.txt"]=make_guide()
        require(not set(extra).intersection(entries) or
                set(extra).intersection(entries)=={"M105-READ-ME-FIRST.txt"},
                "unexpected attempt to overwrite shipped package content")
        output.parent.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,data in sorted({**entries,**extra}.items()):
                z.writestr(name,data)
        with zipfile.ZipFile(output) as z:
            require(z.testzip() is None and
                    len(z.namelist())==len(set(z.namelist())) and
                    z.read("M105-P0-REVIEW-CANDIDATE-INFO.json")==extra["M105-P0-REVIEW-CANDIDATE-INFO.json"],
                    "candidate ZIP contents corrupted or repeated")
        print("M105_P0_ONE_ACTUAL_C53_CLIENT32_HOST64_OFFICIAL261_REVIEW_ZIP_PASS"
              " default_off=1 optin_separate=1 host_oneway_canary_lab_only=1"
              " real_game=0 moving_pixels=0 sha256="+sha(output.read_bytes()),flush=True)
        return manifest
    finally:
        if tmp.exists():tmp.unlink()
def main():
    ap=argparse.ArgumentParser()
    for key in ("client","host","host32","dxvk","config","out",
                "source-proof","client-ready-proof","veto-proof","join-proof",
                "host-link-proof","client-link-proof","analysis-root"):
        ap.add_argument("--"+key,type=Path,required=True)
    ap.add_argument("--source-commit",required=True)
    ap.add_argument("--run-id",required=True)
    a=ap.parse_args()
    package(a.client,a.host,a.host32,a.dxvk,a.config,a.out,a.source_commit,a.run_id,
            a.source_proof,a.client_ready_proof,a.veto_proof,a.join_proof,
            a.host_link_proof,a.client_link_proof,a.analysis_root)
if __name__=="__main__":main()

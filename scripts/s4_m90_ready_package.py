#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 ready-to-import native M90 official 2.6.1 field evidence module builder.

Directly installs onto EXACT original M90 game research ZIP. Never
changes the game Client/Host, DXVK, base bridge.conf or M90 metadata.
Builds a separate minimal measurement-only overlay for M to import into
the SAME experiment when game deployment has already started.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

import s4_m90_independent_field_audit as audit
import s4_m91_field_evidence as m91

ROOT=Path(__file__).resolve().parents[1]
MANIFEST="S4-M90-READY-INTEGRATION.json"
DROPIN="S4-M90-MEASUREMENT-MODULE.json"
FIELD_SCRIPT="measurement/s4_m90.py"
FIELD_GUIDE="measurement/S4-M90-DIRECT-FIELD.md"
C_AUDIT="measurement/configs/C-v4-evidence.conf"
M91_RUN="measurement/s4_m91.py"
M91_ORIGINAL="measurement/S4-M91-EXISTING-ISSUE53-OBSERVATIONS.json"
M91_MATRIX="measurement/S4-M91-PILOT-MATRIX.json"
M97_PLAN="measurement/S4-M97-PREREGISTERED-TEST.json"
PINNED_RUN="48964711709"
ALLOWED_MODULE_PATHS=(FIELD_SCRIPT,FIELD_GUIDE,C_AUDIT,
                     M91_RUN,M91_ORIGINAL,M91_MATRIX,M97_PLAN)
ALLOWED_GAME_METADATA=("M90-FULL-PAYLOAD.json",)
class InvalidM90Package(ValueError):pass

def demand(ok,why):
    if not ok:raise InvalidM90Package(why)
def sha(data):return hashlib.sha256(data).hexdigest()
def jb(data):return (json.dumps(data,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode()

def exact_m90(m90_outer,m88_outer):
    result=audit.audit_ci(m90_outer,m88_outer)
    data=audit.checked_zip(audit.get(audit.checked_zip(m90_outer),audit.M90_NESTED))
    demand(result["M90_binary_equivalent_to_original_paired_M88"] is True
           and result["M74_high_frequency_log_removed_in_genuine_3_mode_CI"] is True
           and result["original_game_real_C_v4_route_observed"] is False,
           "original M88/M90 independent evidence not source-locked")
    return result,data

def add_c_v4_evidence(c):
    original=c.decode("utf-8")
    marker="experimental.m85RouteAudit = False"
    demand(original.count(marker)==1,
           "cannot safely derive opt-in versioned real v4 receipt from original C")
    mutated=original.replace(marker,"experimental.m85RouteAudit = True")
    old=audit.conf_data(original)
    new=audit.conf_data(mutated)
    demand({k for k in new if new.get(k)!=old.get(k)}==
           {"experimental.m85RouteAudit"} and
           new.get("experimental.m80ShaderV5")=="False" and
           new.get("experimental.m84S3Telemetry")=="False" and
           new.get("experimental.m78Profile")=="C",
           "C evidence receipt incorrectly enables shader/other instrumentation")
    return mutated.encode("utf-8")

def module_files():
    source=ROOT/"scripts/s4_m90_independent_field_audit.py"
    guide=ROOT/"docs/IPC-3.0-S4-M90-DIRECT-FIELD.md"
    demand(source.is_file() and guide.is_file(),
           "S4 complete field source or directly installable guide missing")
    files={FIELD_SCRIPT:source.read_bytes(),FIELD_GUIDE:guide.read_bytes()}
    source91=ROOT/"scripts/s4_m91_field_evidence.py"
    index91=ROOT/"docs/IPC-3.0-S4-M91-EXISTING-EVIDENCE.json"
    demand(source91.is_file() and index91.is_file(),
           "M91 independent game index and standalone tool missing")
    original=index91.read_bytes()
    verified=m91.parse_index(original)
    files[M91_RUN]=source91.read_bytes()
    files[M91_ORIGINAL]=original
    files[M91_MATRIX]=m91.dumped(m91.matrix(verified))
    files[M97_PLAN]=m91.dumped(m91.preregister(verified))
    return files

def build(m90_path,m88_path,output,module_output,source_sha):
    for target in (output,module_output):
        demand(not Path(target).exists(),
               "refuse overwrite previous source-locked S4 research delivery")
    demand(re.fullmatch("[0-9a-f]{40}",source_sha or "") is not None,
           "must pass actual S4 checkout HEAD Git SHA")
    m90_bytes=Path(m90_path).read_bytes()
    m88_bytes=Path(m88_path).read_bytes()
    verdict,game=exact_m90(m90_bytes,m88_bytes)
    additions=module_files()
    additions[C_AUDIT]=add_c_v4_evidence(game["measurement/configs/C.conf"])
    demand(not set(additions)&set(game) and not (MANIFEST in game) and
           not (DROPIN in game),"M90 original already contains S4 modified paths")
    overlay={
       "schema":"ldb.s4.m90.ready-measurement-overlay.v1",
       "S4_source_sha":source_sha,
       "target_exact_real_M90_source_sha":audit.M88_SOURCE,
       "target_exact_real_M90_CI_run":PINNED_RUN,
       "target_M90_original_game_zip_sha256":verdict[
           "original_nested_M90_game_candidate_sha256"],
       "original_real_M88_genuine_evidence_run":audit.M88_RUN,
       "original_official_DXVK_261_sha256":audit.DXVK_261,
       "module_files_sha256":{k:sha(v) for k,v in sorted(additions.items())},
       "C_evidence_overlay_changes_only_M85_route_counter":True,
       "M91_index_source":"M issue #53 reviewed original logs, not S4 original ZIP",
       "M97_pre_registration_present":True,
       "real_PresentMon_P99_available_for_M90_pilot":False,
       "timed_A_C_configuration_unchanged":True,
       "real_game_performance_proven":False,
       "no_runtime_binaries_changed":True,
    }
    additions[DROPIN]=jb(overlay)
    Path(module_output).parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(module_output,"x",zipfile.ZIP_DEFLATED) as z:
        for name,b in sorted(additions.items()):z.writestr(name,b)
    combined={**game,**additions}
    full={
       "schema":"ldb.s4.m90.complete-official261-field-payload.v1",
       "S4_source_sha":source_sha,
       "original_M90_game_zip_sha256":verdict[
           "original_nested_M90_game_candidate_sha256"],
       "original_M90_actions_artifact_sha256":sha(m90_bytes),
       "original_M88_actions_artifact_sha256":sha(m88_bytes),
       "original_M88_source_SHA":audit.M88_SOURCE,
       "original_M90_source_build_id":audit.obj(game,"M90-FULL-PAYLOAD.json")[
           "source_m85_build_id"],
       "same_M88_M90_x86_x64_DLLs_unmodified":True,
       "S4_measurement_module_only":True,
       "original_game_build_manifest_unchanged":True,
       "same_original_A_C_timing_configs":True,
       "M85_typed_proof_requires_explicit_C_v4_evidence_mode":True,
       "M74_hotlog_original_CI_zero":True,
       "M75_unisolated_always_on_counts_overhead_unknown":True,
       "gameplay_performance_P99_gain":None,
       "actual_game_v4_proven":False,
       "all_payload_sha256":{k:sha(v) for k,v in sorted(combined.items())},
    }
    combined[MANIFEST]=jb(full)
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,"x",zipfile.ZIP_DEFLATED) as z:
        for name,b in sorted(combined.items()):z.writestr(name,b)
    verify(output,module_output,m90_path)
    return {
        "full_game_experiment":str(output),
        "full_game_sha256":sha(Path(output).read_bytes()),
        "module_overlay":str(module_output),
        "module_overlay_sha256":sha(Path(module_output).read_bytes()),
        "original_game_binary_and_A_C_config_same":True,
        "complete_hashed_payload_count":len(full["all_payload_sha256"]),
        "new_M85_C_v4_evidence_profile_available":True,
        "requires_actual_game_frame_data":True,
    }

def verify(full_path,module_path=None,original_m90=None):
    combined=audit.checked_zip(Path(full_path).read_bytes())
    rec=audit.obj(combined,MANIFEST)
    demand(rec.get("schema")=="ldb.s4.m90.complete-official261-field-payload.v1",
           "unknown installed ready S4-M90 source identity")
    hashes=rec.get("all_payload_sha256")
    demand(isinstance(hashes,dict) and
           set(combined)==set(hashes)|{MANIFEST},
           "complete integrated M90/S4 payload inventory missing")
    for name,want in hashes.items():
        demand(re.fullmatch("[0-9a-f]{64}",want or "") and
               sha(combined[name])==want,
               "M90/S4 final payload mutated after assembly: "+name)
    original=audit.obj(combined,"M90-FULL-PAYLOAD.json")
    demand(original.get("schema")=="ldb.m90.research.field.payload.v1" and
           original.get("accepted_source_commit")==audit.M88_SOURCE and
           original.get("dxvk_261_sha256")==audit.DXVK_261,
           "S4 installed package replaced original experimental native source")
    for name,want in original["files"].items():
        demand(name in combined and sha(combined[name])==want,
               "S4 modified actual original game binary/config/data: "+name)
    module=audit.obj(combined,DROPIN)
    for name,want in module["module_files_sha256"].items():
        demand(name in combined and sha(combined[name])==want,
               "S4 module detached/mutated from its source manifest")
    demand(module.get("target_M90_original_game_zip_sha256")==
           rec.get("original_M90_game_zip_sha256") and
           module.get("original_official_DXVK_261_sha256")==audit.DXVK_261,
           "S4/bridge binary release identity drift")
    if module_path is not None:
        other=audit.checked_zip(Path(module_path).read_bytes())
        demand(set(other)==set(module["module_files_sha256"])|{DROPIN} and
               all(other[n]==combined[n] for n in other),
               "standalone direct module does not match real integrated ZIP")
    if original_m90 is not None:
        source=audit.checked_zip(Path(original_m90).read_bytes())
        game=audit.checked_zip(audit.get(source,audit.M90_NESTED))
        demand(all(game[n]==combined[n] for n in game) and
               len(game)==len(original["files"])+1,
               "original M90 package byte identity changed on integration")
        demand(sha(audit.get(source,audit.M90_NESTED))==
               rec["original_M90_game_zip_sha256"],
               "M90 original game source package SHA mismatch")
    demand(audit.conf_data(combined[C_AUDIT].decode())[
           "experimental.m85RouteAudit"]=="True",
           "C v4 receiver evidence mode not present")
    return {
       "schema":rec["schema"],
       "source_locked":True,
       "verified_integrated_members":len(hashes),
       "unchanged_game_binary_config_and_original_M90_receipts":True,
       "run_M85_C_v4_evidence_diagnostic_separately_from_timed_C":True,
       "real_game_FPS_gain":None,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    b=sub.add_parser("build")
    b.add_argument("--m90-original",type=Path,required=True)
    b.add_argument("--m88-original",type=Path,required=True)
    b.add_argument("--source-sha",required=True)
    b.add_argument("--out-full",type=Path,required=True)
    b.add_argument("--out-module",type=Path,required=True)
    v=sub.add_parser("verify")
    v.add_argument("--full",type=Path,required=True)
    v.add_argument("--module",type=Path)
    v.add_argument("--m90-original",type=Path)
    a=p.parse_args()
    if a.action=="build":
        result=build(a.m90_original,a.m88_original,a.out_full,a.out_module,
                     a.source_sha)
    else:result=verify(a.full,a.module,a.m90_original)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    try:main()
    except (InvalidM90Package,audit.InvalidM90,OSError,ValueError,zipfile.BadZipFile) as exc:
        print("S4_M90_PACKAGE_FAIL_CLOSED",exc,file=sys.stderr)
        raise SystemExit(2)

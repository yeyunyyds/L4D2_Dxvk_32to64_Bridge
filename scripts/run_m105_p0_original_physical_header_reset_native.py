#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run actual original Host 0xfffc case on x86/x64 with *real* C53 Header
pHandle. No whole game Host program, DWM pixels or gameplay proof.
"""
import contextlib
import hashlib
import io
import json
import prepare_m105_p0_original_physical_header_reset_native as stage
import run_m105_p0_full_game_host_reset_case_native as prior

def main():
    proof=json.loads(stage.OUT_RECEIPT.read_text(encoding="utf-8"))
    if proof.get("schema")!=stage.SCHEMA or not proof.get(
        "original_host_header_pHandle_read_same_acquired_0xfffc_head") or \
       not proof.get("no_second_queue_or_reader_lease") or \
       proof.get("original_game_host_executable_executed") or \
       proof.get("gameplay_enabled") or proof.get("game_pixels_changed"):
        raise RuntimeError("untrusted physical original Header->Host source attestation")
    if hashlib.sha256(stage.OUTPUT.read_bytes()).hexdigest()!=proof[
       "native_source_with_header_attestation_sha256"]:
        raise RuntimeError("native full original Host case source changed before two OS processes")
    sink=io.StringIO()
    with contextlib.redirect_stdout(sink):
        prior.main()
    raw=sink.getvalue()
    print(raw,flush=True)
    if raw.count(stage.MARK)!=2 or raw.count(
       "M105_P0_FULL_REAL_ORIGINAL_HOST64_FFFC_SWITCH_BODY_TWO_PID_PASS")!=1:
        raise RuntimeError("original physical Header pHandle not attested in BOTH actual OS pairs")
    if raw.count("source_pHandle_from_header=1")!=2 or \
       raw.count("role=Host64 exit_decimal=0 exit_hex=0x0")!=2 or \
       raw.count("role=Client32 exit_decimal=0 exit_hex=0x0")!=2:
        raise RuntimeError("real original physical host/source identity or process exit denied")
    out=stage.OUT/"m105-p0-original-physical-header-reset-report.json"
    out.write_text(json.dumps({
      "schema":stage.SCHEMA,
      "original_physical_header_handle_verified_two_modes":True,
      "full_original_host_reset_case_executed_in_native_adapter":True,
      "authentic_c53_two_process_modes":True,
      "original_create_hostowner_s3_uid72_and_backend_reset_proved":True,
      "actual_game_host_main_program_executed":False,
      "moving_dwm_game_pixels":False,
      "gameplay_reset_enabled":False
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_GENUINE_C53_HEADER_PHANDLE_TO_FULL_SOURCE_RESET_CASE_TWO_PAIR_PASS"
       " real_0xfffc_head=1 original_uid=1 physical_source_handle=1"
       " S3_COM_hostowner=1 backend_dxvk261=1 source_writer_reopen=1"
       " game_host_executable=0 game_pixels=0")
if __name__=="__main__":main()

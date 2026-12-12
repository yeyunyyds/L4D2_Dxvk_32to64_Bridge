#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Strict parser for S2 FR3 bounded Client summaries; NOT a frame-timer.

Original D3D9 raw entries, preexisting returns and queued Generic source
records have distinct meanings; physical bytes cover all Client PSCS queues.
No packet/FPS/long-frame claims can be derived from this parser.
"""
import argparse
import json
import re
from pathlib import Path

FAMILIES=("vsF","vsI","vsB","psF","psI","psB","tex")
COUNTER_FIELDS=tuple(f"{p}_{family}" for family in FAMILIES
             for p in ("raw","skipped","queued"))+(
  "physical_blocks","physical_bytes","wire_records_unknown"
)
META_FIELDS=("checkpoint_reason","checkpoint_uid","checkpoint_device",
             "client_pid","reset_commands_queued","present_commands_queued")
FIELDS=COUNTER_FIELDS+META_FIELDS
REASONS={1:"volume",2:"first_queued_present",3:"periodic_queued_present",
         4:"reset_command_queued",5:"destroy_command_queued"}
MARKER="LDB S2 FR3 counts "
TOKEN=re.compile(r"^([a-zA-Z][a-zA-Z0-9_]*)=([0-9]+)$")
U64=(1<<64)-1


def parse(text):
    samples=[]
    for number,line in enumerate(text.splitlines(),1):
        if MARKER not in line:continue
        payload=line.split(MARKER,1)[1].strip()
        tokens=payload.split()
        fields={}
        for token in tokens:
            hit=TOKEN.fullmatch(token)
            if not hit:
                raise ValueError(f"FR3 malformed summary token at line {number}: {token[:80]}")
            key,value=hit.group(1),int(hit.group(2))
            if key in fields or key not in FIELDS or value>U64:
                raise ValueError(f"FR3 invalid/duplicate/overflow field {key} line {number}")
            fields[key]=value
        if set(fields)!=set(FIELDS):
            raise ValueError(f"FR3 missing/extra summary fields line {number}: {sorted(set(FIELDS)-set(fields))}")
        reason=fields["checkpoint_reason"]
        if reason not in REASONS or fields["client_pid"]==0:
            raise ValueError(f"FR4 invalid checkpoint reason/pid line {number}")
        if reason==2 and fields["present_commands_queued"]!=1:
            raise ValueError(f"FR4 impossible first queued Present line {number}")
        if reason==3 and (fields["present_commands_queued"]==0 or
                           fields["present_commands_queued"]%256!=0):
            raise ValueError(f"FR4 invalid periodic queued Present line {number}")
        if reason==4 and fields["reset_commands_queued"]==0:
            raise ValueError(f"FR4 queued Reset epoch is zero line {number}")
        if samples:
            previous=samples[-1]["counts"]
            regressed=[key for key in COUNTER_FIELDS+(
                "reset_commands_queued","present_commands_queued")
                if fields[key]<previous[key]]
            if regressed:
                raise ValueError(f"FR4 source counter rollback line {number}: {regressed}")
            if fields["client_pid"]!=previous["client_pid"]:
                raise ValueError(f"FR4 cannot merge different x86 Client PID at line {number}")
        samples.append({"line":number,"counts":fields})
    if not samples:raise ValueError("FR3 no complete bounded Client summary")
    return samples


def analyze(text,receipt=None):
    samples=parse(text)
    first,last=samples[0]["counts"],samples[-1]["counts"]
    delta={k:last[k]-first[k] for k in COUNTER_FIELDS} if len(samples)>1 else None
    checkpoint={
        "reason":REASONS[last["checkpoint_reason"]],
        "uid":last["checkpoint_uid"],
        "device":last["checkpoint_device"],
        "client_pid":last["client_pid"],
        "reset_commands_queued":last["reset_commands_queued"],
        "present_commands_queued":last["present_commands_queued"],
    }
    label="unattested" if receipt is None else "receipt-present-not-log-session-matched"
    if receipt is not None:
        standalone=(
            receipt.get("variant")=="pscs-native-s2-fr3-readonly"
            and receipt.get("audit_compile_definition")=="LDB_PSCS_S2_READ_ONLY_AUDIT=1"
            and receipt.get("audit_client_only") is True
            and receipt.get("audit_read_only") is True
            and receipt.get("audit_default_enabled") is False
            and receipt.get("fr4_checkpoint_schema_version")==2
            and receipt.get("summary_first_queued_present") is True
            and receipt.get("summary_every_queued_presents")==256
            and receipt.get("client_counters_runtime_opt_in")=="LDB_S2_CLIENT_COUNTERS=1"
            and receipt.get("client_counters_runtime_default_enabled") is False
        )
        composed=(
            receipt.get("variant")=="pscs-native-c53-dxvk-shared-host"
            and receipt.get("m78_s2_fr3_x86_client_only") is True
            and receipt.get("m78_s2_fr3_compiled_flag")=="LDB_PSCS_S2_READ_ONLY_AUDIT=1"
            and receipt.get("m78_s2_fr3_read_only") is True
            and receipt.get("s2_fr6_ready_source_locked") is True
            and receipt.get("s2_fr6_client_log_post_unlock") is True
            and receipt.get("s2_fr6_client_bridge_conf_key")=="client.s2Fr6Counters"
            and receipt.get("s2_fr6_client_runtime_default_on") is False
            and len(receipt.get("s2_fr6_client_source_sha256",""))==64
        )
        if receipt.get("gameplay_validated") is not False or not (standalone or composed):
            raise ValueError("S2 FR6 incompatible paired or standalone Client source receipt")
    return {
      "mode":"S2_FR3_READ_ONLY_CLIENT_EXACT_ONLY",
      "summary_count":len(samples),
      "first_line":samples[0]["line"],
      "last_line":samples[-1]["line"],
      "last_cumulative":last,
      "last_checkpoint":checkpoint,
      "checkpoints":[{
          "line":sample["line"],
          "reason":REASONS[sample["counts"]["checkpoint_reason"]],
          "checkpoint_uid":sample["counts"]["checkpoint_uid"],
          "device":sample["counts"]["checkpoint_device"],
          "client_pid":sample["counts"]["client_pid"],
          "queued_reset_epoch":sample["counts"]["reset_commands_queued"],
          "queued_present_count":sample["counts"]["present_commands_queued"],
      } for sample in samples],
      "delta_between_first_and_last":delta,
      "source_op":{k:{
        "raw":last["raw_"+k],"existingSkipped":last["skipped_"+k],
        "queued":last["queued_"+k],
        "safeToSuppress":None,
        "unattributed":None
      } for k in FAMILIES},
      "provenance_status":label,
      "source_build_id":receipt.get("build_id") if receipt else None,
      "physical_bytes_scope":"all x86 Client PSCS writer queues, NOT only 7 source APIs",
      "counters_are_concurrent_not_synchronized_per_frame":True,
      "uid_may_wrap":True,
      "queued_presents_are_not_displayed_frames":True,
      "reset_epoch_counts_queued_commands_not_host_success":True,
      "observed_frame_times":None,
      "game_fps":None,
      "source_elision_performance_benefit":None,
      "warning":"Raw - existing skip - queued includes errors, asynchronous samples, and uninstrumented paths; it is NOT an eliminable command count."
    }


def main():
    p=argparse.ArgumentParser()
    p.add_argument("client_log",type=Path)
    p.add_argument("--build-info",type=Path)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    receipt=json.loads(a.build_info.read_text(encoding="utf-8")) if a.build_info else None
    result=analyze(a.client_log.read_text(encoding="utf-8",errors="replace"),receipt)
    payload=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if a.out:a.out.write_text(payload,encoding="utf-8")
    else:print(payload,end="")
    print("S2_FR3_STRICT_SOURCE_COUNTS_PARSED_NO_FPS_CLAIM",file=__import__("sys").stderr)

if __name__=="__main__":
    main()

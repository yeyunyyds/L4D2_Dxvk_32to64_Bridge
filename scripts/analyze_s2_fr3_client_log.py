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
FIELDS=tuple(f"{p}_{family}" for family in FAMILIES
             for p in ("raw","skipped","queued"))+(
  "physical_blocks","physical_bytes","wire_records_unknown"
)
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
        if samples:
            previous=samples[-1]["counts"]
            regressed=[key for key in FIELDS if fields[key]<previous[key]]
            if regressed:
                # May be a process/session Reset: DO NOT concatenate.
                raise ValueError(f"FR3 source counter rollback line {number}: {regressed}")
        samples.append({"line":number,"counts":fields})
    if not samples:raise ValueError("FR3 no complete bounded Client summary")
    return samples


def analyze(text,receipt=None):
    samples=parse(text)
    first,last=samples[0]["counts"],samples[-1]["counts"]
    delta={k:last[k]-first[k] for k in FIELDS} if len(samples)>1 else None
    label="unattested"
    if receipt is not None:
        original=(receipt.get("variant")=="pscs-native-s2-fr3-readonly"
            and receipt.get("audit_compile_definition")=="LDB_PSCS_S2_READ_ONLY_AUDIT=1"
            and receipt.get("audit_client_only") is True
            and receipt.get("audit_read_only") is True
            and receipt.get("audit_default_enabled") is False
            and receipt.get("gameplay_validated") is False)
        integrated=(receipt.get("variant")=="pscs-native-c53-dxvk-shared-host"
            and receipt.get("m78_s2_fr3_compiled_flag")=="LDB_PSCS_S2_READ_ONLY_AUDIT=1"
            and receipt.get("m78_s2_fr3_x86_client_only") is True
            and receipt.get("m78_s2_fr3_read_only") is True
            and receipt.get("gameplay_validated") is False)
        if not (original or integrated):
            raise ValueError("FR3 supplied build receipt not the source-locked x86-only experiment")
        # A packaged declaration alone cannot prove real Client log identity
        # or the actual x86-only compiler flags. CI verifies compile_commands
        # separately and raw log must still match the actual game PID/session.
        label=("paired-M78-source-receipt-present-compiler-and-session-unmatched"
               if integrated else "receipt-present-not-log-session-matched")
    return {
      "mode":"S2_FR3_READ_ONLY_CLIENT_EXACT_ONLY",
      "summary_count":len(samples),
      "first_line":samples[0]["line"],
      "last_line":samples[-1]["line"],
      "last_cumulative":last,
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

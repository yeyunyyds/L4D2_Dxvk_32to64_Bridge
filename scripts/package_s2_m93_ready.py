#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 M93 directly importable C++17 x86/x64 + strict source diagnostic module.

Source-only. No game, Host, Client or DXVK binary replacement. Prebuilt x86
and x64 PE executables are independent TEST tools, not L4D2 plugins.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="ldb.s2.m93.integration-ready-source-module.v1"
MANIFEST="S2-M93-FULL-PAYLOAD.json"
EXPECTED_DXVK="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
SOURCE={
    "include/s2_m93_lossless_compact.h":
        ROOT/"experiments/ipc-3.0/core/s2_m93_lossless_compact.h",
    "include/s2_m93_diagnostic_seam.h":
        ROOT/"experiments/ipc-3.0/core/s2_m93_diagnostic_seam.h",
    "scripts/s2_m93_provenance.py":ROOT/"scripts/s2_m93_provenance.py",
    "scripts/s2_m93_counterfactual.py":ROOT/"scripts/s2_m93_counterfactual.py",
    "scripts/s2_m90_source_reduction.py":ROOT/"scripts/s2_m90_source_reduction.py",
    "scripts/analyze_s2_fr3_client_log.py":
        ROOT/"scripts/analyze_s2_fr3_client_log.py",
    "scripts/s2_m93_bench_review.py":ROOT/"scripts/s2_m93_bench_review.py",
    "tests/test_s2_m93_provenance.py":ROOT/"tests/test_s2_m93_provenance.py",
    "tests/test_s2_m93_counterfactual.py":
        ROOT/"tests/test_s2_m93_counterfactual.py",
    "tests/test_s2_m93_cross_arch.cpp":
        ROOT/"tests/ipc-3.0/test_s2_m93_cross_arch.cpp",
    "README.md":ROOT/"docs/IPC-3.0-S2-M93-MODULE-README.md",
}
EVIDENCE={
    "bin/s2_m93_x86.exe":"s2_m93_x86.exe",
    "bin/s2_m93_x64.exe":"s2_m93_x64.exe",
    "evidence/source-wire.original":"s2-wire.original",
    "evidence/candidate-wire.compact":"s2-wire.compact",
    "evidence/x86-cpu-12-trials.txt":"x86-cpu-and-actual-wire-bytes.txt",
    "evidence/x86-12-trial-CPU-review.json":"x86-12-trial-CPU-review.json",
    "evidence/x86-source-events.jsonl":"x86-client-original-events.jsonl",
    "evidence/x64-host-events.jsonl":"x64-host-actual-consume.jsonl",
    "evidence/x86-x64-correlated-fixture.json":"x86-x64-UID-HRESULT-PROVENANCE.json",
    "evidence/actual-MSVC-build-receipt.json":"S2-M93-MSVC-RECEIPT.json",
}
def need(value,message):
    if not value:raise ValueError("S2 M93 package fail closed: "+message)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def arch(pe):
    need(len(pe)>=0x40 and pe[:2]==b"MZ","missing actual MSVC PE executable")
    addr=struct.unpack_from("<I",pe,0x3c)[0]
    need(addr+6<len(pe) and pe[addr:addr+4]==b"PE\x00\x00",
         "invalid native Windows PE header")
    return struct.unpack_from("<H",pe,addr+4)[0]

def complete(evidence,source_sha):
    need(re.fullmatch(r"[0-9a-f]{40}",source_sha) is not None,
         "exact real source SHA not specified")
    for name,src in SOURCE.items():
        need(src.is_file(),"missing importable source "+name)
    raw={name:src.read_bytes() for name,src in SOURCE.items()}
    for name,basename in EVIDENCE.items():
        f=evidence/basename
        need(f.is_file() and not f.is_symlink(),"missing actual native proof "+basename)
        raw[name]=f.read_bytes()
    need(arch(raw["bin/s2_m93_x86.exe"])==0x14c,
         "x86 native Encoder was not actually compiled as Windows x86")
    need(arch(raw["bin/s2_m93_x64.exe"])==0x8664,
         "x64 native Decoder was not actually compiled as Windows x64")
    r=json.loads(raw["evidence/actual-MSVC-build-receipt.json"])
    need(r.get("cross_process_ipc_executed") is False and
         r.get("game_binary_modified") is False and
         r.get("confirmed_semantic_command_deletion")==0 and
         r.get("actual_game_fps") is None and
         r.get("real_pscs_physical_bytes") is None,
         "native receipt incorrectly claims real game/production IPC")
    need(r.get("true_win_x86_encoder")==sha(raw["bin/s2_m93_x86.exe"]) and
         r.get("true_win_x64_decoder")==sha(raw["bin/s2_m93_x64.exe"]),
         "MSVC x86/x64 compiler identity SHA differs")
    literal=raw["evidence/source-wire.original"]
    compact=raw["evidence/candidate-wire.compact"]
    need(sha(literal)==r.get("original_literal_wire_sha") and
         sha(compact)==r.get("compact_candidate_wire_sha") and
         len(literal)==r.get("original_literal_wire_bytes") and
         len(compact)==r.get("actual_compact_candidate_wire_bytes") and
         len(compact)<len(literal),
         "actual x86 encoded bytes do not match independently decoded receipt")
    cpu=json.loads(raw["evidence/x86-12-trial-CPU-review.json"])
    need(cpu.get("schema")=="ldb.s2.m93.real-x86-cpu-and-serialized-bytes.v1" and
         cpu.get("real_win_x86_executable_sha256")==sha(raw["bin/s2_m93_x86.exe"]) and
         cpu.get("same_executable_cpu_repeated") is True and
         cpu.get("game_P99") is None and
         all(cpu.get("loads",{}).get(mode,{}).get("sample_count")==12
             for mode in ("shader_reuse","high_churn")),
         "native reversible 12-pair CPU source proof missing")
    p=json.loads(raw["evidence/x86-x64-correlated-fixture.json"])
    need(p.get("schema")=="ldb.s2.m93.correlated.v1" and
         p.get("source_to_host_all_state_setters_proven") is True and
         p.get("new_safe_elision_proven") is False and
         p.get("totals",{}).get("host_consumed_exact_match")==2 and
         p.get("dxvk_sha256")==EXPECTED_DXVK and
         p.get("actual_game_fps") is None,
         "cross-architecture typed synthetic provenance fixture missing")
    manifest={
       "schema":SCHEMA,
       "source_commit":source_sha,
       "backend_origin":"official DXVK 2.6.1 branch; no backend DLL included",
       "dxvk261_sha_for_provenance_schema":EXPECTED_DXVK,
       "includes_l4d2_game_runtime_binaries":False,
       "includes_only_x86_and_x64_test_PE":True,
       "rewrites_existing_pscs_wire":False,
       "deletes_original_UID_or_reply":False,
       "actual_crossprocess_bridge_ipc_tested":False,
       "real_game_tested":False,
       "proved_new_command_elision":0,
       "payload_files_sha256":{name:sha(blob) for name,blob in sorted(raw.items())},
    }
    return raw,manifest

def verify(contents):
    need(MANIFEST in contents,"manifest missing")
    m=json.loads(contents[MANIFEST])
    need(m.get("schema")==SCHEMA and
         m.get("includes_l4d2_game_runtime_binaries") is False and
         m.get("actual_crossprocess_bridge_ipc_tested") is False and
         m.get("real_game_tested") is False and
         m.get("proved_new_command_elision")==0,
         "module has an unsupported game or suppression claim")
    digests=m.get("payload_files_sha256")
    need(isinstance(digests,dict) and
         set(digests)==set(contents)-{MANIFEST} and
         set(digests)==set(SOURCE)|set(EVIDENCE),
         "missing, unlisted or modified compiled module file")
    for name,h in digests.items():
        need(sha(contents[name])==h,"tampered content "+name)
    return m

def create(evidence,out,source_sha):
    need(not out.exists(),"refuse overwrite previous verified ZIP")
    raw,manifest=complete(evidence,source_sha)
    raw[MANIFEST]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as zipout:
        for name,blob in sorted(raw.items()):
            zipout.writestr(name,blob)
    with zipfile.ZipFile(out) as zipped:
        need(len(zipped.namelist())==len(set(zipped.namelist())),
             "duplicate ZIP entry, possible replacement")
        verify({name:zipped.read(name) for name in zipped.namelist()})
    (out.parent/(out.name+".sha256")).write_text(
        sha(out.read_bytes())+"  "+out.name+"\n",encoding="utf-8")
    print("S2_M93_SINGLE_SOURCE_X86_X64_PROVENANCE_COMPACT_MODULE_READY_PASS",
          len(raw)-1,sha(out.read_bytes()))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--source-commit",required=True)
    a=p.parse_args()
    create(a.evidence,a.out,a.source_commit)
if __name__=="__main__":main()

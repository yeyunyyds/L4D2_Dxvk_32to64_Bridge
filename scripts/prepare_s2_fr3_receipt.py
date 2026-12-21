#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 FR3: distinct, source-locked read-only Client-only experimental receipt."""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL

R=ROOT/"work/ipc-full-build.json"
EXTRA=("c49_shader_overlap.h","s2_client_publication_audit.h",
       "s2_client_capture_ring.h","s2_fr3_live_hooks.h")
FLAG="LDB_PSCS_S2_READ_ONLY_AUDIT=1"
VARIANT="pscs-native-s2-fr3-readonly"

def main():
    receipt=json.loads(R.read_text(encoding="utf-8"))
    if receipt.get("variant")!="pscs-native" or receipt.get("gameplay_validated") is not False:
        raise RuntimeError("FR3 requires a fresh unvalidated Native PSCS receipt")
    hashes=dict(receipt.get("source_hashes",{}))
    for h in EXTRA:
        dest=UTIL/"ipc_full"/h
        original=ROOT/"experiments/ipc-3.0/core"/h
        # Windows checkout may use CRLF in repo sources, while the
        # prepared overlay explicitly emits LF. Check canonical text and
        # hash the ACTUAL built file, not the checkout's line endings.
        if not dest.is_file() or dest.read_text(encoding="utf-8")!=original.read_text(encoding="utf-8"):
            raise RuntimeError("FR3 helper copy differs from frozen source: "+h)
        hashes[dest.relative_to(ROOT).as_posix()]=hashlib.sha256(dest.read_bytes()).hexdigest()
    prepared=json.loads((ROOT/"work/s2-fr3-real-client/overlay-manifest.json").read_text())
    for path,entry in prepared.items():
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=entry["after"]:
            raise RuntimeError("FR3 installed source identity changed: "+path)
    client=(UTIL.parent/"client/d3d9_device.cpp").read_text(encoding="utf-8")
    bridge=(UTIL/"util_bridgecommand.cpp").read_text(encoding="utf-8")
    stream=(UTIL/"ipc_full/pscs_stream.h").read_text(encoding="utf-8")
    if client.count("ldb_s2_fr3::original(")!=7 or client.count("ldb_s2_fr3::existingSkip(")!=2:
        raise RuntimeError("FR3 raw API or actual existing skip hook count wrong")
    if ("fr3ActuallyFinished" not in bridge or
        "ldb_s2_fr3::committed(" not in bridge or
        "ldb_s2_fr3::checkpoint(" not in bridge or
        "IDirect3DDevice9Ex_Present" not in bridge or
        "IDirect3DSwapChain9_Present" not in bridge or
        "IDirect3DDevice9Ex_ResetEx" not in bridge or
        "IDirect3DDevice9Ex_Destroy" not in bridge or
        "checkpoint_reason=%llu" not in bridge):
        raise RuntimeError("FR4 actual Generic Command/Present/Reset/Destroy checkpoint missing")
    if "ldb_s2_fr3::physical(used);" not in stream:
        raise RuntimeError("FR3 physical PSCS block publication hook missing")
    # FR5 lock-order guarantee on the actual *generated* Client TU.
    # A Logger call under the original Device mutex can perturb game
    # P99 or cause a wait-chain inversion: fail source attestation unless
    # the queued-command snapshot precedes UID advance and the bounded
    # log runs strictly AFTER original lock release and command counter.
    if bridge.count("DECL_COMMAND_FUNC(, ~Command) {")!=1:
        raise RuntimeError("FR5 original Command destructor source identity drift")
    destructor=bridge.split("DECL_COMMAND_FUNC(, ~Command) {",1)[1]
    markers=(
        "fr4Snapshot.emplace(ldb_s2_fr3::summary());",
        "++s_cmdUID;",
        "s_pWriterChannel->m_mutex.unlock();",
        "++s_cmdCounter;",
        'Logger::info(format_string("LDB S2 FR3 counts '
    )
    positions=[destructor.find(marker) for marker in markers]
    if any(i<0 for i in positions) or positions!=sorted(positions) or len(set(positions))!=len(positions):
        raise RuntimeError("FR5 Client log must occur only after native UID, unlock and counter updates")
    if destructor.count('Logger::info(format_string("LDB S2 FR3 counts ')!=1:
        raise RuntimeError("FR5 Client summary must log only once per checkpoint")
    if ("if (fr4Snapshot.has_value())" not in destructor or
        "fr4Snapshot.emplace(ldb_s2_fr3::summary());" not in destructor):
        raise RuntimeError("FR5 non-allocating, sparse log snapshot guard missing")
    if "ExactCounters fr4Snapshot{}" in destructor:
        raise RuntimeError("FR5 forbids large per-command zeroed stack snapshot")

    fingerprint=hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    receipt.update(
        variant=VARIANT,
        build_id="ldb-pscs-s2-fr3-audit+"+fingerprint[:16],
        audit_compile_definition=FLAG,
        audit_client_only=True,
        audit_read_only=True,
        audit_default_enabled=False,
        compiled_live_client_source=True,
        source_hashes=hashes,
        protocol_source_sha256=fingerprint,
        original_opcode_families=("VSFloat","VSInt","VSBool","PSFloat","PSInt","PSBool","Texture"),
        actual_existing_skip_families=("VSFloat",),
        physical_bytes_scope="all x86 Client PSCS writer blocks, not per-device-only",
        summary_every_committed=65536,
        summary_first_queued_present=True,
        summary_every_queued_presents=256,
        summary_queued_reset_destroy=True,
        fr4_checkpoint_schema_version=2,
        client_log_outside_writer_lock=True,
        client_log_after_original_uid_and_unlock=True,
        client_counters_runtime_opt_in="LDB_S2_CLIENT_COUNTERS=1",
        client_counters_runtime_default_enabled=False,
        client_counters_runtime_latched=True,
        no_direct_detail_events=True,
        game_tested=False,gameplay_validated=False,release_version=None,
        install_document="docs/IPC-3.0-S2-FR3-REAL-CLIENT-INTEGRATION.md"
    )
    R.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("S2_FR3_SOURCE_LOCKED_CLIENT_ONLY_READ_ONLY_RECEIPT_PASS",receipt["build_id"])

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 FR3: verify actual matched three-role compiled and packaged artifacts."""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT

BRIDGE=ROOT/".deps/dxvk-remix/bridge"
D=ROOT/"dist/pscs-native-s2-fr3-readonly"
FLAG="LDB_PSCS_S2_READ_ONLY_AUDIT=1"

def verify():
    receipt=json.loads((D/"BUILD-INFO.json").read_text(encoding="utf-8"))
    if receipt.get("variant")!="pscs-native-s2-fr3-readonly":
        raise RuntimeError("FR3 wrong packaged experimental mode")
    for key in ("audit_client_only","audit_read_only","compiled_live_client_source"):
        if receipt.get(key) is not True:raise RuntimeError("FR3 missing proof flag "+key)
    for key in ("audit_default_enabled","gameplay_validated","game_tested"):
        if receipt.get(key) is not False:raise RuntimeError("FR3 unsafe flag "+key)
    if receipt.get("release_version") is not None or receipt.get("audit_compile_definition")!=FLAG:
        raise RuntimeError("FR3 would be mistaken for release or other experiment")
    if (receipt.get("fr4_checkpoint_schema_version")!=2 or
        receipt.get("summary_first_queued_present") is not True or
        receipt.get("summary_every_queued_presents")!=256 or
        receipt.get("summary_queued_reset_destroy") is not True or
        receipt.get("client_log_outside_writer_lock") is not True or
        receipt.get("client_log_after_original_uid_and_unlock") is not True or
        receipt.get("client_counters_runtime_opt_in")!="LDB_S2_CLIENT_COUNTERS=1" or
        receipt.get("client_counters_runtime_default_enabled") is not False or
        receipt.get("client_counters_runtime_latched") is not True):
        raise RuntimeError("FR4 real x86 Client checkpoint schema missing from matched package")
    evidence={}
    for role in ("_ipcFull_x86","_ipcFull_x64","_ipcFull_x86_server"):
        file=BRIDGE/role/"compile_commands.json"
        cmds=json.loads(file.read_text(encoding="utf-8"))
        flagged=[x for x in cmds if FLAG in x.get("command","")]
        if role=="_ipcFull_x86":
            targets=(
                "/src/client/d3d9_device.cpp",
                "/src/util/util_bridgecommand.cpp"
            )
            for target in targets:
                found=[x for x in cmds if x["file"].replace(chr(92),"/").lower().endswith(target)]
                if not found or not all(FLAG in x["command"] for x in found):
                    raise RuntimeError("FR3 Client missing exact compiler flag "+target)
            if not flagged:raise RuntimeError("FR3 missing x86 Client-only flag")
        elif flagged:
            raise RuntimeError("FR3 instrumentation spilled into Host: "+role)
        evidence[role]={"compiler_records":len(cmds),"instrumented":len(flagged)}
    for name,sha in receipt["files"].items():
        if hashlib.sha256((D/name).read_bytes()).hexdigest()!=sha:
            raise RuntimeError("FR3 package SHA differs: "+name)
    source_hashes=receipt.get("source_hashes",{})
    for relative,sha in source_hashes.items():
        if relative.startswith(".deps/dxvk-remix/bridge/"):
            if hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()!=sha:
                raise RuntimeError("FR3 source different from frozen Client/Host receipt: "+relative)
    print("S2_FR3_ACTUAL_X86_CLIENT_ONLY_COMPILER_FLAG_BUILD_AND_SOURCE_SHA_PASS",
          receipt["build_id"],json.dumps(evidence,sort_keys=True))
    return receipt

if __name__=="__main__":
    verify()

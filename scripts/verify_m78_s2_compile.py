#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Actual 3-role compile_commands gate for one opt-in S2 FR3 paired build."""
import json
import hashlib
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT

B=ROOT/".deps/dxvk-remix/bridge"
DIST=ROOT/"dist/pscs-native-c53-dxvk-shared-host"
FLAG="LDB_PSCS_S2_READ_ONLY_AUDIT=1"
def main():
    receipt=json.loads((DIST/"BUILD-INFO.json").read_text(encoding="utf-8"))
    if (receipt.get("variant")!="pscs-native-c53-dxvk-shared-host"
        or receipt.get("m78_s2_fr3_x86_client_only") is not True
        or receipt.get("m78_s2_fr3_compiled_flag")!=FLAG
        or receipt.get("gameplay_validated") is not False
        or receipt.get("s2_fr6_ready_source_locked") is not True
        or receipt.get("s2_fr6_client_bridge_conf_key")!="client.s2Fr6Counters"
        or receipt.get("s2_fr6_client_runtime_default_on") is not False
        or receipt.get("s2_fr6_client_log_post_unlock") is not True
        or len(receipt.get("s2_fr6_client_source_sha256",""))!=64):
        raise RuntimeError("M78 paired compiled package identity wrong")
    proof={}
    for role in ("_ipcFull_x86","_ipcFull_x64","_ipcFull_x86_server"):
        commands=json.loads((B/role/"compile_commands.json").read_text(encoding="utf-8"))
        flagged=[row for row in commands if FLAG in row.get("command","")]
        if role=="_ipcFull_x86":
            for tail in ("/src/client/d3d9_device.cpp","/src/util/util_bridgecommand.cpp"):
                target=[row for row in commands if row.get("file","").replace(chr(92),"/").lower().endswith(tail)]
                if not target or not all(FLAG in row["command"] for row in target):
                    raise RuntimeError("M78 S2 original Client TU missing compiled audit: "+tail)
            if len(flagged)!=len(commands):
                raise RuntimeError("M78 S2 not all Client TUs covered by same opt-in")
        elif flagged:
            raise RuntimeError("M78 S2 compiler flag contaminates x64/x86 Host: "+role)
        proof[role]={"compiled_tus":len(commands),"fr3_tus":len(flagged)}
    for path,expected in receipt["files"].items():
        if hashlib.sha256((DIST/path).read_bytes()).hexdigest()!=expected:
            raise RuntimeError("M78 S2 original paired executable digest drift: "+path)
    print("M78_S2_FR3_REAL_X86_CLIENT_X64_HOST_ALL_ROLES_SOURCE_BINARY_PASS",
          receipt["build_id"],json.dumps(proof,sort_keys=True))
if __name__=="__main__":
    main()

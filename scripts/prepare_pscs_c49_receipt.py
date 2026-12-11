#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C49 read-only Client audit identity, never an installable release."""
import hashlib
import json
from pathlib import Path
from prepare_pscs_c49_client import ROOT,BRIDGE

R=ROOT/"work/ipc-full-build.json"
FILES=("src/util/ipc_full/c49_shader_overlap.h",
       "src/util/util_bridgecommand.cpp",
       "src/util/util_bridgecommand.h",
       "src/client/d3d9_device.cpp")
def frozen(receipt,files):
    if receipt.get("variant")!="pscs-native" or receipt.get("gameplay_validated") is not False:
        raise ValueError("C49 requires a fresh unvalidated PSCS Native receipt")
    hashes=receipt.get("source_hashes",{})
    for rel in FILES:
        key=".deps/dxvk-remix/bridge/"+rel
        if rel not in files or hashes.get(key)!=hashlib.sha256(files[rel]).hexdigest():
            raise ValueError("C49 source identity mismatch: "+rel)
    if (b"LDB_PSCS_C49_AUDIT" not in files["src/util/util_bridgecommand.cpp"] or
        b"LDB_C49_SHADER_NOTE" not in files["src/client/d3d9_device.cpp"]):
        raise ValueError("C49 shader generic/native hooks missing")
    r=dict(receipt)
    # C49 does not change protocol bytes; builds still require unique
    # distribution identity so Client and Hosts cannot be mixed.
    suffix=hashlib.sha256((r["protocol_source_sha256"]+"|C49|Client-only|read-only").encode()).hexdigest()
    r.update(variant="pscs-native-c49-audit",
             build_id="ldb-pscs-c49-audit+"+suffix[:16],
             audit_compile_definition="LDB_PSCS_C49_AUDIT=1",
             audit_read_only=True,
             audit_default_enabled=False,
             audit_warning="C49 structural overlap candidate observer; NOT safe elimination; optional response, StateBlock and getter parity remain unproven.",
             game_tested=False,gameplay_validated=False,release_version=None,
             install_document="docs/IPC-3.0-CANDIDATE49-CLIENT-SHADER-AUDIT.md")
    return r

def main():
    receipt=json.loads(R.read_text(encoding="utf-8"))
    files={k:(BRIDGE/k).read_bytes() for k in FILES}
    new=frozen(receipt,files)
    R.write_text(json.dumps(new,indent=2)+"\n",encoding="utf-8")
    print("C49_READ_ONLY_CLIENT_AUDIT_RECEIPT_PASS",new["build_id"])

if __name__=="__main__":
    main()

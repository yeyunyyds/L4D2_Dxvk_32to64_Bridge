#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Convert an already frozen PSCS native receipt to an opt-in C41 diagnostic build.

Run after prepare_pscs_native_build.py; Client and both Hosts must be rebuilt
with the new build identity. This does NOT change the wire/protocol build hash.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "work/ipc-full-build.json"
DEFINITION = "LDB_PSCS_C39_DRY_RUN=1"
DIAGNOSTIC_VARIANT = "pscs-native-c41-diagnostic"


def make_diagnostic_receipt(receipt: dict, observer_source: bytes) -> dict:
    if receipt.get("variant") != "pscs-native" or not receipt.get("build_id", "").startswith(
        "ldb-pscs-native-dev+"
    ):
        raise ValueError("C41 must start from the standard frozen native receipt")
    if receipt.get("gameplay_validated") or receipt.get("release_version"):
        raise ValueError("C41 refuses validated/release input")
    hashes = receipt.get("source_hashes", {})
    observer_key = ".deps/dxvk-remix/bridge/src/util/ipc_full/c39_native_observer.h"
    if hashes.get(observer_key) != hashlib.sha256(observer_source).hexdigest():
        raise ValueError("C41 observer does not match frozen source identity")
    if b"C39NativeObserver" not in observer_source:
        raise ValueError("C41 observer implementation missing")
    protocol_hash = receipt.get("protocol_source_sha256", "")
    if len(protocol_hash) != 64 or any(c not in "0123456789abcdef" for c in protocol_hash):
        raise ValueError("C41 invalid frozen protocol digest")
    fingerprint = hashlib.sha256(json.dumps({
        "protocol_source_sha256": protocol_hash,
        "compiler_definition": DEFINITION,
        "client_role": "x86",
        "host_roles": ["x86", "x64"],
        "format": "C41-diagnostic-only-v1",
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    out = dict(receipt)
    out.update(
        variant=DIAGNOSTIC_VARIANT,
        build_id="ldb-pscs-c41diag+" + fingerprint[:16],
        diagnostic_enabled=True,
        diagnostic_compile_definition=DEFINITION,
        diagnostic_client_role="x86",
        diagnostic_host_definitions=[],
        diagnostic_source_digest=fingerprint,
        install_document="docs/IPC-3.0-CANDIDATE41-DIAGNOSTIC.md",
        gameplay_validated=False,
        game_tested=False,
        release_version=None,
    )
    return out


def main() -> None:
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    observer = ROOT / ".deps/dxvk-remix/bridge/src/util/ipc_full/c39_native_observer.h"
    out = make_diagnostic_receipt(receipt, observer.read_bytes())
    RECEIPT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("C41_DIAGNOSTIC_IDENTITY_PASS", out["build_id"])


if __name__ == "__main__":
    main()

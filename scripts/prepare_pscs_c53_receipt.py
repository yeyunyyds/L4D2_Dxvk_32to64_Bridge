#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C53 non-release receipt, where the actual Host and x64 test share the
resource-ID->Host COM mapping algorithm. No new runtime capability claimed.
"""
import hashlib
import json
from pathlib import Path
import prepare_pscs_c51_receipt as c51

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "work/ipc-full-build.json"
SOURCE = c51.SOURCE + (c51.BASE+"src/util/ipc_full/c53_host_resource_snapshot.h",)


def freeze(receipt, files):
    if receipt.get("variant") != "pscs-native" or receipt.get("gameplay_validated") is not False:
        raise ValueError("C53 requires fresh unvalidated native source")
    protocol = receipt.get("protocol_source_sha256", "")
    if len(protocol) != 64 or any(c not in "0123456789abcdef" for c in protocol):
        raise ValueError("C53 invalid protocol identity")
    for key in SOURCE:
        if key not in files or receipt.get("source_hashes", {}).get(key) != hashlib.sha256(files[key]).hexdigest():
            raise ValueError("C53 expected frozen file " + key)
    host = files[c51.BASE+"src/server/main.cpp"]
    helper = files[c51.BASE+"src/util/ipc_full/c53_host_resource_snapshot.h"]
    for token in (b"LdbDxvkQueryResourceDrawBatchV3", b"LDB_C51_DXVK_RESOURCES",
                  b"ldb_c53::build(", b"gpD3DResources",
                  b"gpD3DVertexShaders", b"gpD3DPixelShaders"):
        if token not in host:
            raise ValueError("C53 real Host integration missing " + token.decode())
    for token in (b"namespace ldb_c53", b"ResourceRef", b"static_cast<IUnknown*>",
                  b"resources.find(id)", b"vertexShaders.find(id)",
                  b"pixelShaders.find(id)", b"return cursor==bytes"):
        if token not in helper:
            raise ValueError("C53 shared mapping missing " + token.decode())
    identity = hashlib.sha256((protocol+"|C53|Bridge Host map+DXVK Draw|"+
                               hashlib.sha256(helper).hexdigest()).encode()).hexdigest()
    result = dict(receipt)
    result.update(
      variant="pscs-native-c53-dxvk-shared-host",
      build_id="ldb-pscs-c53-host+"+identity[:16],
      host_direct_compile_definition=c51.HOST_DIRECT,
      host_direct_runtime_toggle="LDB_C51_DXVK_RESOURCES=1",
      dxvk_receiver_abi="LdbDxvkQueryResourceDrawBatchV3",
      dxvk_receiver_protocol_fingerprint="0xC5106963",
      direct_backend_default_enabled=False,
      supports_native_draw=True,
      supports_resource_snapshot=True,
      shared_host_resource_snapshot_sha256=hashlib.sha256(helper).hexdigest(),
      dxvk_custom_build_required=True,
      game_tested=False,gameplay_validated=False,release_version=None,
      install_document="docs/IPC-3.0-CANDIDATE53-HOST-SNAPSHOT.md")
    return result


def main():
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    files = {key: (ROOT/key).read_bytes() for key in SOURCE}
    frozen = freeze(receipt, files)
    RECEIPT.write_text(json.dumps(frozen, indent=2)+"\n", encoding="utf-8")
    print("C53_MATCHED_HOST_SNAPSHOT_RECEIPT_PASS", frozen["build_id"])


if __name__ == "__main__":
    main()

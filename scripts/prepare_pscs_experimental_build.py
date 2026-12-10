#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bind matched experimental binaries to exact adapter sources, not stable VERSION."""
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
UTIL=ROOT/".deps/dxvk-remix/bridge/src/util"
def main():
    subprocess.run(["git","diff","--exit-code","70bb218ddc62d4ec70d26ee6470884627195e7a5","HEAD","--","VERSION","patches/l4d2-bridge.patch"],cwd=ROOT,check=True)
    manifest=json.loads((ROOT/"work/pscs-bridge-adapter/adapter-manifest.json").read_text())
    sources=[ROOT/"patches/l4d2-bridge.patch",UTIL/"ipc_full/message_queue.h",UTIL/"ipc_full/pscs_stream.h",
        UTIL/"ipc_full/upload_pool.h",UTIL/"ipc_v2/transport.h",UTIL/"ipc_v2/platform.h"]
    hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()for p in sources}
    if hashes[sources[1].relative_to(ROOT).as_posix()]!=manifest["after"] or hashes[sources[2].relative_to(ROOT).as_posix()]!=manifest["core"]:
        raise RuntimeError("prepared adapter differs from manifest")
    sha=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    (UTIL/"ipc_v2/ipc_v2_build.h").write_text("".join(
        f"#define LDB_IPC_V2_BUILD{i} 0x{sha[i*8:i*8+8]}u\n"for i in range(4)),encoding="utf-8")
    receipt=dict(variant="pscs-compat",build_id="ldb-pscs-compat-dev+"+sha[:16],
        protocol_source_sha256=sha,source_hashes=hashes,
        protocol="PSCS compatibility record; legacy body UID",protocol_version="0x00020004",
        message_blocks=64,message_block_bytes=4096,record_header_bytes=16,
        upload_page_bytes=4096,upload_slots=1024,default_batch=8,
        supported_batches=[1,2,4,8,16,32],legacy_data_ring=False,upload_leases=True,
        direct_typed_dispatch=False,reply_router=False,gameplay_validated=False,
        install_document="docs/IPC-3.0-PSCS-COMPAT-TEST.md",
        baseline="v1.3.7 70bb218ddc62d4ec70d26ee6470884627195e7a5",
        prior_regression_run=48501318643)
    (ROOT/"work/ipc-full-build.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(receipt["build_id"])
if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""True original C53 process FIFO + TEST-SUPPLIED S3/backend positive replies.

This is deliberately NOT an official DXVK261 S3 or actual backend Reset proof.
"""
import hashlib
import json
from pathlib import Path
from run_m105_original_pscs_process_fixture import pair, OUT

def main():
    manifest=json.loads((OUT/"m105-original-production-fixture.json").read_text())
    if manifest.get("schema")!="ldb.ipc3.m105.source-postack-test-supplied-S3.v1" or \
       not manifest.get("host_S3_COM_success_test_supplied") or \
       not manifest.get("backend_D3D9_reset_SOK_test_supplied") or \
       manifest.get("real_game_reset") is not False:
        raise RuntimeError("test-only Source/Host distinction lost")
    host=OUT/"transport-host64.exe"
    client=OUT/"transport-client32.exe"
    if not host.is_file() or not client.is_file():
        raise RuntimeError("original PE architecture process fixture not compiled")
    original_fixture=OUT/"m105_original_reply_reset_fenced_x86_x64_queue.h"
    if hashlib.sha256(original_fixture.read_bytes()).hexdigest()!=manifest["native_fixture_sha256"]:
        raise RuntimeError("synthetic S3 positive test fixture source SHA drift")
    # Reuse the same known-good original C53 real FIFO launcher; it independently
    # validates first-seq0 and Native->M100 interleaving on both process roles.
    results=[pair([host,client],first,False) for first in (False,True)]
    # The launcher prints both roles; its own normal M105 FIFO markers must pass.
    out={
      "schema":"ldb.ipc3.m105.source-postack-test-supplied-s3-results.v1",
      "original_client_role":"x86","original_host_role":"x64",
      "original_fifo":True,"physical_stop":True,
      "s3_com_retirement_test_supplied":True,
      "backend_d3d9_reset_test_supplied":True,
      "real_game_reset_proven":False,"real_moving_display_proven":False,
      "tested_modes":results,
      "client_sha256":hashlib.sha256(client.read_bytes()).hexdigest(),
      "host_sha256":hashlib.sha256(host.read_bytes()).hexdigest()
    }
    (OUT/"m105-original-postack-test-results.json").write_text(
        json.dumps(out,indent=2)+"\n")
    print("M105_ACTUAL_C53_TWO_MODES_POSTACK_TEST_SUPPLIED_S3_PASS",
          "real_fifo=1 source_backend_uid_chain=1 live_tokens_frozen=3",
          "s3_com_test_supplied=1 backend_sok_test_supplied=1 gameplay=0",
          flush=True)

if __name__=="__main__":
    main()

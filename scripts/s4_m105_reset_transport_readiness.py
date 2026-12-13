#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 P0 reset readiness: audit actual M original source hook without assuming CI is game proof."""
import argparse,json,re,hashlib
from pathlib import Path
SCHEMA="ldb.s4.m105.reset-transport-readiness.v1"
FILES={
 "protocol":"experiments/ipc-3.0/direct-span/m105_original_reset_drain_protocol.h",
 "host":"scripts/prepare_m105_original_create_device_runtime.py",
 "client":"scripts/prepare_m105_original_client_resource_callsites.py",
 "s3":"experiments/ipc-3.0/direct-span/m105_original_s3_device_binding.h",
}
def classify(d):
    protocol,host,client,s3=(d[k] for k in ("protocol","host","client","s3"))
    structural=("OriginalDrainOpcode=0xfffc" in protocol and
                "OriginalDrainOffer" in protocol and "OriginalDrainAccept" in protocol)
    host_case=("case static_cast<Commands::D3D9Command>(0xfffcu)" in host and
               "receiveOriginalResetDrain" in host)
    owner=("resetAfterRetirement" in s3)
    # This original Host call uses hardcoded non-proof booleans. An ordinary
    # reference to the name in prose or an unrelated test is not proof.
    # Original Host is built from concatenated Python string fragments, so
    # actual call tokens can contain quoted source-line boundaries.
    hard_false=(re.search(r"receiveOriginalResetDrain\\(m105ResetOffer,[\\s\\S]{0,350}?true,false,false,m105ResetAck",host) is not None)
    is_refuse_only=("M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN" in host and
                    hard_false)
    # The full real Client Reset handler must call original FIFO drain and
    # match authenticated ACK before issuing backend Reset. The current
    # resource callsite overlay does not implement this path.
    writer=all(x in client for x in (
        "m105OriginalResetDrainWriteUnderOriginalMutex",
        "m105OriginalResetDrainAuthenticatedAck",
        "m105OriginalResetDisarmAfterQuiescence"))
    if not structural:
        status="RESET_PROTOCOL_NOT_PROVEN"
    elif not host_case or not owner:
        status="HOST_OR_OWNER_NOT_PROVEN"
    elif is_refuse_only or not writer:
        status="STAGED_DEFAULT_DENY_NO_GAME_RESET"
    else:
        status="SOURCE_REVIEW_NEEDED_NOT_RUNTIME_PROOF"
    return {"schema":SCHEMA,"status":status,"protocol_declared":structural,
            "original_fifo_host_handler_found":host_case,
            "host_verified_s3_retirement_imported":owner,
            "host_hardcoded_unproven_refusal":hard_false,
            "real_client_writer_ack_disarm_hook_found":writer,
            "reset_success_in_real_game_proven":False,
            "frozen_display_fixed":False,
            "pre_reset_9_7s_gap_explained":False,
            "m106_approved":False}
def audit(root,commit):
    if len(commit)!=40 or set(commit)>set("0123456789abcdef"):
        raise ValueError("exact 40 hex M commit pin required")
    d={k:(root/p).read_text(encoding="utf8") for k,p in FILES.items()}
    result=classify(d)
    result["m_source_commit"]=commit
    result["source_sha256"]={k:hashlib.sha256(v.encode("utf8")).hexdigest() for k,v in d.items()}
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--m-checkout",type=Path,required=True)
    p.add_argument("--m-commit",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:report=audit(a.m_checkout,a.m_commit);code=0
    except (OSError,ValueError) as e:
        report={"schema":SCHEMA,"status":"FAIL_CLOSED","reason":str(e),"m106_approved":False};code=2
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(report["status"]);return code
if __name__=="__main__":raise SystemExit(main())

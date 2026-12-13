#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""STAGING ONLY: source-lock M's ACTUAL original Client32/Host64 PSCS test,
insert S3's loan fence into its real m105ReadOriginalDirect Host call.
Never edit M production Host, original queue, game API, ABI or user package.
"""
import argparse
import hashlib
import json
from pathlib import Path

EXPECTED_M_FIXTURE="3a6067406f0c4380fb83641a7648dc1a461a0033"
EXPECTED_ORIGINAL_READER="0844eb1726d5e1fe63fbdeb9afa4455bcd4dd82a"

def gitblob(data:bytes)->str:
    data=data.replace(b"\r\n",b"\n")
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()

def main():
    args=argparse.ArgumentParser()
    args.add_argument("--m-root",required=True,type=Path)
    args.add_argument("--s3-root",required=True,type=Path)
    ns=args.parse_args()
    m=ns.m_root.resolve(); s3=ns.s3_root.resolve()
    prefix=Path("experiments/ipc-3.0/direct-span")
    original=m/"tests/ipc-3.0/m105_original_bridge_x86_x64_queue.h"
    originalReader=m/prefix/"m105_original_bridge_client_methods.inl"
    if gitblob(original.read_bytes())!=EXPECTED_M_FIXTURE:
        raise RuntimeError("M actual prepared original process test changed; fail closed")
    if gitblob(originalReader.read_bytes())!=EXPECTED_ORIGINAL_READER:
        raise RuntimeError("M actual m105ReadOriginalDirect changed; fail closed")
    text=original.read_text(encoding="utf-8")
    def once(old,new):
        nonlocal text
        if text.count(old)!=1 or new in text:
            raise RuntimeError("actual M original queue fixture patch anchor changed")
        text=text.replace(old,new)
    once('#include "ipc_full/m105_pscs_original_uid_receipt.h"',
         '#include "ipc_full/m105_pscs_original_uid_receipt.h"\n'
         '#ifndef REMIX_BRIDGE_CLIENT\n'
         '#include "ipc_full/m102_m105_original_host_loan_fence.h"\n'
         '#endif')
    once('    bool verified=false;\n'
         '    const auto state=M105Device::m105ReadOriginalDirect(\n'
         '      Session,Stream,Epoch,[&](const ldb_m105_provenance::Borrowed& b) {',
         '    // Source-locked real x64 Host: stage S3 ticket BEFORE owning\n'
         '    // actual original MessageQueue::m105BorrowOriginal.\n'
         '    ldb_m102_original_loan::HostLoanFence s3LoanFence(\n'
         '        ldb_m105::DeviceKey{Session,Stream,Epoch,0xf5f5f5f5ULL});\n'
         '    bool verified=false;\n'
         '    const bool s3RealCreditReturned=\n'
         '      ldb_m102_original_loan::consumeActualOriginalHostHead<M105Device>(\n'
         '      s3LoanFence,[&](const ldb_m105_provenance::Borrowed& b) {')
    once('    m105Check(state==bridge_util::Result::Success && verified,\n'
         '              "original x64 queue lease/UID+one-decoder/credit");',
         '    s3LoanFence.closeToNewBorrows();\n'
         '    const auto s3State=s3LoanFence.snapshot();\n'
         '    m105Check(s3RealCreditReturned && verified &&\n'
         '              s3LoanFence.drained() &&\n'
         '              s3State.acquired==1 && s3State.originalCreditsReturned==1 &&\n'
         '              s3State.outstanding==0 &&\n'
         '              !s3LoanFence.acquireBeforeEndpoint(s3LoanFence.trustedKey()),\n'
         '              "real original PSCS credit returned before S3 loan gate drained");\n'
         '    std::puts("S3_M105_REAL_HOST_ORIGINAL_UPLOADPOOL_LOAN_RETURN_PASS old_credit=1 scoped_ticket=1 no_reborrow=1 game_reset=0");')
    original.write_text(text,encoding="utf-8",newline="\n")
    # The prepared original M extraction stages an actual x86/x64 Bridge.
    # These are INCLUDES ONLY for that disposable x64 native process fixture.
    target=m/"tests/ipc-3.0"
    hdr=target/"m102_m105_original_host_loan_fence.h"
    # The original fixture uses ipc_full/foo.h; install headers in the same
    # extracted generated folder after prepare_m105_original... is executed.
    s=(s3/prefix/"m102_m105_original_host_loan_fence.h").read_bytes()
    if b"consumeActualOriginalHostHead" not in s:
        raise RuntimeError("S3 actual reader adapter absent")
    (m/"work").mkdir(exist_ok=True)
    receipt={
       "schema":"ldb.ipc3.s3.m105.original-uploadpool-loan-fence-staging.v1",
       "original_m_fixture_blob":EXPECTED_M_FIXTURE,
       "original_m_reader_blob":EXPECTED_ORIGINAL_READER,
       "staged_fixture_sha256":hashlib.sha256(original.read_bytes()).hexdigest(),
       "staged_host_only":True,"original_m_production_source_changed":False,
       "actual_original_pool_credit_required":True,
       "game_reset_proven":False,"m100_abi_changed":False,
    }
    (m/"work/s3-original-loan-stage.json").write_text(
         json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("S3_M105_REAL_ORIGINAL_HOST_LOAN_STAGING_SOURCE_LOCK_PASS")

if __name__=="__main__":
    main()

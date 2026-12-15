#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 P0 native NEGATIVE: source-locked x86/x64 original FIFO and REAL DXVK261
invalid Reset response must never reopen the original Client writer.

This is an OFFLINE fixture (not production Host main.cpp). Reuses M's already
verified full original HostOwner / S3 / 0xfffd / 0xfffc stage, changes only the
post-ACK native backend outcome and terminal assertions. The actual Host64
production Reset switch remains independently compile-gated by #127.
"""
import hashlib
import json
from pathlib import Path
import prepare_m105_original_physical_full_hostowner_fixture as base

ROOT=base.ROOT
SOURCE=base.SOURCE
OUTPUT=base.OUTPUT
OUT=base.OUT
SCHEMA="ldb.m105.p0.native-original-backend-invalid-reset-no-reopen.v1"

CLIENT_START="    m105Check(backendStatus==S_OK &&"
CLIENT_END='    std::printf("M105_FULL_HOSTOWNER_CREATEDEVICE_INBAND_CLIENT32_ACCEPT_PASS"'
HOST_START="    const HRESULT realBackend=actualDevice->Reset(&actualParams);"
HOST_END=r'    std::fprintf(stderr,"M105_REAL_HOST_STAGE_7_BEFORE_S3_DESTRUCTOR\n");'

CLIENT_FAILURE=r'''    // Genuine original next-UID Bridge_Response carries a REAL failed
    // official261 backend Reset. Old Host epoch was already detached.
    // The original writer may not reopen or replay an old-epoch command.
    bool disarmWasCalled=false;
    m105Check(FAILED(backendStatus) &&
       !M105Device::m105CompleteOriginalBackendResetAfterReply(
          42u,backendUid,false,[&](){
            disarmWasCalled=true;
            return receipts.finishAfterBackendReset(trust,true,true);
          }) &&
       !disarmWasCalled &&
       receipts.resetFrozen() &&
       M105Device::m105OriginalResetWriterSealedForDevice(42u) &&
       uint32_t(M105Device::Command::get_uid())==backendUid+1,
       "actual failed DXVK261 Reset MUST poison old writer: no source "
       "receipt release, no UID advance, no Native/Typed replay");
    std::printf("M105_P0_REAL_BACKEND_RESET_FAILURE_CLIENT32_PASS"
       " original_fffd=1 original_fffc=1 exact_uid_ack=1"
       " real_backend_failure=1 writer_reopened=0"
       " receipt_disarm_called=0 postreset_command_published=0\n");
'''
HOST_FAILURE=r'''    // Deliberately invalid REAL DXVK261 D3D9 Reset request. This is
    // not a synthetic HRESULT, and not a gameplay Reset parameter set.
    // Pinned official DXVK261 ValidatePresentationParameters dereferences
    // the pointer: NULL would be an access violation, NOT a safe negative.
    // SwapEffect=0 is explicitly rejected with D3DERR_INVALIDCALL.
    D3DPRESENT_PARAMETERS invalidResetParams=actualParams;
    invalidResetParams.SwapEffect=D3DSWAPEFFECT(0);
    const HRESULT realBackend=actualDevice->Reset(&invalidResetParams);
    m105Check(realBackend==D3DERR_INVALIDCALL,
       "real official DXVK261 invalid SwapEffect Reset must fail safely");
    {
      M105Device::Command reply(Commands::Bridge_Response,backendUid);
      reply.send_data(uint32_t(realBackend)); // actual backend HRESULT
    }
    m105Check(M105Device::flushCommands(),
       "original Host64 replies at exact original backend Reset UID");
    std::printf("M105_P0_REAL_BACKEND_RESET_FAILURE_HOST64_PASS"
       " original_owner_detached=1 original_reset_uid_next=1"
       " actual_dxvk261_failed_reset=1 no_resumed_native_expected=1\n");
'''

def once(source,old,new):
    if source.count(old)!=1:
        raise RuntimeError("native P0 failure stage source anchor drift: "+old[:90])
    return source.replace(old,new,1)

def patch(original):
    body=base.patch(original)
    body=base.swap_section(body,CLIENT_START,CLIENT_END,CLIENT_FAILURE)
    body=base.swap_section(body,HOST_START,HOST_END,HOST_FAILURE)
    body=once(body,"M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS",
              "M105_P0_BACKEND_FAILED_HOST64_COM_CLEANUP_PASS")
    body=once(body,"M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS",
              "M105_P0_BACKEND_FAILED_HOST64_FINAL_EXIT_PASS")
    body=once(body," actual_s3_com=1 actual_dxvk_reset=1",
              " actual_s3_com=1 actual_dxvk_reset=0")
    # Inherited positive fixture labels were otherwise semantically false
    # after the genuine backend returned D3DERR_INVALIDCALL.
    body=once(body,"backend_reset_real=1","backend_reset_real=0")
    body=once(body,"native_after_reset_uid=1","native_after_reset_uid=0")
    if (body.count("M105_P0_REAL_BACKEND_RESET_FAILURE_CLIENT32_PASS")!=1 or
        body.count("M105_P0_REAL_BACKEND_RESET_FAILURE_HOST64_PASS")!=1 or
        body.count("actualDevice->Reset(&invalidResetParams)")!=1 or
        "invalidResetParams.SwapEffect=D3DSWAPEFFECT(0)" not in body or
        "actualDevice->Reset(nullptr)" in body or
        "actualDevice->Reset(&actualParams)" in body or
        "M105_FULL_HOSTOWNER_POSTACK_CLIENT32_PASS" in body or
        "M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS" in body or
        "writer_reopened=1" in body or
        "backend_reset_real=1" in body or
        "native_after_reset_uid=1" in body or
        "M105_C53_REAL_S3_AFTER_PHYSICAL_STOP_PASS" in body):
        raise RuntimeError("native failure fixture accidentally retains positive evidence")
    return body

def main():
    raw=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob!=base.prior.parent.EXPECTED_BLOB:
        raise RuntimeError("original C53 native fixture Git blob changed")
    base.main()
    expected=base.patch(raw.decode("utf-8"))
    if OUTPUT.read_text(encoding="utf-8")!=expected:
        raise RuntimeError("new native failure overlay not based on exact M full HostOwner")
    changed=patch(raw.decode("utf-8"))
    OUTPUT.write_text(changed,encoding="utf-8",newline="\n")
    manifest=OUT/"m105-original-production-fixture.json"
    meta=json.loads(manifest.read_text("utf-8"))
    meta.update({
        "schema":SCHEMA,
        "native_fixture_sha256":hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        "original_two_process_source_staging":True,
        "authentic_old_hostowner_and_s3_retirement":True,
        "genuine_dxvk261_reset_invalid_request":True,
        "failed_backend_must_never_reopen_source":True,
        "expected_native_positive_reset":False,
        "game_reset":False,
        "displayed_pixels":False,
        "player_package":False,
    })
    manifest.write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_REAL_BACKEND_FAILURE_NATIVE_SOURCE_STAGED"
          " exact_original_fifo=1 real_owner=1 real_s3=1"
          " real_failed_reset_required=1 writer_reopen_forbidden=1 game=0")

if __name__=="__main__":
    main()

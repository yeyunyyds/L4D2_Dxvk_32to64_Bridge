#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Test-only genuine C53 FIFO + real Host DXVK261 S3 COM + real backend D3D9 Reset.

Source x86/Host x64 ORIGINAL StreamWriter, Reader and Pool are used unaltered.
The real S3 registry stores a real DXVK261 VB COM object and retires it only
AFTER actual physical original Producer STOP/Pool proof. Backend Reset is real.

LIMITATION: we deliberately do not install the game's full OriginalHostSession
or OriginalHostCreateDeviceOwner. Only their underlying real S3 COM/registry
and direct D3D9 COM Reset are exercised. 72B ACK HostOwner-detach status is
test-only. No gameplay, no pixels, no positive production Reset toggle.
"""
import hashlib
import json
import shutil
from pathlib import Path
import prepare_m105_original_reset_postack_test_fixture as parent

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/ipc-full-native"
SOURCE=parent.SOURCE
OUTPUT=parent.OUTPUT
S3CPP=ROOT/"experiments/ipc-3.0/direct-span/m102_registry.cpp"

HOST_CREATE_ANCHOR=r'''    const ResourceToken hostToken{111,9,Epoch,
                                  uint16_t(Kind::VertexBuffer),0};
'''
HOST_CREATE_REAL=r'''    // New independent physical-C53 Host COM stage: the actually received
    // original CreateVB UID/ordinal was just verified by real witness.
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_1_BEFORE_MODULE_LOAD\n");
    wchar_t official261[32768]{};
    const DWORD officialLen=GetEnvironmentVariableW(
        L"LDB_M105_TEST_OFFICIAL261_DLL",official261,32768);
    m105Check(officialLen>0 && officialLen<32768,
       "matched official261 Host DLL path must come from CI artifact");
    HMODULE officialModule=LoadLibraryExW(official261,nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR |
        LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    m105Check(officialModule!=nullptr,"load real official261 Host module");
    m105Check(GetProcAddress(officialModule,
        "LdbDxvkM105QueryDirectSpanReceiverV2")!=nullptr,
        "real official261 UID V2 export must be physically present");
    using OriginalFactory=IDirect3D9*(WINAPI*)(UINT);
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_2_DLL_UID_V2_RESOLVED\n");
    auto originalFactory=reinterpret_cast<OriginalFactory>(
        GetProcAddress(officialModule,"Direct3DCreate9"));
    m105Check(originalFactory!=nullptr,
       "real official261 Direct3DCreate9 exported from same Host module");
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_2A_D3D9_FACTORY_POINTER_RESOLVED\n");
    HWND s3Window=CreateWindowW(L"STATIC",L"M105 physical FIFO S3 Host",
        WS_OVERLAPPEDWINDOW,0,0,64,64,nullptr,nullptr,
        GetModuleHandleW(nullptr),nullptr);
    m105Check(s3Window!=nullptr,"real Host D3D9 reset has valid window");
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_2B_WINDOW_CREATED\n");
    ShowWindow(s3Window,SW_SHOW);
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_2C_WINDOW_SHOWN\n");
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_2D_BEFORE_D3D9_FACTORY_CALL\n");
    IDirect3D9* actualFactory=originalFactory(D3D_SDK_VERSION);
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_2E_AFTER_D3D9_FACTORY_CALL\n");
    m105Check(actualFactory!=nullptr,"real official261 Host D3D9 factory");
    D3DPRESENT_PARAMETERS actualParams{};
    actualParams.Windowed=TRUE;
    actualParams.SwapEffect=D3DSWAPEFFECT_DISCARD;
    actualParams.BackBufferWidth=64;
    actualParams.BackBufferHeight=64;
    actualParams.BackBufferFormat=D3DFMT_A8R8G8B8;
    actualParams.hDeviceWindow=s3Window;
    actualParams.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_3_BEFORE_DXVK_CREATE_DEVICE\n");
    IDirect3DDevice9* actualDevice=nullptr;
    const HRESULT createdDevice=actualFactory->CreateDevice(
       D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,s3Window,
       D3DCREATE_SOFTWARE_VERTEXPROCESSING,&actualParams,&actualDevice);
    m105Check(SUCCEEDED(createdDevice) && actualDevice,
       "real official261 Host device from matched DXVK261 library");
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_4_DXVK_DEVICE_CREATED\n");
    m105Check(ldb_m105_s3::actualDxvkModuleOwnsHostDevice(
          actualDevice,officialModule),
       "verified actual original Host D3D9 device vtable module identity");
    IDirect3DVertexBuffer9* originalHostVB=nullptr;
    m105Check(SUCCEEDED(actualDevice->CreateVertexBuffer(
          96,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&originalHostVB,nullptr)) &&
          originalHostVB,"real official261 Host VB COM for original Create UID");
    const ResourceToken hostToken{111,9,Epoch,
                                   uint16_t(Kind::VertexBuffer),0};
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_5_REAL_VB_CREATED\n");
    std::unique_ptr<ldb_m105_s3::OriginalD3D9S3Device> realS3(
        new ldb_m105_s3::OriginalD3D9S3Device(hostKey,actualDevice));
    m105Check(realS3->bindOriginalWitness(
          &witness,hostKey,actualDevice),
       "real Host S3 binds same original CreateVB source UID witness");
    auto actualS3=realS3->actualVerifiedApi();
    m105Check(actualS3.context &&
       actualS3.verifyOriginalUid(actualS3.context,hostKey,
                                 observedOrdinal,replyUid),
       "real S3 COM UID verifier checked genuine original C53 Create head");
    m105Check(actualS3.onRegister(
           actualS3.context,hostKey,hostToken,originalHostVB) &&
           realS3->registry().registryCounters().liveSlots==1,
       "REAL S3 verified registry owns extra COM AddRef for active original VB");
    ldb_m105::PinnedResource actualPin{};
    m105Check(actualS3.resolveAndPin(
           actualS3.context,hostKey,hostToken,&actualPin) &&
           actualPin.hostLocalObject==originalHostVB &&
           !realS3->canBeginOriginalHostEpochRevocation(),
       "native Host COM Pin prevents old-epoch S3 reset");
    actualS3.releasePin(actualS3.context,hostKey,&actualPin);
    m105Check(realS3->canBeginOriginalHostEpochRevocation(),
       "native Pin credit and any COM release returned before original STOP");
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_6_S3_LIVE_COM_VERIFIED\n");
    std::puts("M105_C53_REAL_HOST_OFFICIAL261_S3_VB_REGISTER_BEFORE_STOP_PASS"
       " original_create_uid=1 dxvk_vtable_owner=1 S3_live_vb=1 pin_returned=1");
'''
HOST_RESET_BEFORE=r'''    ldb_m105_reset::OriginalDrainAccept testAck{};
    m105Check(ldb_m105_reset::makeAcceptAfterVerifiedHostDetach(
          originalResetOffer,originalResetUid,42u,hostKey,
          originalResetStopProved,true,testAck),
       "TEST-ONLY S3 detach=true; genuine Host physical STOP and Pool "
       "independently checked, S3 COM is NOT installed in this fixture");
'''
HOST_RESET_REAL=r'''    // This is the SAME x64 Host process that owns actual 0xfffc head and
    // physically saw original source STOP and all original shared Pool loans.
    // The registered native COM VB remains live until AFTER those checks.
    m105Check(originalResetStopProved && originalResetPoolProved &&
       realS3->registry().registryCounters().liveSlots==1 &&
       realS3->canBeginOriginalHostEpochRevocation(),
       "physical FIFO STOP+Pool+real live S3 COM preflight in ONE Host process");
    m105Check(actualS3.onRetire(
            actualS3.context,hostKey,hostToken) &&
       realS3->proveOldEpochDrained(Epoch+1) &&
       realS3->quiescent(),
       "true native DXVK261 COM Release + VerifiedRegistry strict epoch revoke");
    D3DVERTEXBUFFER_DESC stillOwned{};
    m105Check(SUCCEEDED(originalHostVB->GetDesc(&stillOwned)) &&
              stillOwned.Size==96,
       "S3 must release ONLY extra Host AddRef, not user's original COM VB");
    // This fixture deliberately has NO original HostOwner/Endpoint installed.
    // The ACK is a TEST-ONLY representation of a hypothetical detached
    // endpoint, gated by REAL verified S3 epoch retirement + no active owner.
    const bool testOnlyOwnerAbsent=ldb_m105_host_runtime::active().load(
        std::memory_order_acquire)==nullptr;
    ldb_m105_reset::OriginalDrainAccept testAck{};
    m105Check(testOnlyOwnerAbsent &&
       ldb_m105_reset::makeAcceptAfterVerifiedHostDetach(
          originalResetOffer,originalResetUid,42u,hostKey,
          originalResetStopProved,
          realS3->quiescent() && testOnlyOwnerAbsent,testAck),
       "real S3 COM old epoch retired + physical STOP/Pool; test-only HostOwner absent");
    std::puts("M105_C53_REAL_S3_AFTER_PHYSICAL_STOP_PASS"
       " official261_dxvk_com=1 verified_s3_live_before_stop=1"
       " real_native_release=1 epoch3=1 original_pool_drained=1"
       " hostowner_uninstalled=1 test_only_ack=1");
'''
HOST_BACKEND_BEFORE=r'''    {
      M105Device::Command reply(Commands::Bridge_Response,backendUid);
      reply.send_data(uint32_t(S_OK)); // TEST-SUPPLIED backend result, not D3D9
    }
'''
HOST_BACKEND_REAL=r'''    // The old source x86 now sent the actual next-UID original Reset
    // command. Execute the real matching official DXVK261 COM backend.
    const HRESULT realBackend=actualDevice->Reset(&actualParams);
    m105Check(realBackend==D3D_OK,
       "ACTUAL official DXVK261 IDirect3DDevice9::Reset must succeed");
    D3DVERTEXBUFFER_DESC afterBackend{};
    m105Check(SUCCEEDED(originalHostVB->GetDesc(&afterBackend)) &&
         afterBackend.Size==96,
         "genuine game-owned managed VB survives REAL backend Reset");
    {
      M105Device::Command reply(Commands::Bridge_Response,backendUid);
      reply.send_data(uint32_t(realBackend)); // genuine DXVK261 COM result
    }
'''
HOST_END_MARK=r'''    std::printf("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_HOST64_PASS"
      " original_head=1 real_pool_loan_scan=1 source_stop_physical=1"
      " host_ack_uid72=1 backend_reset_uid=1 native_after_reset_uid=1"
      " actual_s3_com=0 actual_dxvk_reset=0 game_pixels=0\n");
'''
HOST_END_REAL=r'''    // Return the test verdict only AFTER all DXVK COM/S3 native owners
    // have been destroyed and their module can be safely unloaded.
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_7_BEFORE_S3_DESTRUCTOR\n");
    realS3.reset(); // Registry/Binding/OwnedHostDevice destruction while DLL live
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_8_AFTER_S3_DESTRUCTOR\n");
    originalHostVB->Release();
    actualDevice->Release();
    actualFactory->Release();
    DestroyWindow(s3Window);
    FreeLibrary(officialModule); // no remaining DXVK COM owners or vtables
    std::fprintf(stderr,"M105_REAL_HOST_STAGE_9_AFTER_MODULE_UNLOAD\n");
    std::printf("M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS"
      " original_head=1 real_pool_loan_scan=1 source_stop_physical=1"
      " host_ack_uid72=1 backend_reset_uid=1 native_after_reset_uid=1"
      " actual_s3_com=1 actual_dxvk_reset=1"
      " hostowner_session=0 game_pixels=0\n");
    std::fflush(stdout);
'''
CLIENT_MARKER_OLD=r'''    std::printf("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_CLIENT32_PASS"
      " real_original_fifo=1 physical_stop=1 live_source_tokens=3"
      " exact_uid_ack=1 backend_reset_original_uid=1"
      " source_frozen_then_hostrevoked_then_clear=1 writer_reopened=1"
      " s3_revoke_test_supplied=1 game_reset=0\n");
'''
CLIENT_MARKER_REAL=r'''    std::printf("M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS"
      " real_original_fifo=1 physical_stop=1 live_source_tokens=3"
      " exact_uid_ack=1 backend_reset_original_uid=1"
      " source_frozen_then_hostrevoked_then_clear=1 writer_reopened=1"
      " s3_revoke_real_host_com=1 backend_dxvk261_reset_real=1"
      " hostowner_session=0 game_reset=0\n");
'''
HOST_INCLUDE=r'''#ifndef REMIX_BRIDGE_CLIENT
#include <initguid.h>
#include <d3d9.h>
#include <memory>
#include "ipc_full/m105_original_s3_device_binding.h"
#include "ipc_full/m102_registry.cpp"
#pragma comment(lib,"user32.lib")
#pragma comment(lib,"d3d9.lib")
#pragma comment(lib,"dxguid.lib")
#endif
'''
def exact(text,old,new):
    if text.count(old)!=1:
        raise RuntimeError("M105 pinned post-ACK C53 real Host S3 overlay anchor drift "+old[:85])
    return text.replace(old,new,1)

def patch(original):
    result=parent.patch(original)
    # A separate extracted compiler TU; no source LDB game or prod Header edits.
    result=exact(result,'#include "ipc_full/m105_original_reset_drain_protocol.h"\n',
                 '#include "ipc_full/m105_original_reset_drain_protocol.h"\n'+HOST_INCLUDE)
    result=exact(result,'    M105Device::install(&dw,&dr);',
        '    M105Device::install(&dw,&dr);\n'
        '#ifndef REMIX_BRIDGE_CLIENT\n'
        '    std::fprintf(stderr,"M105_REAL_HOST_STAGE_0_ORIGINAL_DEVICEBRIDGE_INSTALLED\\n");\n'
        '#endif')
    result=exact(result,HOST_CREATE_ANCHOR,HOST_CREATE_REAL)
    result=exact(result,HOST_RESET_BEFORE,HOST_RESET_REAL)
    result=exact(result,HOST_BACKEND_BEFORE,HOST_BACKEND_REAL)
    result=exact(result,HOST_END_MARK,HOST_END_REAL)
    result=exact(result,CLIENT_MARKER_OLD,CLIENT_MARKER_REAL)
    # Explicit source comment: the ACK comes from a real native S3 retire
    # but NOT the complete production OriginalHostSession/Owner.
    result=exact(result,
         '"test-supplied S3 ACK validates exact original UID and keeps live "',
         '"real Host COM S3-retired test-only ACK validates original UID and keeps live "')
    if "M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_HOST64_PASS" in result:
        raise RuntimeError("test-supplied S3 success claimed after real S3 linked")
    return result

def main():
    original=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    blob=hashlib.sha1(b"blob "+str(len(original)).encode()+b"\0"+original).hexdigest()
    if blob!=parent.EXPECTED_BLOB:
        raise RuntimeError("genuine original C53 0xfffc fixture source Git SHA drift")
    parent.base.main()
    baseline=OUTPUT.read_text(encoding="utf-8")
    if baseline.encode("utf-8")!=original:
        raise RuntimeError("extracted original C53 negative-ACK source mismatch")
    updated=patch(baseline)
    OUTPUT.write_text(updated,encoding="utf-8",newline="\n")
    outCpp=OUT/"ipc_full/m102_registry.cpp"
    staged=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full/m102_registry.cpp"
    if staged.is_file():
        copied=staged
    else:
        copied=S3CPP
    shutil.copy2(copied,outCpp)
    # Pinned M staging normalizes S3 tracked CRLF bytes to LF before import.
    # Validate BOTH the canonical normalized Git blob and staged manifest,
    # not raw checkout platform EOLs that differ on Windows runners.
    canonical=S3CPP.read_bytes().replace(b"\r\n",b"\n")
    blob=hashlib.sha1(b"blob "+str(len(canonical)).encode()+b"\0"+canonical).hexdigest()
    s3manifest=json.loads(
        (ROOT/"work/m105-original-s3-verified-host-overlay.json").read_text("utf-8"))
    if (blob!="b28e6c0443dbd2af2f6ebf3da824535336d51cff" or
        s3manifest["pins"].get("m102_registry.cpp")!=blob or
        outCpp.read_bytes()!=canonical):
        raise RuntimeError("extracted native VerifiedRegistry.cpp not pinned canonical M S3 source")
    manifest=OUT/"m105-original-production-fixture.json"
    data=json.loads(manifest.read_text(encoding="utf-8"))
    data.update({
      "schema":"ldb.ipc3.m105.physical-client-host-real-dxvk261-s3-reset-test.v1",
      "native_fixture_sha256":hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
      "real_original_client32_to_host64_fifo":True,
      "real_original_source_stop_and_pool":True,
      "official_dxvk261_host_com_required":True,
      "native_S3_verified_registry_live_com_required":True,
      "native_S3_strict_epoch_revoke_required":True,
      "official_dxvk261_backend_device_reset_required":True,
      "original_hostowner_session_installed":False,
      "game_session_reset_positive_enabled":False,
      "real_game_pixels":False,
      "gameplay_tested":False,
    })
    manifest.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_REAL_ORIGINAL_FIFO_S3_DXVK261_SOURCE_STAGED_PASS"
          " real_s3=1 real_backend_reset=1 original_game_hostowner=0"
          " game_positive_gate=0")

if __name__=="__main__":
    main()

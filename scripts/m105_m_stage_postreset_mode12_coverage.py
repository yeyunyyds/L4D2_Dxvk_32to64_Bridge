#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only source-locked real C53 game Client32 Reset/ResetEx mode witness.

One diagnostic per actual M105 successful local implicit rebuild. Does not
rearm a Host, issue a UID/ACK, change Legacy/typed routing or log per Draw.
Fails closed if actual source no longer has the old one-shot lifetime.
"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DEVICE=ROOT/".deps/dxvk-remix/bridge/src/client/d3d9_device.cpp"
LIFETIME=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full/m105_original_client_resource_callsites.h"
CREATE=ROOT/".deps/dxvk-remix/bridge/src/client/d3d9_device_base.cpp"
PREV=ROOT/"work/m105-p0-client-postrebuild-ready-fence.json"
OUT=ROOT/"work/m105-m-mode12-postreset-source-coverage.json"
SCHEMA="ldb.m105.m.mode12.real-client-postreset-source-coverage-no-rearm.v1"
EVENT="M105_GAME_CLIENT_POSTRESET_DRAW_COVERAGE"
READY_MARK="M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE"
READY_END='         " backend_s_ok_not_host_link_ack=1 game_pixels=0");'
METHODS=("Reset","ResetEx")

def sha(data):return hashlib.sha256(data).hexdigest()
def one(s,old,new):
    count=s.count(old)
    if count!=1:raise RuntimeError("real source anchor drift %s count=%d"%(old[:100],count))
    return s.replace(old,new,1)

def assert_real_route_contract(life,create):
    first=life.index("inline bool originalBackendResetFinishSource() noexcept {")
    end=life.index("template<class OriginalBridge>",first)
    reset=life[first:end]
    if any(s not in reset for s in (
       "s.enabled=false;s.identity={};s.authenticatedHostDeviceId=0;",
       "s.faulted=false;s.drawMode.store(0,std::memory_order_release);",
       "return true; // empty-ledger disarmed at actual Host ACK")):
       raise RuntimeError("actual original backend Reset no longer disarms old M105 epoch")
    first=life.index("inline bool disarmAfterQuiescence() noexcept {")
    end=life.index("inline bool originalResetHostEpochRevokedAfterAck()",first)
    old=life[first:end]
    if ("s.enabled=false;s.receipts.reset();s.identity={};" not in old or
        "s.drawMode.store(0,std::memory_order_release);" not in old or
        "if(!ready() || ordinaryResponseRequired ||" not in life):
       raise RuntimeError("actual old receipt disarm or Draw legacy fallback drift")
    if (create.count("originalGameCreateAttempted().exchange(")!=1 or
        create.count("requestOnOriginalQueue<DeviceBridge>")!=1 or
        create.count("configureOriginalDrawMode(m105Mode)")!=1 or
        create.count('"client.m105OriginalGameSession",false')!=1):
       raise RuntimeError("original game CreateDevice one-shot opt-in drift")
    return True

def patch_device(text):
    if EVENT in text:raise RuntimeError("postreset route event already inserted")
    if text.count(READY_MARK)!=2:raise RuntimeError("S2 real Client Ready fence missing")
    for method in METHODS:
       method_start="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::%s("%method
       if text.count(method_start)!=1:raise RuntimeError("ambiguous game Reset %s"%method)
       first=text.index(method_start)
       end=text.find("template<bool EnableSync>",first+len(method_start))
       if end<0:raise RuntimeError("real Reset method terminator drift")
       section=text[first:end]
       if any(section.count(s)!=1 for s in (
           READY_MARK,READY_END,"m105CompleteOriginalBackendResetAfterReply(",
           "requestResetDrainOnOriginalQueue<DeviceBridge>(",
           "    initImplicitObjects(presParam);")):
           raise RuntimeError("source-exact real %s callback / UID / postbuild drift"%method)
       emit=(READY_END+"\n"
          '      Logger::info("'+EVENT+' method='+method+' active="+\n'
          '        std::to_string(uint32_t(ldb_m105_client_lifecycle::ready()))+\n'
          '        " draw_mode="+std::to_string(uint32_t(\n'
          '          ldb_m105_client_lifecycle::runtime().drawMode.load(\n'
          '            std::memory_order_acquire)))+\n'
          '        " new_original_offer_verified=0"\n'
          '        " pre_ready_source_scope=1 host_ack_proven=0 pixels_proven=0");')
       section=one(section,READY_END,emit)
       text=text[:first]+section+text[end:]
    if text.count(EVENT)!=2 or text.count(READY_MARK)!=2:
        raise RuntimeError("both real Reset and ResetEx must have exactly one witness")
    return text

def main():
    receipt=json.loads(PREV.read_text("utf-8"))
    key=DEVICE.relative_to(ROOT).as_posix()
    before=DEVICE.read_bytes().replace(b"\r\n",b"\n")
    if (receipt.get("schema")!="ldb.m105.p0.actual-original-client32-reset-postrebuild-readiness.v1" or
        not receipt.get("actual_Reset_and_ResetEx_verify_local_implicit_wrappers") or
        not receipt.get("M105_compile_guard_only") or
        receipt.get("original_game_client_executable_launched") or
        receipt.get("source_sha256",{}).get(key,{}).get("after")!=sha(before)):
       raise RuntimeError("real original C53 Reset client source / SHA changed")
    assert_real_route_contract(LIFETIME.read_text("utf-8"),CREATE.read_text("utf-8"))
    after=patch_device(before.decode("utf-8")).encode("utf-8")
    DEVICE.write_bytes(after)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
       "schema":SCHEMA,"actual_original_game_client32":True,
       "both_real_Reset_and_ResetEx_instrumented":True,
       "no_per_draw_diagnostics":True,"no_new_host_uid_ack_or_queue":True,
       "old_original_source_disarmed_after_successful_backend_reset":True,
       "postreset_typed_draw_requires_fresh_authentic_session":True,
       "one_shot_CreateDevice_cannot_rearm_after_reset":True,
       "snapshot_before_final_ClientState_ready_store":True,
       "preserves_original_game_default_off":True,
       "real_same_source_client_before_sha256":sha(before),
       "real_same_source_client_after_sha256":sha(after),
       "real_lifetime_header_sha256":sha(LIFETIME.read_bytes()),
       "real_CreateDevice_source_sha256":sha(CREATE.read_bytes()),
       "no_game_runtime_executed":True,
       "postreset_Mode1_Mode2_V2_consumption_proven":False,
       "displayed_pixels_proven":False,
    },indent=2,sort_keys=True)+"\n")
    print("M105_M_REAL_C53_RESET_RESETEX_POSTRESET_MODE12_WITNESS_PASS"
          " old_epoch_disarmed=1 one_shot_Offer=1 no_fake_rearm=1"
          " per_draw_overhead=0 game=0")

if __name__=="__main__":main()

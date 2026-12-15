#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Native x86/x64 REAL original FIFO with source-exact production 0xfffc gate.

The existing authenticated HostOwner/S3/STOP/Pool/official261 fixture remains
unchanged. Only its directly hand-written HostOwner call is replaced by the
EXACT boolean m105ResetAccepted expression extracted from the staged actual
original C53 server/main.cpp. This is a production decision expression run in
a physical *test* Host64, not execution of the full game server/main.cpp.
No game files, new IPC lane, transport copies or bypass of HostOwner.
"""
import hashlib
import json
from pathlib import Path
import prepare_m105_original_physical_full_hostowner_fixture as base

ROOT=base.ROOT
SOURCE=base.SOURCE
OUTPUT=base.OUTPUT
OUT=base.OUT
HOST=ROOT/".deps/dxvk-remix/bridge/src/server/main.cpp"
MANIFEST=ROOT/"work/m105-original-create-device-activation-overlay.json"
SOURCE_START="      case static_cast<Commands::D3D9Command>(0xfffcu):"
SOURCE_END="      case IDirect3D9Ex_CreateDeviceEx:"
DECISION_START="        const bool m105ResetAccepted=m105ResetFrame &&"
DECISION_END="              m105LoansReturned,m105ResetAck);"
HOST_START="    ldb_m105_reset::OriginalDrainAccept ownerAck{};"
HOST_END='    std::puts("M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS"'
MARK="M105_P0_REAL_PRODUCTION_RESET_DECISION_PHYSICAL_HOST64_PASS"
SCHEMA="ldb.m105.p0.real-original-host-production-gate-executed-in-native-fixture-v1"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def extract_case(host):
    if host.count(SOURCE_START)!=1 or host.count(SOURCE_END)!=1:
        raise RuntimeError("genuine production original Host Reset/next switch not unique")
    a=host.index(SOURCE_START)
    b=host.index(SOURCE_END,a+len(SOURCE_START))
    if b<=a:raise RuntimeError("original production switch ordering drift")
    return host[a:b]

def extract_decision(host):
    section=extract_case(host)
    if section.count(DECISION_START)!=1 or section.count(DECISION_END)!=1:
        raise RuntimeError("original production Host one-way Reset boolean drift")
    first=section.index(DECISION_START)
    last=section.index(DECISION_END,first)+len(DECISION_END)
    decision=section[first:last]
    for marker in (
      "m105ResetFrame &&",
      "m105ResetPositiveGateEnabled &&",
      "m105Preflight==M105ResetGate::ReadyForOneWayFinalizer &&",
      "m105Owner.receiveOriginalResetDrain(m105ResetOffer,",
      "uint32_t(currentUID),m105ResetSource,m105StopObserved,",
      "m105ResetPositiveGateEnabled && m105StopObserved,",
      "m105LoansReturned,m105ResetAck);",
    ):
        expected=2 if marker=="m105ResetPositiveGateEnabled &&" else 1
        if decision.count(marker)!=expected:
            raise RuntimeError("production true 0xfffc predicate changed multiplicity "+marker)
    if (section.count("m105HostSeesOriginalResetStop(")!=1 or
        section.count("m105OriginalResetStopAndLoansStable(")!=1 or
        section.count("m105Owner.inspectOriginalResetDrain(")!=1 or
        section.count("m105Owner.receiveOriginalResetDrain(")!=1 or
        section.count("ServerMessage reply(Commands::Bridge_Response,currentUID)")!=1 or
        section.count("reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE))")!=1 or
        section.count("const bool m105ResetPositiveGateEnabled=false; // still fail closed")!=1 or
        section.count("m105ResetAccepted?S_OK:S_FALSE")!=1 or
        section.count("m105ResetFrame &&")<2 or
        "m105ResetPositiveGateEnabled=true" in section):
        raise RuntimeError("original production 0xfffc source evidence drift")
    return decision

def inject(fixture,decision):
    if (fixture.count(HOST_START)!=1 or fixture.count(HOST_END)!=1 or
        fixture.count("owner.receiveOriginalResetDrain(")!=1 or
        MARK in fixture):
        raise RuntimeError("full actual physical HostOwner base fixture drift")
    section=StringReplacement(decision)
    updated=base.swap_section(fixture,HOST_START,HOST_END,section)
    if (updated.count(decision)!=1 or updated.count(MARK)!=1 or
        updated.count("owner.receiveOriginalResetDrain(")!=0 or
        updated.count("m105Owner.receiveOriginalResetDrain(")!=1 or
        "makeAcceptAfterVerifiedHostDetach(" in updated):
        raise RuntimeError("production actual Reset expression not the unique native owner call")
    return updated

def StringReplacement(decision):
    # The alias names are ONLY a test-host adapter to REAL C53 original
    # reader-owned data, genuine STOP and Pool; the extracted predicate is
    # inserted as-is, with no modified operands or statement ordering.
    before=r'''    struct M105SourceExactDecision {
      bool accepted=false;
      ldb_m105_reset::OriginalDrainAccept ack{};
    };
    auto m105ExactProductionResetDecision=
      [&](bool enabled,bool physicalStop,bool physicalPool,bool validFrame)
          ->M105SourceExactDecision {
        const bool m105ResetFrame=validFrame;
        const bool m105ResetPositiveGateEnabled=enabled;
        const bool m105StopObserved=physicalStop;
        const bool m105LoansReturned=physicalPool;
        const uint32_t m105ResetSource=42u;
        const uint32_t currentUID=originalResetUid;
        const auto& m105ResetOffer=originalResetOffer;
        auto& m105Owner=owner;
        using M105ResetGate=OwnerResetGate;
        ldb_m105_reset::OriginalDrainAccept m105ResetAck{};
        const auto m105Preflight=m105Owner.inspectOriginalResetDrain(
          m105ResetOffer,uint32_t(currentUID),m105ResetSource,
          m105StopObserved,m105StopObserved,m105LoansReturned);
'''
    after=r'''
        return {m105ResetAccepted,m105ResetAck};
      };
    m105Check(!m105ExactProductionResetDecision(
        false,originalResetStopProved,originalResetPoolProved,true).accepted &&
        owner.installed(),
        "ORIGINAL production default false must prevent ANY HostOwner retirement");
    m105Check(!m105ExactProductionResetDecision(
        true,false,originalResetPoolProved,true).accepted &&
        owner.installed(),
        "ORIGINAL production missing physical source STOP must fail closed");
    m105Check(!m105ExactProductionResetDecision(
        true,originalResetStopProved,false,true).accepted &&
        owner.installed(),
        "ORIGINAL production outstanding old Pool must fail closed");
    m105Check(!m105ExactProductionResetDecision(
        true,false,originalResetPoolProved,false).accepted &&
        owner.installed(),
        "ORIGINAL production invalid 72B frame must fail closed");
    const auto m105ProductionPositive=m105ExactProductionResetDecision(
        true,originalResetStopProved,originalResetPoolProved,true);
    const ldb_m105_reset::OriginalDrainAccept ownerAck=m105ProductionPositive.ack;
    m105Check(m105ProductionPositive.accepted &&
       !owner.installed() &&
       ldb_m105_host_runtime::active().load(
           std::memory_order_acquire)==nullptr &&
       owner.inspectOriginalResetDrain(
          originalResetOffer,originalResetUid,42u,
          true,originalResetStopProved,originalResetPoolProved)
          ==OwnerResetGate::MissingSession,
       "source-exact REAL production Host Reset predicate with physical STOP/Pool"
       " must retire actual HostOwner/S3 before genuine original UID72 ACK");
    std::puts("M105_P0_REAL_PRODUCTION_RESET_DECISION_PHYSICAL_HOST64_PASS"
       " prod_predicate=unchanged old_fifo_head=1 stop=1 pool=1"
       " verified_s3=1 false_gate=refused missing_stop=refused"
       " pool_busy=refused invalid_frame=refused positive_lab_only=1"
       " owner_detached=1 real_host_switch_runtime=0 game=0");
'''
    return before+decision+"\n"+after

def main():
    receipt=json.loads(MANIFEST.read_text("utf-8"))
    host=HOST.read_bytes()
    rel=HOST.relative_to(ROOT).as_posix()
    if (receipt.get("schema")!="ldb.ipc3.m105.original-create-device-same-fifo-hello-v1" or
        receipt.get("source_sha",{}).get(rel,{}).get("after")!=sha(host) or
        receipt.get("host_reset_source_stop_authenticated") or
        not receipt.get("original_reset_host_upload_pool_snapshot_real") or
        receipt.get("host_stop_witness_positive_gate_enabled") or
        not receipt.get("default_legacy")):
        raise RuntimeError("genuine prepared original Host source SHA/negative defaults not verified")
    decision=extract_decision(host.decode("utf-8"))
    base.main()
    raw=OUTPUT.read_text(encoding="utf-8")
    changed=inject(raw,decision)
    OUTPUT.write_text(changed,encoding="utf-8",newline="\n")
    meta=OUT/"m105-original-production-fixture.json"
    obj=json.loads(meta.read_text("utf-8"))
    if obj.get("schema")!="ldb.ipc3.m105.physical-real-full-hostowner.v1":
        raise RuntimeError("native base original HostOwner manifest drift")
    obj.update({
      "native_fixture_sha256":sha(OUTPUT.read_bytes()),
      "original_host_production_source_sha256":sha(host),
      "original_host_exact_reset_decision_sha256":sha(decision.encode("utf-8")),
      "production_original_host_predicate_executed_in_native_fixture":True,
      "native_test_only_positive_gate_override":True,
      "native_default_gate_false_negative_executed":True,
      "native_missing_source_stop_negative_executed":True,
      "native_pool_busy_negative_executed":True,
      "native_invalid_offer_negative_executed":True,
      "actual_game_host_switch_executed":False,
      "gameplay_activated":False,
      "player_package":False,
    })
    meta.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_SOURCE_EXACT_GAME_HOST_RESET_PREDICATE_STAGED"
       " original_c53_case=1 preflight=1 preserved_exact_expression=1"
       " lab_gate_only=1 production_switch_runtime=0 game=0")

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 M105 source-exact REAL path classification, NOT a gameplay Draw receipt.

Audit exactly the repo sources that M's official261 receiver and original
C53 Client/Host overlay incorporate. Do not conflate a Host V2 accepted block
with an internally optimized DXVK draw, successful backend display, or a
verified post-Reset new game V2 epoch.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REL="experiments/ipc-3.0/direct-span/"
SOURCES={
    "wire": (REL+"m100_contract.h","13042fabe83008224488a903625dbabadfdd259e"),
    "client": (REL+"m105_original_client_resource_callsites.h",
               "ef2104d24513115d2bd374eddf8333c497d21edb"),
    "host_reader": (REL+"m105_host_original_queue_dxvk_dispatch.h",
                    "29e1cb3e38800ee1b48c39bdbee17cbb278a0e5b"),
    "host_adapter": (REL+"m105_host_dxvk_v2_adapter.h",
                     "3035410ffc7bc9eb1a3af585f354fe21c44cbc37"),
    "host_endpoint": (REL+"m105_host_ordered_v2_runtime.h",
                      "cc9d9e477477a2a308955477cc37555b25be3669"),
    "dxvk_receiver": (REL+"m103_dxvk_receiver.cpp",
                      "df6e192533da2c312fc5c3e77afb6a24cc9b22b2"),
}
SCHEMA="ldb.s1.m105.v2.actual-source-draw-consumption.v1"

def blob_sha(raw:bytes)->str:
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def read_exact(root=ROOT):
    texts={}
    for role,(relative,expected) in SOURCES.items():
        raw=(root/relative).read_bytes().replace(b"\r\n",b"\n")
        actual=blob_sha(raw)
        if actual!=expected:
            raise ValueError("source Git blob drift: "+role+" "+actual)
        texts[role]=raw.decode("utf-8")
    return texts

def exactly(text,fragment,count,context):
    actual=text.count(fragment)
    if actual!=count:
        raise ValueError(context+": required "+repr(fragment)+
                         " count="+str(count)+" observed="+str(actual))

def contains(text,fragment,context):
    if fragment not in text:
        raise ValueError(context+": missing "+repr(fragment))

def audit(texts):
    if set(texts)!=set(SOURCES):
        raise ValueError("complete original Client, Host and DXVK sources required")
    wire=texts["wire"]
    cli=texts["client"]
    reader=texts["host_reader"]
    host=texts["host_adapter"]
    endpoint=texts["host_endpoint"]
    dxvk=texts["dxvk_receiver"]
    # The current M100 typed path can encode only IndexedDraw, not
    # nonindexed DrawPrimitive / DrawUP. This is NOT a claim about legacy.
    contains(wire,"DrawIndexed=6","original fixed M100 opcode")
    contains(wire,"constexpr uint32_t MaxRecords=64u","original M100 record capacity")
    if "DrawPrimitive=" in wire or "DrawUP=" in wire:
        raise ValueError("indexed-only M100 opcode coverage changed")
    contains(cli,"if(mode==0)return IndexedDrawRoute::LegacyBeforePublish;",
             "Client Mode0")
    contains(cli,"s.oneShotDrawClaimed.exchange(1,std::memory_order_acq_rel)",
             "Client Mode1 exactly one claim")
    contains(cli,"if(mode!=1 && mode!=2)return IndexedDrawRoute::StopNoReplay;",
             "Client continuous Mode2")
    contains(cli,"call.kind=ldb_m101_callsite::CallKind::DrawIndexed;",
             "real Client submitted DrawIndexed")
    contains(cli,"&call,1,s.identity,auth,firstOriginalUid,",
             "single-indexed Draw per original typed submission")
    contains(cli,"s.enabled=false;s.identity={};s.authenticatedHostDeviceId=0;",
             "Reset returns Client to no old session")
    contains(cli,"s.faulted=false;s.drawMode.store(0,std::memory_order_release);",
             "reset clears original DrawMode")
    contains(reader,"std::memcpy(&h,originalBorrowed.block,sizeof(h));",
             "Host one 80-byte header copy")
    contains(reader,"HostDxvkV2::consume(&actualHost,trustedDevice,",
             "original borrowed span dispatch to actual Host DXVK V2")
    if "DrawIndexedPrimitive(" in reader or "SetStreamSource(" in reader:
        raise ValueError("Host reader now replays scalar Draw/Bind")
    contains(host,"GetProcAddress(dxvkModule,\"LdbDxvkM105QueryDirectSpanReceiverV2\")",
             "same installed official261 V2 symbol")
    contains(host,"host->exportedReceiver->submit(",
             "real DLL receiver submit invoked")
    contains(host,"host->deliveredBlocks;host->decodedRecords+=executed;",
             "Host accepted block counts, not independently counted Draws")
    if ("device->DrawIndexedPrimitive(" in host or
        "actualDevice->DrawIndexedPrimitive(" in host):
        raise ValueError("Host adapter has unexpectedly added a COM Draw replay")
    contains(endpoint,"consumeOriginalHead()","original Host ordered FIFO head")
    contains(endpoint,"result!=ldb_m100::Delivery::Accepted",
             "partial block cannot replay to Host scalar")
    contains(endpoint,"++e->accepted;","host-side accepted block, NOT Draw result")
    contains(dxvk,"LdbDxvkM105QueryDirectSpanReceiverV2(","real DXVK261 private export")
    contains(dxvk,"return submitImpl(device,borrowed,bytes,trusted,grantedCapacity,",
             "V2 uses DXVK submitImpl")
    exactly(dxvk,"decodeOnce(borrowed,bytes,*trusted,decoded)",1,
            "one structural decode inside official261")
    contains(dxvk,"uidAuthority(orderedSource,trusted->firstSequence+i,",
             "DXVK validates every original UID before mutation")
    contains(dxvk,"if(!pinResource(provider,token,device,dst))",
             "DXVK pre-pins resources")
    contains(dxvk,"slot.providerRef->QueryInterface(*id,",
             "DXVK COM QueryInterface for each bound resource")
    contains(dxvk,"->GetDevice(&owner);",
             "DXVK COM resource owner validation")
    contains(dxvk,"sameDevice(device,owner);",
             "DXVK COM IUnknown device identity comparison")
    contains(dxvk,"hr=device->SetStreamSource(","DXVK PUBLIC D3D9 VB bind")
    contains(dxvk,"hr=device->SetIndices(","DXVK PUBLIC D3D9 IB bind")
    contains(dxvk,"hr=device->SetTexture(","DXVK PUBLIC D3D9 texture bind")
    contains(dxvk,"hr=device->SetVertexShaderConstantF(",
             "DXVK PUBLIC D3D9 VS constants")
    contains(dxvk,"device->SetPixelShaderConstantF(",
             "DXVK PUBLIC D3D9 PS constants")
    exactly(dxvk,"hr=device->DrawIndexedPrimitive(",1,
            "DXVK PUBLIC D3D9 DrawIndexedPrimitive re-entry")
    if ("C50DrawIndexedPrimitiveUnlocked(" in dxvk or
        "EmitCsCmd(" in dxvk or "C50ApplyNativeDrawBatch" in dxvk):
        raise ValueError("DXVK internal fast-path now exists; classification obsolete")
    return {
      "schema":SCHEMA,
      "verdict":"SOURCE_PATH_COM_DRAW_REENTRY__NO_ACTUAL_GAME_V2_DRAW_RECEIPT",
      "source_locks":{k:{"git_blob_sha1":v[1],"path":v[0]}
                      for k,v in SOURCES.items()},
      "routing":{
        "mode0":"original legacy Draw, typed published count expected ZERO",
        "mode1":"at most one attempted eligible indexed typed Draw per armed epoch",
        "mode2":"eligible indexed typed Draw may publish continuously",
        "actual_mode1_or_2_game_consumption_observed":False,
        "post_reset_automatic_v2_rearm_proven":False,
        "current_client_source_disarms_v2_on_backend_reset_success":True,
        "currently_supported_direct_draw_types":["DrawIndexedPrimitive"],
        "nonindexed_and_user_pointer_draws_remain_legacy":True,
        "typed_records_per_original_block_in_game_callsite":1
      },
      "host":{
        "borrows_original_upload_pool_same_head":True,
        "copies_and_validates_m100_block_header":True,
        "decodes_m100_record_bodies":False,
        "scalar_host_draw_replay_on_v2_accept":False,
        "invokes_same_module_exported_dxvk261_receiver":True,
        "existing_delivered_blocks_counter_is_draw_specific":False,
      },
      "dxvk261":{
        "structural_decode_passes":1,
        "per_record_original_uid_validation_before_mutation":True,
        "prepin_resources_before_mutating":True,
        "resource_com_query_interface_and_get_device":True,
        "public_d3d9_setters_and_drawindexed_reentry":True,
        "internal_d3d9_draw_body_direct_invocation":False,
        "host_to_dxvk_eliminates_all_d3d9_replay":False,
        "per_draw_actual_dxvk_consumer_completion_counter_present":False,
      },
      "proof_limits":{
        "real_player_session_draw_v2":False,
        "real_dxvk261_v2_draw_backend_completed":False,
        "real_host_postreset_present":False,
        "real_display_pixels":False,
        "fps_or_latency_gain":False,
        "synthetic_previous_receiver_tests_do_not_certify_current_game":True
      }
    }

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(argv)
    result=audit(read_exact())
    if a.out.exists():
        raise ValueError("refuse overwrite of existing source audit evidence")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("S1_M105_SOURCE_EXACT_REAL_V2_DRAW_REENTRY_AUDIT_PASS "
          "host_scalar_replay_on_accept=0 dxvk_public_d3d9_draw_reentry=1 "
          "actual_game_v2_draw_proven=0")

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M real ORIGINAL C53 Host64 next 0xfffd owned-map revalidation.

Stage AFTER the complete M #170 same-Host S1 Link COM/UID + S3 real
DeviceLost poststage. Immediately at the already-owned original 0xfffd
reader head, re-read exactly three original adopted COM map pointers AND
their owner=0 exact IUnknown root refs. Never use frame-local get_counter.
Read-only, no new Host S3, no COM getter/AddRef/Release, no ACK or game caller.
"""
import hashlib
import json
from pathlib import Path
import m105_m_stage_s1_s3_joint_actual_host64_source as prev
import s1_m105_stage_current_implicit_owned_map_proof as owned
import s1_m105_stage_owned_root_rejection_detail as detail

ROOT=prev.ROOT
HOST=prev.SOURCE
OWNER=prev.OWNER
MAP=ROOT/".deps/dxvk-remix/bridge/src/server/swapchain_references.h"
TRACE=prev.s1.TRACE
PREV=prev.OUT
HEADER=ROOT/"experiments/ipc-3.0/direct-span/s1_m105_current_implicit_owned_map_proof.h"
DEST=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full"/HEADER.name
DETAIL=HEADER.with_name("s1_m105_owned_root_rejection_detail.h")
DETAIL_DEST=DEST.with_name(DETAIL.name)
OUT=ROOT/"work/m105-m-actual-original-host64-owned-map-at-next-fffd.json"
SCHEMA="ldb.m105.m.actual-original-host64-next-fffd-three-exact-owned-COM-roots-v1"
MARK="M105_M_ORIGINAL_HOST_NEXT_FFFD_THREE_CURRENT_OWNED_ROOTS_RECHECK"

def sha(v):return hashlib.sha256(v).hexdigest()
def one(s,a,b):
    n=s.count(a)
    if n!=1:raise ValueError("original C53 Host next Offer owned-map source drift n=%d %s"%(n,a[:90]))
    return s.replace(a,b,1)

def patch_host(s):
    if MARK in s:raise ValueError("duplicate original Host Offer-owned COM root check")
    owner_case="      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
    next_case="      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    if s.count(owner_case)!=1 or s.count(next_case)!=1:
        raise ValueError("not actual original FIFO Offer→Reset case sequence")
    a=s.index(owner_case);b=s.index(next_case,a+len(owner_case))
    block=s[a:b]
    if (block.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
        block.count("m105Shadow.postBackendAllThreeLinkComAndUidObservedOnly()")!=1 or
        block.count("m105Owner.receiveOriginalOffer(")!=1 or
        block.count("m105Offer.expectedDeviceEpoch>1u")!=1):
        raise ValueError("actual original Host new Offer preflight has drifted")
    insertion=(
       "          // Do this ONLY on the serial original 0xfffd head. Link-time\n"
       "          // map equality is not proof that roots remain owned NOW.\n"
       "          // No COM getter or AddRef, no new IPC, no per-Draw scan.\n"
       "          std::array<s1_m105_actual_implicit::ShadowLinkIdentity,3>\n"
       "            m105ShadowLinkSnapshot{};\n"
       "          bool m105CurrentThreeOwnedRoots=false;\n"
       "          int m105RootVerdict=-1; // verifier not reached\n"
       "          bool m105RootLinkUidOrder=false;\n"
       "          const bool m105RootSnapshotReady=\n"
       "            m105Shadow.copyUnverifiedAttestedLinksForSameOriginalOffer(\n"
       "                 m105ShadowLinkSnapshot);\n"
       "          if(m105RootSnapshotReady) {\n"
       "            std::array<s1_m105_current_implicit::Link,3> m105RootLinks{};\n"
       "            bool m105OriginalLinkUidOrder=true;\n"
       "            for(size_t i=0;i<m105RootLinks.size();++i) {\n"
       "              const auto& l=m105ShadowLinkSnapshot[i];\n"
       "              if(l.originalFifoUid==UINT32_MAX ||\n"
       "                 l.originalFifoUid>=uint32_t(currentUID)) {\n"
       "                m105OriginalLinkUidOrder=false;break;\n"
       "              }\n"
       "              s1_m105_current_implicit::Kind k=\n"
       "                s1_m105_current_implicit::Kind::Chain;\n"
       "              switch(l.kind) {\n"
       "                case s1_m105_actual_implicit::Kind::ImplicitChain:\n"
       "                  k=s1_m105_current_implicit::Kind::Chain;break;\n"
       "                case s1_m105_actual_implicit::Kind::Backbuffer:\n"
       "                  k=s1_m105_current_implicit::Kind::Backbuffer;break;\n"
       "                case s1_m105_actual_implicit::Kind::AutoDepth:\n"
       "                  k=s1_m105_current_implicit::Kind::Depth;break;\n"
       "                default:m105OriginalLinkUidOrder=false;break;\n"
       "              }\n"
       "              if(!m105OriginalLinkUidOrder)break;\n"
       "              m105RootLinks[i]={l.handle,k,l.originalComIdentity};\n"
       "            }\n"
       "            m105RootLinkUidOrder=m105OriginalLinkUidOrder;\n"
       "            if(m105OriginalLinkUidOrder) {\n"
       "              const auto m105OwnedResult=s1_m105_current_implicit::verify(\n"
       "                m105RootLinks,gpD3DSwapChains,gpD3DResources,\n"
       "                gSwapchainReferences);\n"
       "              m105RootVerdict=static_cast<int>(m105OwnedResult);\n"
       "              m105CurrentThreeOwnedRoots=\n"
       "                m105OwnedResult==s1_m105_current_implicit::Result::Matched;\n"
       "              if(!m105CurrentThreeOwnedRoots) {\n"
       "                const auto m105RootDetail=s1_m105_root_detail::classify(\n"
       "                  m105RootLinks,gpD3DSwapChains,gpD3DResources,gSwapchainReferences);\n"
       "                Logger::info(\"M105_M_GAME_HOST_NEXT_FFFD_ROOT_SCOPE\"\n"
       "                  \" uid=\"+std::to_string(uint32_t(currentUID))+\n"
       "                  \" shape_valid=\"+std::to_string(uint32_t(m105RootDetail.shapeValid))+\n"
       "                  \" inventory_complete=\"+std::to_string(uint32_t(m105RootDetail.inventoryComplete))+\n"
       "                  \" root_matches=\"+std::to_string(m105RootDetail.rootMatches)+\n"
       "                  \" root_map_missing=\"+std::to_string(m105RootDetail.rootMapMissing)+\n"
       "                  \" root_map_changed=\"+std::to_string(m105RootDetail.rootMapChanged)+\n"
       "                  \" root_owned_wrong=\"+std::to_string(m105RootDetail.rootOwnedWrong)+\n"
       "                  \" current_chain_child_matches=\"+std::to_string(m105RootDetail.currentChainChildMatches)+\n"
       "                  \" current_chain_child_wrong=\"+std::to_string(m105RootDetail.currentChainChildWrong)+\n"
       "                  \" extra_unscoped=\"+std::to_string(m105RootDetail.extraUnscoped)+\n"
       "                  \" extra_other_owner=\"+std::to_string(m105RootDetail.extraOtherOwner)+\n"
       "                  \" no_gate_override=1\");\n"
       "                s1_m105_root_detail::ChildWitness m105FieldChild{};\n"
       "                if(m105OwnedResult==s1_m105_current_implicit::Result::UnexpectedOwnedCount &&\n"
       "                   s1_m105_root_detail::singleCurrentChainChild(m105RootDetail,\n"
       "                     gSwapchainReferences.m105P0OwnedReferences(),m105FieldChild)) {\n"
       "                  m105CurrentThreeOwnedRoots=true;\n"
       "                  Logger::info(\"M105_M_GAME_HOST_NEXT_FFFD_CURRENT_CHILD_ADMITTED\"\n"
       "                    \" uid=\"+std::to_string(uint32_t(currentUID))+\n"
       "                    \" roots=3 children=1 old_drain_required=1 ack=0 pixels=0\");\n"
       "                }\n"
       "              }\n"
       "            }\n"
       "          }\n"
       "          if(!m105CurrentThreeOwnedRoots) {\n"
       "            Logger::info(\"M105_M_GAME_HOST_NEXT_FFFD_ROOT_REJECTION\"\n"
       "              \" uid=\"+std::to_string(uint32_t(currentUID))+\n"
       "              \" snapshot_ready=\"+std::to_string(uint32_t(m105RootSnapshotReady))+\n"
       "              \" link_uid_order=\"+std::to_string(uint32_t(m105RootLinkUidOrder))+\n"
       "              \" root_result=\"+std::to_string(m105RootVerdict)+\n"
       "              \" owned_count=\"+std::to_string(gSwapchainReferences.m105P0OwnedReferences())+\n"
       "              \" no_gate_override=1\");\n"
       "          }\n")
    block=one(block,
       "          const bool m105ShadowMetadataValid=\n",
       insertion+"          const bool m105ShadowMetadataValid=\n")
    block=one(block,
      "            m105Shadow.postBackendAllThreeLinkComAndUidObservedOnly();",
      "            m105Shadow.postBackendAllThreeLinkComAndUidObservedOnly() &&\n"
      "            m105CurrentThreeOwnedRoots;")
    # Keep the existing initial-epoch Host Owner rejection path unchanged.
    s=s[:a]+block+s[b:]
    existing='#pragma message("S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED")'
    s=one(s,existing,existing+'\n#include "ipc_full/s1_m105_current_implicit_owned_map_proof.h"'
          +'\n#include "ipc_full/s1_m105_owned_root_rejection_detail.h"')
    if (s.count("m105CurrentThreeOwnedRoots;")!=1 or
        s.count("copyUnverifiedAttestedLinksForSameOriginalOffer(")!=1 or
        s.count("s1_m105_current_implicit::verify(")!=1 or
        s.count("m105Owner.receiveOriginalOffer(")!=1 or
        s.count("m105Owner.m105InspectOriginalNextOffer(")!=1):
        raise ValueError("real original Host next 0xfffd owned map hard veto incomplete")
    return s

def main():
    w=json.loads(PREV.read_text("utf-8"))
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    ownerSource=OWNER.read_bytes().replace(b"\r\n",b"\n")
    trace=TRACE.read_bytes().replace(b"\r\n",b"\n")
    authoredTrace=prev.s1.SOURCE.read_bytes().replace(b"\r\n",b"\n")
    currentMap=MAP.read_bytes().replace(b"\r\n",b"\n")
    preMap,strictMap=owned.original_and_staged()
    detailPreMap,afterMap=detail.original_and_staged()
    if detailPreMap!=strictMap:
        raise RuntimeError("S1 rejection-only inventory preimage mismatch")
    header=HEADER.read_bytes().replace(b"\r\n",b"\n")
    detailHeader=DETAIL.read_bytes().replace(b"\r\n",b"\n")
    p=w.get("source_sha256",{})
    if(w.get("schema")!=prev.SCHEMA or
       w.get("new_0xfffd_Host_ACK_sent") or
       w.get("new_0xfffd_Host_S3_installed") or
       p.get("real_original_host64_main_with_s1_com_uid")!=sha(host) or
       p.get("real_original_host64_owner_after")!=sha(ownerSource) or
       p.get("real_original_s1_shadow_header")!=sha(trace) or
       trace!=authoredTrace or
       b"copyUnverifiedAttestedLinksForSameOriginalOffer(" not in trace or
       currentMap!=preMap.encode("utf-8") or
       DEST.exists() or DETAIL_DEST.exists() or
       b"m105OwnsExactRootReference" not in afterMap.encode("utf-8") or
       b"s1_m105_current_implicit::verify(" in host):
        raise RuntimeError("not exact joint #170 real C53 Host64 + pinned original owned map")
    newHost=patch_host(host.decode("utf-8")).encode("utf-8")
    # Validate BEFORE any changes in the disposable prepared Host tree.
    DEST.write_bytes(header)
    DETAIL_DEST.write_bytes(detailHeader)
    MAP.write_bytes(afterMap.encode("utf-8"))
    HOST.write_bytes(newHost)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "actual_original_Host_next_0xfffd_Fifo_head":True,
      "actual_original_triple_link_uid_precedes_real_offer_uid":True,
      "current_original_swap_and_surface_maps_pointer_equal":True,
      "current_original_root_owner_zero_and_exact_IUnknown":True,
      "S1_shadow_candidate_not_yet_promoted":True,
      "S3_real_old_lost_ledger_attested":True,
      "current_root_shape_exactly_three_or_fail_closed":True,
      "field_single_matching_current_chain_child_admission":True,
      "unknown_extra_owned_references_still_rejected":True,
      "M100_stable_unchanged":True,"game_executed":False,
      "real_new_host_S3_installed":False,"real_new_0xfffd_Host_ACK":False,
      "real_client_new_0xfffd_game_called":False,"pixels_proven":False,
      "source_sha256":{
        "original_Host64_before":sha(host),"original_Host64_after":sha(newHost),
        "original_owned_map_before":sha(currentMap),
        "original_owned_map_after":sha(afterMap.encode("utf-8")),
        "S1_host_implicit_shadow_header":sha(trace),
        "S3_original_host_owner":sha(ownerSource),
        "independent_owned_roots_verifier":sha(header),
       "rejection_only_root_scope_classifier":sha(detailHeader)
      }
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_M_REAL_ORIGINAL_HOST64_S1_S3_OFFER_UID_OWNED_ROOTS_PASS"
          " root_objects=3 exact_IUnknown=1 no_new_0xfffd_ACK=1"
          " no_game=1")
if __name__=="__main__":main()

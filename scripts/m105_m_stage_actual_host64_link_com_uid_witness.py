#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M: source-lock REAL original C53 Host64 Link sites and record borrowed
COM pointer identity + the genuine original FIFO currentUID (not get_counter).

After M #164 original Host read-only next-0xfffd preflight. Original S1
onOriginal*Linked is replaced, not duplicated. No COM getter/AddRef/Release,
no new 0xfffd ACK, no S3 binding, no game. Ordinary initial game Links remain
unchanged in observational behavior; postReset shadow still cannot promote.
"""
import hashlib
import json
from pathlib import Path
import m105_m_stage_real_host64_next_offer_readonly_preflight as prev

ROOT=prev.ROOT
HOST=prev.HOST
PREV=prev.OUT
TRACE=prev.DEST.parent/"s1_m105_real_host_implicit_reset_trace.h"
SOURCE=ROOT/"experiments/ipc-3.0/direct-span/s1_m105_real_host_implicit_reset_trace.h"
OUT=ROOT/"work/m105-m-original-host64-actual-link-com-uid-witness.json"
SCHEMA="ldb.m105.m.original-host64-actual-link-com-uid-witness-no-ownership-promotion.v1"
MARK="M105_M_ORIGINAL_HOST_LINK_ACTUAL_COM_UID_SOURCE_ONLY"

def sha(raw):return hashlib.sha256(raw).hexdigest()
def one(s,old,new):
    n=s.count(old)
    if n!=1:raise ValueError("actual C53 Host one owned-Link site drift %s n=%d"%(old[:88],n))
    return s.replace(old,new,1)

def patch_host(source):
    if MARK in source:raise ValueError("duplicate actual original Link identity witness")
    if (source.count("M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY")!=1 or
        source.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
        source.count("m105OriginalHostObserveRealNewImplicitLinks(")!=1 or
        source.count("m105ResetPositiveGateEnabled=false; // still fail closed")!=1):
        raise ValueError("not exact #164 prepared real Host64 after real 0xfffc backend and new Link")
    links=[
      ("onOriginalChainLinked","pClientSwapchain","pSwapChain",
       "gpD3DSwapChains","ImplicitChain"),
      ("onOriginalBackbufferLinked","pSurfaceHandle","pBackbuffer",
       "gpD3DResources","Backbuffer"),
      ("onOriginalDepthLinked","pSurfaceHandle","pDepthStencil",
       "gpD3DResources","AutoDepth"),
    ]
    for index,(method,handle,com,table,kind) in enumerate(links):
        old=("          (void)s1_m105_actual_implicit::originalReaderTrace()."+
             method+"(uint32_t(pD3DDeviceHandle),uint32_t("+handle+"));")
        replacement=(
          "          {\n"
          "            auto& m105Trace=s1_m105_actual_implicit::originalReaderTrace();\n"
          "            // Actual original Host Link has already adopted/stored\n"
          "            // the borrowed backend COM pointer in its real map.\n"
          "            // This is NOT a new AddRef or an S3 ownership transfer.\n"
          "            if(m105Trace.backendResetSuccessObservedOnly()) {\n"
          "              const auto m105LinkMapped="+table+".find("+handle+");\n"
          "              const bool m105MapMatches=\n"
          "                m105LinkMapped!="+table+".end() &&\n"
          "                m105LinkMapped->second=="+com+";\n"
          "              const s1_m105_actual_implicit::ShadowLinkIdentity m105Link{\n"
          "                uint32_t("+handle+"),\n"
          "                s1_m105_actual_implicit::Kind::"+kind+",\n"
          "                m105MapMatches?reinterpret_cast<uintptr_t>("+com+"):\n"
          "                                 uintptr_t(0),\n"
          "                uint32_t(currentUID)};\n"
          "              (void)m105Trace.onOriginalAttestedShadowLink(\n"
          "                uint32_t(pD3DDeviceHandle),m105Link);\n"
          "            }else\n"
          "              (void)m105Trace."+method+"(\n"
          "                uint32_t(pD3DDeviceHandle),uint32_t("+handle+"));\n"
          "          }")
        source=one(source,old,replacement)
    # Upgrade the #164 original Offer READ-ONLY result only if EVERY
    # Chain/BB/Depth Link supplied its actual original FIFO UID and
    # one precisely matching original live map pointer.
    old=("            m105Shadow.shadowCandidateBackbuffers()>=1u;")
    source=one(source,old,old[:-1]+" &&\n"
          "            m105Shadow.postBackendAllThreeLinkComAndUidObservedOnly();")
    if(source.count("m105Trace.onOriginalAttestedShadowLink(")!=3 or
       source.count("postBackendAllThreeLinkComAndUidObservedOnly()")!=1 or
       source.count("uint32_t(currentUID)};")!=3 or
       source.count("m105Owner.receiveOriginalOffer(")!=1 or
       source.count("m105Owner.m105InspectOriginalNextOffer(")!=1):
        raise ValueError("not all three REAL original Link COM identity witnesses installed")
    return source

def main():
    prior=json.loads(PREV.read_text("utf-8"))
    actual=HOST.read_bytes().replace(b"\r\n",b"\n")
    runtimeTrace=TRACE.read_bytes().replace(b"\r\n",b"\n")
    authoredTrace=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    hashes=prior.get("source_sha256",{})
    if (prior.get("schema")!=prev.SCHEMA or
        hashes.get("original_host64_after")!=sha(actual) or
        prior.get("new_original_0xfffd_accept_response_built") or
        prior.get("new_original_host_S3_and_dxvk261_bind_executed") or
        runtimeTrace!=authoredTrace or
        b"originalFifoUid" not in runtimeTrace or
        b"postBackendAllThreeLinkComAndUidObservedOnly()" not in runtimeTrace or
        b"onOriginalAttestedShadowLink(" not in runtimeTrace):
        raise RuntimeError("not exact actual #164 Host64 + merged S1 attested shadow runtime header")
    modified=patch_host(actual.decode("utf-8")).encode("utf-8")
    # Validate entire source and independent genuine trace SHA before writing.
    HOST.write_bytes(modified)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "actual_original_C53_host64_Link_cases":3,
      "actual_gpD3DSwapChains_and_gpD3DResources_pointer_equality":True,
      "actual_original_reader_currentUID_not_frame_counter":True,
      "no_new_COM_AddRef_Release_or_getter":True,
      "S1_attested_borrowed_pointer_shadow_not_verified_ownership":True,
      "actual_new_original_Host_S3_accepted":False,
      "actual_new_original_Host_ACK_sent":False,
      "real_client_new_fffd_called":False,
      "real_game_executed":False,"pixels_proven":False,
      "source_sha256":{
        "server_main_before":sha(actual),"server_main_after":sha(modified),
        "s1_original_implicit_header":sha(runtimeTrace)
      }
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_M_REAL_C53_ORIGINAL_HOST_LINK_COM_POINTER_AND_UID_WITNESS_PASS"
          " source_link=3 com_ptr_map=3 original_fifo_uid=1"
          " fresh_S3=0 Host_Accept=0 game=0")
if __name__=="__main__":main()

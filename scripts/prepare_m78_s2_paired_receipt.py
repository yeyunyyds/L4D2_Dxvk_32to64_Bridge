#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Integrate isolated S2 FR3 into actual paired C53+M74+M75 source identity.

The S2 Client observer is explicitly compiled into this one experimental
candidate; unlike S2's standalone variant, keep C53 shared Host/ABI intact.
This integration is NOT observer OFF and has NO game-performance proof.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL

DEST=ROOT/"work/ipc-full-build.json"
HEADERS=("c49_shader_overlap.h","s2_client_publication_audit.h",
         "s2_client_capture_ring.h","s2_fr3_live_hooks.h")
FLAG="LDB_PSCS_S2_READ_ONLY_AUDIT=1"

def verify():
    obj=json.loads(DEST.read_text(encoding="utf-8"))
    if (obj.get("variant")!="pscs-native-c53-dxvk-shared-host"
        or obj.get("gameplay_validated") is not False
        or obj.get("m75_host_route_summary_source_locked") is not True
        or obj.get("m74_texture_v4_source_locked") is not True
        or obj.get("m78_s2_fr3_source_headers_present") is not True):
        raise RuntimeError("M78 S2 requires real C53+M74+M75 frozen, untested Host")
    base=ROOT/"experiments/ipc-3.0/core"
    for name in HEADERS:
        dest=UTIL/"ipc_full"/name
        origin=base/name
        if not dest.is_file() or dest.read_text(encoding="utf-8")!=origin.read_text(encoding="utf-8"):
            raise RuntimeError("M78 S2 header different from pinned Git source: "+name)
        key=dest.relative_to(ROOT).as_posix()
        if obj["source_hashes"].get(key)!=hashlib.sha256(dest.read_bytes()).hexdigest():
            raise RuntimeError("M78 S2 live helper not in frozen C53 identity: "+key)
    generated=json.loads((ROOT/"work/s2-fr3-real-client/overlay-manifest.json").read_text())
    for path,entry in generated.items():
        if obj["source_hashes"].get(path)!=hashlib.sha256((ROOT/path).read_bytes()).hexdigest():
            raise RuntimeError("M78 S2 actual Client hook not source frozen: "+path)
        if entry.get("after")!=obj["source_hashes"][path]:
            raise RuntimeError("M78 S2 extra source modification after overlay: "+path)
    client=(UTIL.parent/"client/d3d9_device.cpp").read_text(encoding="utf-8")
    command=(UTIL/"util_bridgecommand.cpp").read_text(encoding="utf-8")
    stream=(UTIL/"ipc_full/pscs_stream.h").read_text(encoding="utf-8")
    if (client.count("ldb_s2_fr3::original(")!=7
        or client.count("ldb_s2_fr3::existingSkip(")!=2
        or "ldb_s2_fr3::committed(" not in command
        or "ldb_s2_fr3::physical(used);" not in stream):
        raise RuntimeError("M78 S2 actual 7 API, 2 skip, queue and publish hooks missing")
    # S2 FR6 is a complete attached module: its source order and game
    # runtime toggle must be attested in the *combined* M79 C53 build,
    # not merely by a green isolated Client experiment.
    header=(UTIL/"ipc_full/s2_fr3_live_hooks.h").read_text(encoding="utf-8")
    if (not ("../config/config.h" in header
        and 'bridge_util::Config::getOption<bool>("client.s2Fr6Counters",false)' in header)
        or "if(!enabled())return;" not in header):
        raise RuntimeError("S2 FR6 game Client bridge.conf-latched OFF-by-default module absent")
    markers=(
        "fr4Snapshot.emplace(ldb_s2_fr3::summary());",
        "++s_cmdUID;",
        "s_pWriterChannel->m_mutex.unlock();",
        "++s_cmdCounter;",
        'Logger::info(format_string("LDB S2 FR3 counts '
    )
    positions=[command.find(key) for key in markers]
    if any(k<0 for k in positions) or positions!=sorted(positions):
        raise RuntimeError("S2 FR6 source lock-order contract: log must follow UID/owner/unlock")
    if command.count('Logger::info(format_string("LDB S2 FR3 counts ')!=1:
        raise RuntimeError("S2 FR6 one bounded post-unlock receipt required")
    if "fr4Snapshot.has_value()" not in command or "ldb_s2_fr3::enabled()" not in command:
        raise RuntimeError("S2 FR6 sparse runtime gating missing")
    obj["s2_fr6_ready_source_locked"]=True
    obj["s2_fr6_client_bridge_conf_key"]="client.s2Fr6Counters"
    obj["s2_fr6_client_runtime_default_on"]=False
    obj["s2_fr6_client_log_post_unlock"]=True
    obj["s2_fr6_client_source_sha256"]=hashlib.sha256(
        ((UTIL/"ipc_full/s2_fr3_live_hooks.h").read_bytes()+
         (UTIL/"util_bridgecommand.cpp").read_bytes())).hexdigest()
    obj["m78_s2_fr3_x86_client_only"]=True
    obj["m78_s2_fr3_compiled_flag"]=FLAG
    obj["m78_s2_fr3_read_only"]=True
    obj["m78_s2_fr3_compiler_verified"]=False
    obj["m78_s2_fr3_report_every_committed"]=65536
    obj["m78_s2_fr3_gameplay_observer_overhead"]=None
    obj["m78_s2_fr3_has_no_source_suppression"]=True
    obj["gameplay_validated"]=False
    DEST.write_text(json.dumps(obj,indent=2)+"\n",encoding="utf-8")
    print("M78_S2_FR3_MATCHED_C53_M74_M75_SOURCE_FROZEN_PASS",obj["build_id"])

if __name__=="__main__":
    verify()

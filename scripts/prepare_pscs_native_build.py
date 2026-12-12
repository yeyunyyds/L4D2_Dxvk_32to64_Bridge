#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Freeze a coherent native PSCS client/host/IPC build identity for packaging.
Run *after* the native hotpath overlay and *before* any fixture extraction/build.
"""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BRIDGE=ROOT/".deps/dxvk-remix/bridge"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SOURCE_FILES=(
    "src/util/ipc_full/message_queue.h",
    "src/util/ipc_full/c39_native_observer.h",
    "src/util/ipc_full/pscs_stream.h",
    "src/util/ipc_full/upload_pool.h",
    "src/util/ipc_v2/transport.h",
    "src/util/ipc_v2/platform.h",
    "src/util/util_bridgecommand.h",
    "src/util/util_bridgecommand.cpp",
    "src/util/api_wait_diagnostics.h",
    "src/client/d3d9_device.cpp",
    "src/server/main.cpp",
)
# Separate optional C46 Host overlay; never change the baseline identity.
C46_FILES=("src/util/ipc_full/c45_bridge_receiver.h",)
# C50 extends the opt-in Host receiver with a versioned Draw ingress.
C50_FILES=("src/util/ipc_full/c50_bridge_receiver.h",)
C51_FILES=("src/util/ipc_full/c51_bridge_receiver.h",)
C53_FILES=("src/util/ipc_full/c53_host_resource_snapshot.h",)
# M74 opt-in, independently negotiated texture v4 contract and x64-only
# resource-ID snapshot. Include both in native package identity only if
# this isolated experiment actually installed them.
M74_FILES=("src/util/ipc_full/c61_bridge_receiver_contract.h",
           "src/util/ipc_full/c74_host_texture_snapshot.h",)
# M75 Host-only bounded Draw/Reset route provenance.
M75_FILES=("src/util/ipc_full/m75_host_route_counters.h",)
M80_FILES=("src/util/ipc_full/m80_native_shader_wire.h",
           "src/util/ipc_full/s1_v5_shader_receiver.h",
           "src/util/ipc_full/m80_host_shader_snapshot.h",)
M81_FILES=("src/util/ipc_full/m81_config_policy.h",
           "src/util/ipc_full/m81_shader_runtime_config.h",)
M85_FILES=("src/util/ipc_full/m85_native_route_version.h",)
M89_FILES=("src/util/ipc_full/m89_v5_prefix_gate.h",)
M84_HOST_S3_FILES=(
    "src/util/ipc_full/s3_dxvk261_host_collector.cpp",
    "src/util/ipc_full/s3_dxvk261_host_collector.h",
    "src/util/ipc_full/s3_dxvk261_global_staging.h",
    "src/util/ipc_full/s3_dxvk261_per_draw_up.h",
    "src/util/ipc_full/s3_dxvk261_integration_contract.h",
)
M78_PROFILE_FILES=("src/util/ipc_full/m78_profile_logic.h",
                   "src/util/ipc_full/m78_field_profile.h",)
M78_S2_FR3_FILES=("src/util/ipc_full/c49_shader_overlap.h",
                 "src/util/ipc_full/s2_client_publication_audit.h",
                 "src/util/ipc_full/s2_client_capture_ring.h",
                 "src/util/ipc_full/s2_fr3_live_hooks.h",)
M78_S3_FILES=("src/util/ipc_full/m78_s3_host_readout.h",
              "src/util/ipc_full/s3_dxvk_discard_throttle_probe.h",
              "src/util/ipc_full/s3_dxvk_discard_size_bins.h",)
# C63 is opt-in, source-shared upload queue and versioned v5 Host-only ABI.
C63_FILES=("src/util/ipc_full/c62_upload_receiver.h",
           "src/util/ipc_full/c63_host_upload_queue.h",)
C66_FILES=("src/util/ipc_full/c65_discard_patch_coalescer.h",)
C68_FILES=("src/util/ipc_full/c68_host_owned_inplace.h",)
# C49 read-only Client telemetry files exist only in its isolated overlay.
C49_FILES=("src/util/ipc_full/c49_shader_overlap.h",
           "src/util/util_bridgecommand.cpp")
FROZEN="70bb218ddc62d4ec70d26ee6470884627195e7a5"
def main():
    subprocess.run(["git","diff","--exit-code",FROZEN,"HEAD","--","VERSION",
                    "patches/l4d2-bridge.patch"],cwd=ROOT,check=True)
    overlay=json.loads(MANIFEST.read_text(encoding="utf-8"))
    source_hashes={}
    extra=tuple(x for x in C46_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in C50_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in C51_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in C53_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M74_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M75_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M80_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M81_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M84_HOST_S3_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M85_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M89_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M78_PROFILE_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in M78_S2_FR3_FILES+M78_S3_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in C63_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in C66_FILES if (BRIDGE/x).is_file())
    extra+=tuple(x for x in C68_FILES if (BRIDGE/x).is_file())
    if (BRIDGE/C49_FILES[0]).is_file():
        extra+=C49_FILES
    for rel in SOURCE_FILES+extra:
        p=BRIDGE/rel
        key=p.relative_to(ROOT).as_posix()
        digest=hashlib.sha256(p.read_bytes()).hexdigest()
        source_hashes[key]=digest
        if key in overlay and digest != overlay[key]["after"]:
            raise RuntimeError("Native overlay differs from prepared source: "+key)
    if not overlay or len(overlay)<5:
        raise RuntimeError("Expected native Client + Host + transport overlay")
    for name in overlay:
        if name not in source_hashes:
            raise RuntimeError("Overlay source missing from identity: "+name)
    message=(BRIDGE/"src/util/ipc_full/message_queue.h").read_text(encoding="utf-8")
    server=(BRIDGE/"src/server/main.cpp").read_text(encoding="utf-8")
    client=(BRIDGE/"src/client/d3d9_device.cpp").read_text(encoding="utf-8")
    if "#define LDB_PSCS_NATIVE_HOTPATH 1" not in message:
        raise RuntimeError("Native PSCS protocol not enabled")
    if "drainNativeScalar(" not in server or client.count("submitNativeScalar(")<8:
        raise RuntimeError("Native production callers/dispatcher not installed")
    source_hashes["patches/l4d2-bridge.patch"]=hashlib.sha256(
        (ROOT/"patches/l4d2-bridge.patch").read_bytes()).hexdigest()
    hashval=hashlib.sha256(json.dumps(source_hashes,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    build="ldb-pscs-native-dev+"+hashval[:16]
    (BRIDGE/"src/util/ipc_v2/ipc_v2_build.h").write_text("".join(
        f"#define LDB_IPC_V2_BUILD{i} 0x{hashval[i*8:i*8+8]}u\n"for i in range(4)),
        encoding="utf-8")
    receipt=dict(
        variant="pscs-native",build_id=build,protocol_source_sha256=hashval,
        source_hashes=source_hashes,
        protocol="PSCS compatibility + native typed Client/Host ordered lanes",
        protocol_version="0x00020004",
        protocol_build_tag="native; distinct from pscs-compat",
        message_blocks=64,message_block_bytes=4096,record_header_bytes=16,
        upload_page_bytes=4096,upload_slots=1024,default_batch=8,
        supported_batches=[1,2,4,8,16,32],legacy_data_ring=False,
        upload_leases=True,direct_typed_dispatch=True,
        native_commands=[
            "SetRenderState","SetStreamSource","SetSamplerState","SetIndices",
            "SetVertexShader","SetPixelShader","DrawPrimitive","DrawIndexedPrimitive"],
        native_reply_router=False,
        game_tested=False,gameplay_validated=False,
        install_document="docs/IPC-3.0-PSCS-NATIVE-TEST.md",
        baseline="v1.3.7 70bb218ddc62d4ec70d26ee6470884627195e7a5",
        fallback_checkpoint="backup/v1.3.8-pscs-compat",
        last_native_ci_success=48519260154)
    receipt["m74_texture_v4_source_locked"]=all((BRIDGE/x).is_file() for x in M74_FILES)
    receipt["m74_texture_v4_runtime_default_enabled"]=False
    receipt["m74_texture_v4_receiver"]="LdbDxvkQueryTextureDrawBatchV4" if receipt["m74_texture_v4_source_locked"] else None
    receipt["m80_shader_v5_source_locked"]=all((BRIDGE/x).is_file() for x in M80_FILES)
    receipt["m81_shader_game_config_source_locked"]=all((BRIDGE/x).is_file() for x in M81_FILES)
    receipt["m89_v5_map_free_native_prefix_gate_compiled"]=all(
        (BRIDGE/x).is_file() for x in M89_FILES)
    receipt["m89_game_speedup_verified"]=False
    receipt["m85_exact_executed_dxvk_v345_route_source_locked"]=all(
        (BRIDGE/x).is_file() for x in M85_FILES)
    receipt["m85_exact_native_route_audit_default_enabled"]=False
    receipt["m84_official_dxvk261_s3_host_collector_source_locked"]=all(
        (BRIDGE/x).is_file() for x in M84_HOST_S3_FILES)
    receipt["m84_official_dxvk261_s3_telemetry_default_enabled"]=False
    receipt["m84_official_dxvk261_s3_telemetry_config_key"]="experimental.m84S3Telemetry"
    receipt["m81_shader_game_config_default_enabled"]=False
    receipt["m80_shader_v5_runtime_default_enabled"]=False
    receipt["m80_native_inline_const_max_vec"]=14 if receipt["m80_shader_v5_source_locked"] else None
    receipt["m75_host_route_summary_source_locked"]=(BRIDGE/M75_FILES[0]).is_file()
    receipt["m75_minimal_receipt_always_on"]=receipt["m75_host_route_summary_source_locked"]
    receipt["m75_expanded_summary_default_enabled"]=False
    receipt["m78_config_mode_source_locked"]=all((BRIDGE/x).is_file() for x in M78_PROFILE_FILES)
    receipt["m78_config_profile_default"]="legacy-env"
    receipt["m78_config_profiles_supported"]=["A","B","C"] if receipt["m78_config_mode_source_locked"] else []
    receipt["m78_s2_fr3_source_headers_present"]=all((BRIDGE/x).is_file() for x in M78_S2_FR3_FILES)
    receipt["m78_s2_fr3_x86_only_compile_required"]=receipt["m78_s2_fr3_source_headers_present"]
    receipt["m78_s3_host_source_headers_present"]=all((BRIDGE/x).is_file() for x in M78_S3_FILES)
    out=ROOT/"work/ipc-full-build.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("PSCS_NATIVE_BUILD_ID",build,flush=True)

if __name__=="__main__":
    main()

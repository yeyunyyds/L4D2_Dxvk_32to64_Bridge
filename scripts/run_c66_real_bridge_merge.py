#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C66 real three-mode paired x86 Client->x64 Host->modified DXVK.
Fails if post-Reset Draw uses only the old Host replay fallback.
Full-frame hash parity across ordinary, C63 batch and C66 merged Host.
"""
import argparse
from audit_m78_s3_raw_host import inspect as audit_m78_s3
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from audit_m73_routes import analyze as audit_m73_routes
from audit_m75_summary import analyze as audit_m75_summary

PIXEL = re.compile(
    r"C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=(\d+) indexed=([01]) uploads=(\d+) "
    r"colored=(\d+) hash=([0-9a-f]{16})")
DIRECT = "C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS"
POST_RESET = "C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS"


def logs_under(root):
    result = {}
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".log", ".txt") and p.stat().st_size <= 10*1024*1024:
            result[str(p.relative_to(root))] = p.read_text(
                encoding="utf-8", errors="replace")
    return result


def main():
    ap = argparse.ArgumentParser()
    for flag in ("client", "bridge", "host", "dxvk", "config", "out"):
        ap.add_argument("--"+flag, required=True, type=Path)
    ap.add_argument("--diagnostic-scheduling",action="store_true",
                    help="Preserve the strict three-mode pixel/Reset/v5 proofs but "
                         "record bounded 1ms publish-block splits instead of "
                         "requiring exactly eight 19-record IPC batches")
    ap.add_argument("--with-c68",action="store_true",
                    help="Compare fourth real x86/x64 Host mode using C68 in-place arena")
    ap.add_argument("--with-m71",action="store_true",
                    help="Add one real x86/x64 v3 resource Draw plus v5 buffer upload "
                         "mode in the SAME Host session, with strict pre/post Reset proof")
    ap.add_argument("--with-m80",action="store_true",
                    help="One opt-in actual x86 Float4 shader -> x64 Host DXVK v5 test")
    ap.add_argument("--with-m74",action="store_true",
                    help="Two extra matched real tinted-texture modes: "
                         "scalar v5 versus opt-in native DXVK v4 + v5 uploads")
    ap.add_argument("--with-m75",action="store_true",
                    help="Reconcile one actual bounded Host Draw/Reset shutdown receipt "
                         "with M73 real route counts in each x86/x64 mode")
    ap.add_argument("--with-m78-s3",action="store_true",
                    help="Require original loaded x64 DXVK S3 readout in same M75 Host session")
    ap.add_argument("--m78-conf-profiles",action="store_true",
                    help="Run three real x86/x64 A/B/C modes with intentionally conflicting LDB environment")
    ap.add_argument("--m75-minimal",action="store_true",
                    help="With M75: observer OFF still emits minimal route counts")
    ap.add_argument("--with-m73",action="store_true",
                    help="Audit exact real x64 Host scalar Draw handler vs completed "
                         "resource-bound v3 receiver routing on both sides of Reset")
    ap.add_argument("--reverse-order",action="store_true",
                    help="C70: reverse Host mode launch order to expose warmup/scheduler bias")
    args = ap.parse_args()
    if args.with_m80 and not (args.with_m74 and args.with_m75 and args.with_m73 and args.with_m78_s3 and args.with_m71):
        raise RuntimeError("M80 requires genuine C64 v4+v5, M73/M75 routes, S3")
    if args.with_m74 and not (args.with_m71 and args.with_m73 and args.with_c68):
        raise RuntimeError("M74 needs stable M71/M72/M73 and C68 baseline modes")
    if args.with_m75 and not (args.with_m71 and args.with_m73 and args.with_c68):
        raise RuntimeError("M75 needs genuine M71/M73 five- or seven-mode route proof")
    if args.with_m78_s3 and not (args.with_m75 and args.with_m74):
        raise RuntimeError("M78 S3 needs paired seven-mode actual M74 M75 route")
    if args.m78_conf_profiles and not (args.with_m74 and args.with_m75 and args.with_m73):
        raise RuntimeError("M78 A/B/C config test requires M74 M75 and M73 route validation")
    if args.m75_minimal and not args.with_m75:
        raise RuntimeError("M75 minimal receipt requires --with-m75")
    files = {key: getattr(args,key).resolve() for key in
             ("client", "bridge", "host", "dxvk", "config")}
    if not all(p.is_file() for p in files.values()):
        raise RuntimeError("C64 requires exact built paired Bridge and customized DXVK")
    # Fail before process launch if the Bridge would silently ignore this
    # executable and allow Windows' ordinary system d3d9.dll instead.
    configured = re.findall(
        r"(?m)^\s*client\.targetProcess\s*=\s*(\S+)\s*$",
        files["config"].read_text(encoding="utf-8"))
    if configured != ["c64_game_client32.exe"]:
        raise RuntimeError(
            "C64 targetProcess mismatch: expected c64_game_client32.exe, "
            f"actual={configured}; refusing an unbridged false-positive")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    receipts = []
    modes=("ordinary-host", "upload-v5", "merged-v5")
    if args.with_c68:
        modes+=("inplace-v5",)
    if args.with_m71:
        modes+=("direct-draw-upload-v5",)
    if args.with_m74:
        modes+=("texture-scalar-upload-v5","texture-v4-upload-v5")
    if args.with_m80:
        modes+=("shader-scalar-upload-v5","shader-v5-upload-v5")
    if args.m78_conf_profiles:
        modes=("upload-v5","direct-draw-upload-v5","texture-v4-upload-v5")
    execution_order=tuple(reversed(modes)) if args.reverse_order else modes
    print("C70_REAL_HOST_LAUNCH_ORDER " + ",".join(execution_order),flush=True)
    for mode in execution_order:
        enabled = mode != "ordinary-host"
        merged = mode in ("merged-v5", "inplace-v5")
        inplace = mode == "inplace-v5"
        m80_shader = mode == "shader-v5-upload-v5"
        m80_pixel_test = mode in ("shader-scalar-upload-v5","shader-v5-upload-v5")
        m74_texture = mode in ("texture-scalar-upload-v5","texture-v4-upload-v5","shader-scalar-upload-v5","shader-v5-upload-v5")
        m74_v4 = mode in ("texture-v4-upload-v5","shader-v5-upload-v5")
        direct_draw = mode == "direct-draw-upload-v5"
        native_draw_route = direct_draw or m74_v4
        root = out / mode / "game"
        binpath = root / "bin"
        hostpath = binpath / ".l4d2bridge"
        hostpath.mkdir(parents=True, exist_ok=True)
        client = binpath / "c64_game_client32.exe"
        dll = binpath / "dxvk_d3d9.dll"
        for source, dest in (
            (files["client"],client), (files["bridge"],dll),
            (files["host"],hostpath/"L4D2Bridge64.exe"),
            (files["dxvk"],hostpath/"d3d9vk_x64.dll"),
            (files["config"],hostpath/"bridge.conf"),
        ):
            shutil.copy2(source,dest)
        if args.m78_conf_profiles:
            profile={"upload-v5":"A","direct-draw-upload-v5":"B",
                     "texture-v4-upload-v5":"C"}[mode]
            with (hostpath/"bridge.conf").open("a",encoding="utf-8") as stream:
                stream.write("\nexperimental.m78Profile = "+profile+"\n")
        elif m80_shader:
            profile="C"
            with (hostpath/"bridge.conf").open("a",encoding="utf-8") as stream:
                stream.write("\nexperimental.m78Profile = C\n"
                             "experimental.m80ShaderV5 = True\n")
        else:
            profile=None
        env = dict(os.environ,
                   LDB_C51_DXVK_RESOURCES="0" if profile else ("1" if native_draw_route else "0"),
                   LDB_C54_HOST_PROOF="1" if direct_draw else "0",
                   LDB_C55_HOST_RESET_PROOF="1" if direct_draw else "0",
                   LDB_M71_HOST_PROOF="1" if direct_draw else "0",
                   LDB_M73_ROUTE_PROOF="1" if args.with_m73 else "0",
                   LDB_M75_SUMMARY="0" if profile else ("0" if args.m75_minimal else ("1" if args.with_m75 else "0")),
                   LDB_M74_TEXTURE_TEST="1" if m74_texture else "0",
                    # Prove bridge.conf overrides intentionally contradictory env=0.
                    LDB_M80_SHADER_V5="0",
                    LDB_M80_SHADER_TEST="1" if m80_pixel_test else "0",
                   LDB_M74_TEXTURE_V4="0" if profile else ("1" if m74_v4 else "0"),
                   LDB_C63_BUFFER_UPLOAD_V5="0" if profile else ("1" if enabled else "0"),
                   LDB_C63_HOST_PROOF="1",
                   LDB_C66_MERGE_UPLOAD_V5="1" if merged else "0",
                   LDB_C68_INPLACE_UPLOAD_V5="1" if inplace else "0",
                   LDB_C66_HOST_PROOF="1")
        row = {"mode":mode,"success":False}
        try:
            proc = subprocess.run([str(client),str(dll)],cwd=binpath,env=env,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                  text=True,timeout=90,check=False)
            row.update(exit=proc.returncode,client_log=proc.stdout)
            print("C64_MODE",mode,"exit",proc.returncode,flush=True)
            print(proc.stdout,flush=True)
            if proc.returncode:
                raise RuntimeError("actual Bridge Client x86 process failed")
            matches = PIXEL.findall(proc.stdout)
            if len(matches)!=8:
                raise RuntimeError("C64 requires all 8 real dynamic VB/IB Bridge readbacks")
            frames={}
            for idx, indexed, uploads, color, pixels_hash in matches:
                number=int(idx)
                if number in frames or int(indexed)!=(number&1):
                    raise RuntimeError("C64 duplicate/misaligned cycle")
                if int(color)!=4753 or int(uploads)!=19:
                    raise RuntimeError("C64 raster shape mismatch")
                frames[number]={"colored":int(color),"uploads":int(uploads),"hash":pixels_hash}
            if set(frames)!=set(range(8)):
                raise RuntimeError("C64 missing D3D9 Reset lifecycle frames")
            # M72 anti-stale gate: every cycle has a distinct final vertex
            # color, despite the same triangle geometry and Reset boundary.
            # Eight identical hashes would permit an undetected stale upload.
            if len({frame["hash"] for frame in frames.values()}) != 8:
                raise RuntimeError("M72 per-cycle color did not reach actual Draw "
                                   "(stale v5 data or unexpected fixture)")
            if "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS" not in proc.stdout:
                raise RuntimeError("C64 actual Client/Host Reset did not return")
            if "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS" not in proc.stdout:
                raise RuntimeError("C64 real Bridge lifecycle did not finish")
            logs=logs_under(root)
            row["observed_logs"]=list(logs)
            host_logs={name:content for name,content in logs.items()
                       if name.lower().replace("\\","/").endswith("/bridge-host-x64.log")}
            session_logs={name:content for name,content in logs.items()
                          if name.lower().replace("\\","/").endswith("/session-info.txt")}
            row["host_log_paths"]=list(host_logs)
            row["host_session_paths"]=list(session_logs)
            if len(host_logs)!=1:
                raise RuntimeError(f"C64 expected exactly ONE actual x64 Host log; got {list(host_logs)}")
            if len(session_logs)!=1 or not any(
                "role=host-x64 " in value and "bits=64" in value
                for value in session_logs.values()):
                raise RuntimeError("C64 no actual x64 Host startup/PID entry in session-info.txt")
            host_text=next(iter(host_logs.values()))
            if ("Non-RTX standard d3d9vk_x64.dll loaded" not in host_text or
                "L4D2 backend:" not in host_text):
                raise RuntimeError("C64 actual x64 Host did not load custom DXVK backend")
            # M71: a v5 upload proof alone cannot certify that DXVK v3
            # consumed ANY Draw, and C54's one-shot proof alone cannot
            # certify pre-AND-post Reset execution. This per-batch Host
            # marker originates only after the real v3 receiver has
            # consumed an actual resource-bound Draw Native prefix.
            pre_draw = host_text.count(
                "M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED")
            post_draw = host_text.count(
                "M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED")
            c54_draw = "C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS" in host_text
            c55_draw = "C55_REAL_HOST_POST_RESET_DXVK_RESOURCE_DRAW_BYPASS_PASS" in host_text
            row["m71_direct_draw"] = {
                "enabled": direct_draw, "pre_reset_batches": pre_draw,
                "post_reset_batches": post_draw,
                "c54_receiver": c54_draw, "c55_post_reset_receiver": c55_draw}
            if direct_draw:
                if pre_draw < 4 or post_draw < 4 or not (c54_draw and c55_draw):
                    raise RuntimeError(
                        "M71 combined Host lacks 4 real v3 resource+Draw "
                        "batches on EACH side of Reset (or C54/C55 bypass proof)")
            elif pre_draw or post_draw or c54_draw or c55_draw:
                raise RuntimeError("M71 direct v3 Draw ran without opt-in")
            if args.with_m73:
                route = audit_m73_routes(host_text,direct_expected=native_draw_route)
                row["m73_route_audit"] = route
                if direct_draw and (route["pre_reset"]["direct_v3_resource_draws"] != pre_draw or
                                    route["post_reset"]["direct_v3_resource_draws"] != post_draw):
                    raise RuntimeError("M73 real v3 Draw route receipts disagree "
                                       "with independent M71 receiver receipts")
                print("M73_ACTUAL_HOST_DRAW_ROUTE mode="+mode+
                      " pre_direct="+str(route["pre_reset"]["direct_v3_resource_draws"])+
                      " pre_scalar="+str(route["pre_reset"]["scalar_draw_handlers"])+
                      " post_direct="+str(route["post_reset"]["direct_v3_resource_draws"])+
                      " post_scalar="+str(route["post_reset"]["scalar_draw_handlers"]),
                      flush=True)
            if args.with_m78_s3:
                stats=audit_m78_s3(host_text)
                row["m78_s3_loaded_dxvk"]=stats
                print("M78_S3_ACTUAL_HOST_DXVK_SAME_SESSION mode="+mode+
                      " v5_ingress="+str(stats["v5_ingress"])+
                      " original_discards="+str(stats["discard_calls"])+
                      " original_fence_waits="+str(stats["fence_wait_calls"]),flush=True)
            if args.with_m75:
                summary = audit_m75_summary(host_text,
                    expected_direct=native_draw_route,
                    expanded=not args.m75_minimal)
                row["m75_host_summary"] = summary
                if args.with_m73:
                    direct_count=(route["pre_reset"]["direct_v3_resource_draws"]+
                                  route["post_reset"]["direct_v3_resource_draws"])
                    scalar_count=(route["pre_reset"]["scalar_draw_handlers"]+
                                  route["post_reset"]["scalar_draw_handlers"])
                    if (summary["direct"],
                        summary["native_scalar"]+summary["generic_scalar"]) != (
                        direct_count,scalar_count):
                        raise RuntimeError("M75 bounded real Host route disagrees "
                                           "with independent M73 actual Draw path")
                print("M75_ACTUAL_HOST_EXECUTED_DRAW_SESSION mode="+mode+
                      " direct="+str(summary["direct"])+
                      " native_scalar="+str(summary["native_scalar"])+
                      " generic_scalar="+str(summary["generic_scalar"])+
                      " resets="+str(summary["reset_count"])+
                      " uid_anomalies="+str(summary["duplicate_uid_count"]),
                      flush=True)
                if args.m78_conf_profiles:
                    raw_profiles=re.findall(r"M78_PROFILE_SESSION (\{[^\r\n]+\})",
                                            host_text)
                    if len(raw_profiles)!=1:
                        raise RuntimeError("M78 real x64 Host missing one config profile receipt")
                    actual=json.loads(raw_profiles[0])
                    expected={"config_profile":profile,
                              "requested_from_bridge_conf":True,
                              "invalid_config":False,
                              "c51_direct":native_draw_route,
                              "c63_upload_v5":True,
                              "m74_texture_v4":m74_v4,
                              "m75_summary":True}
                    if (actual.get("schema")!="ldb.m78.conf-profile.v1"
                        or actual.get("session_id")!=summary["session_id"]
                        or actual.get("host_pid")!=summary["host_pid"]
                        or actual.get("device_id")!=summary["device_id"]
                        or any(actual.get(k)!=v for k,v in expected.items())):
                        raise RuntimeError("M78 A/B/C Host config receipt or M75 identity contradictory")
                    row["m78_profile"]=actual
                    print("M78_REAL_CONFIG_X86_CLIENT_X64_HOST_PROFILE_PASS "+
                          profile,flush=True)
            m74_pre=host_text.count(
                "M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
            m74_post=host_text.count(
                "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED")
            row["m74_texture_v4"]={
                "enabled":m74_v4,"pre_reset_batches":m74_pre,
                "post_reset_batches":m74_post,
                "native_route_excludes_host_scalar_draw":
                    bool(m74_v4 and args.with_m73)}
            if m80_shader:
                if ("M78_CONFIG_SELECTED profile=C" not in host_text or
                    "M81_SHADER_CONFIG_SESSION source=bridge.conf enabled=1 invalid=0"
                      not in host_text):
                    raise RuntimeError("M81 genuine Host missing C+v5 config proof over env=0")
                if (m74_pre,m74_post)!=(0,0):
                    raise RuntimeError("M80 v5 misattributed as v4")
                match=re.search(
                    r"M80_V5_SESSION batches=(\d+) constant_records=(\d+) direct_draws=(\d+)",
                    host_text)
                if not match or int(match.group(2))!=16 or int(match.group(3))!=8:
                    raise RuntimeError("M80 genuine x86 F constants->Host v5 eight Draws not proven")
                row["m80_live_v5"]={
                    "native_batches":int(match.group(1)),
                    "constant_records":int(match.group(2)),
                    "actual_dxvk_v5_draws":int(match.group(3))}
                print("M80_ACTUAL_CLIENT_HOST_DXVK_SHADER_V5_RESET_PASS",row["m80_live_v5"],flush=True)
                print("M81_REAL_X86_CLIENT_X64_HOST_SHADER_V5_FROM_BRIDGECONF_OVER_ENV_ZERO_PASS",
                      flush=True)
            elif m74_v4:
                if (m74_pre,m74_post)!=(4,4):
                    raise RuntimeError("M74 v4 missing four real Host nonnull "
                                       "texture+Draw receipts per Reset half")
            elif m74_pre or m74_post:
                raise RuntimeError("M74 DXVK v4 texture route ran without opt-in")
            row["direct_pre_reset"]=DIRECT in host_text
            row["direct_post_reset"]=POST_RESET in host_text
            print("C64_VERIFIED_REAL_X64_HOST mode="+mode+
                  " pre="+str(row["direct_pre_reset"])+
                  " post="+str(row["direct_post_reset"]),flush=True)
            if row["direct_pre_reset"]!=enabled or row["direct_post_reset"]!=enabled:
                raise RuntimeError(
                    f"C64 real Host v5 multi-Unlock receipt mismatch mode={mode} "
                    f"pre={row['direct_pre_reset']} post={row['direct_post_reset']}")
            # Strict actual x64 Host receipts: C63 must submit all 152
            # original Unlocks in exactly eight batches of 19; only C66
            # may reduce actual DXVK buffer writes to 16 (2 per cycle).
            summary = re.search(
                r"C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=(\d+) "
                r"updates=(\d+) bytes=(\d+) multi=(\d+) "
                r"singleton=(\d+) max_batch=(\d+)", host_text)
            if enabled:
                if not summary:
                    raise RuntimeError("C66 no actual x64 Host v5 batch summary")
                host_total_match=re.search(
                    r"C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=\d+ "
                    r"updates=\d+ bytes=\d+ multi=\d+ singleton=\d+ "
                    r"max_batch=\d+ native_submit_ms=([0-9.]+)",host_text)
                if not host_total_match:
                    raise RuntimeError("C69 Host total batch CPU timing absent")
                row["host_batch_total_ms"]=float(host_total_match.group(1))
                if row["host_batch_total_ms"]<0:
                    raise RuntimeError("C69 Host total batch CPU timing negative")
                batch_stats=tuple(map(int,summary.groups()))
                if args.diagnostic_scheduling:
                    if (batch_stats[1:3] != (152,736) or
                        not (8<=batch_stats[0]<=24) or
                        batch_stats[3]<4 or batch_stats[5]<2):
                        raise RuntimeError("C66 unexpected Host update loss or "
                            "insufficient actual multi-Unlock batches")
                elif batch_stats != (8,152,736,8,0,19):
                    raise RuntimeError("C66 strict 152-in-8 batches missing")
                row["c63_summary"]=list(batch_stats)
            elif summary:
                raise RuntimeError("C66 ordinary Host accidentally used C63")
            c66_pre="C66_REAL_HOST_PRE_RESET_19_TO_2_V5_PASS" in host_text
            c66_post="C66_REAL_HOST_POST_RESET_19_TO_2_V5_PASS" in host_text
            row["c66_pre"]=c66_pre
            row["c66_post"]=c66_post
            merged_stats=re.search(
                r"C66_REAL_HOST_MERGED_UPLOAD_SUMMARY original_writes=(\d+) "
                r"actual_writes=(\d+) merged_batches=(\d+) fallback_batches=(\d+)",
                host_text)
            if merged:
                if not(c66_pre and c66_post and merged_stats):
                    raise RuntimeError("C66 real Host 19-to-2 receipts are "
                        "missing before or after Reset")
                merge_counts=tuple(map(int,merged_stats.groups()))
                if args.diagnostic_scheduling:
                    if (merge_counts[0]!=152 or
                        not(16<=merge_counts[1]<=36) or
                        merge_counts[2]<4 or
                        merge_counts[3]>12):
                        raise RuntimeError("C66 scheduler-sensitive merge "
                            "did not substantially reduce actual DXVK writes")
                elif merge_counts!=(152,16,8,0):
                    raise RuntimeError("C66 strict 152-to-16 DXVK writes missing")
                row["c66_summary"]=list(merge_counts)
            elif c66_pre or c66_post or merged_stats:
                raise RuntimeError("C66 optimization used without explicit opt-in")
            # C67: separate the CPU coalescer cost from synchronous DXVK
            # submit time. The physical write count alone is NOT a speedup.
            # Persist exact host-side counters without inventing missing
            # measurements or imposing a synthetic FPS claim.
            if merged:
                diagnostic = re.search(
                    r"C66_REAL_HOST_MERGED_UPLOAD_SUMMARY original_writes=(\d+) "
                    r"actual_writes=(\d+) merged_batches=(\d+) "
                    r"fallback_batches=(\d+) original_bytes=(\d+) "
                    r"actual_bytes=(\d+) merge_cpu_ms=([0-9.]+) "
                    r"dxvk_submit_ms=([0-9.]+)", host_text)
                if not diagnostic:
                    raise RuntimeError("C67 missing Host split CPU/DXVK timing and byte counters")
                values = diagnostic.groups()
                metrics = {
                    "original_writes": int(values[0]),
                    "actual_writes": int(values[1]),
                    "merged_batches": int(values[2]),
                    "fallback_batches": int(values[3]),
                    "original_bytes": int(values[4]),
                    "actual_bytes": int(values[5]),
                    "merge_cpu_ms": float(values[6]),
                    "dxvk_submit_ms": float(values[7]),
                }
                if (tuple(metrics[k] for k in
                          ("original_writes","actual_writes",
                           "merged_batches","fallback_batches")) !=
                        merge_counts):
                    raise RuntimeError("C67 Host merge counters disagree")
                if (metrics["original_bytes"] != 736 or
                        metrics["actual_bytes"] <= 0 or
                        metrics["merge_cpu_ms"] < 0 or
                        metrics["dxvk_submit_ms"] < 0):
                    raise RuntimeError("C67 invalid Host byte/time measurement")
                metrics["total_measured_ms"] = round(
                    metrics["merge_cpu_ms"] + metrics["dxvk_submit_ms"], 6)
                metrics["write_reduction_pct"] = round(
                    100.0 * (1.0 - metrics["actual_writes"] /
                             metrics["original_writes"]), 3)
                metrics["byte_expansion_ratio"] = round(
                    metrics["actual_bytes"] / metrics["original_bytes"], 6)
                row["c67_host_performance"] = metrics
                print("C67_REAL_HOST_COST_SPLIT " +
                      json.dumps(metrics, sort_keys=True), flush=True)
            c68_pre="C68_REAL_HOST_PRE_RESET_INPLACE_V5_PASS" in host_text
            c68_post="C68_REAL_HOST_POST_RESET_INPLACE_V5_PASS" in host_text
            c68_summary=re.search(
                r"C68_REAL_HOST_INPLACE_UPLOAD_SUMMARY accepted_batches=(\d+) "
                r"rejected_batches=(\d+)",host_text)
            if inplace:
                if not (c68_pre and c68_post and c68_summary):
                    raise RuntimeError("C68 no real Host in-place pre/post Reset receipts")
                accepted,rejected=map(int,c68_summary.groups())
                if args.diagnostic_scheduling:
                    if accepted<4 or rejected>12:
                        raise RuntimeError("C68 scheduler-sensitive in-place merge underused")
                elif (accepted,rejected)!=(8,0):
                    raise RuntimeError("C68 strict 8 full 19-to-2 in-place batches missing")
                row["c68_summary"]=[accepted,rejected]
            elif c68_pre or c68_post or c68_summary:
                raise RuntimeError("C68 in-place coalescer ran in an unrequested Host mode")
            row["frames"]=frames
            row["success"]=True
        except (OSError,RuntimeError,subprocess.TimeoutExpired) as e:
            row["error"]=str(e)
            print("C64_REAL_BRIDGE_LIFECYCLE_FAIL",mode,str(e),flush=True)
        finally:
            receipts.append(row)
            (out/"c66-results.json").write_text(json.dumps(receipts,indent=2)+"\n",encoding="utf-8")
        if not row["success"]:
            raise RuntimeError("C64 real Bridge lifecycle failed "+mode)
    # Keep receipt slots stable even when C70 deliberately reverses execution
    # order: existing pixel and C67/C69 comparisons use canonical mode indices.
    receipts.sort(key=lambda entry:modes.index(entry["mode"]))
    (out/"c66-results.json").write_text(
        json.dumps(receipts,indent=2)+"\n",encoding="utf-8")
    if args.m78_conf_profiles:
        if len(receipts)!=3 or {r["m78_profile"]["config_profile"] for r in receipts}!={"A","B","C"}:
            raise RuntimeError("M78 lacks one actual Host session per profile")
        print("M78_ACTUAL_X86_X64_AB_C_CONFIG_OVERRIDE_PIXEL_RESET_UID_PASS",flush=True)
        return
    # Treat C67 as an accounting gate, not an FPS gate. Distinguish
    # physical DXVK writes and bytes from CPU preparation time.
    performance = receipts[2].get("c67_host_performance")
    inplace_performance=(receipts[3].get("c67_host_performance")
                        if args.with_c68 else None)
    if not performance:
        raise RuntimeError("C67 real merged Host performance receipt missing")
    # C69: the C63 Host's QPC surrounds the entire flush, including
    # resource resolution, coalescer, v5 submit, acknowledgement and release.
    # Unlike C67's narrow CPU + DXVK measurements this is a comparable
    # end-to-end Host-side batch cost across all enabled modes.
    host_timing={}
    for receipt in receipts:
        if receipt["mode"]=="ordinary-host":
            continue
        mode=receipt["mode"]
        total=receipt.get("host_batch_total_ms")
        if total is None:
            raise RuntimeError("C69 missing full Host batch time: "+mode)
        host_timing[mode]={
            "host_flush_total_ms":total,
            "original_unlocks":receipt["c63_summary"][1],
            "host_batches":receipt["c63_summary"][0],
            "per_original_unlock_us":round(total*1000.0/152,6)
        }
    baseline_ms=host_timing["upload-v5"]["host_flush_total_ms"]
    if baseline_ms>0:
        for x in host_timing.values():
            x["relative_to_c63"]=round(x["host_flush_total_ms"]/baseline_ms,6)
    print("C69_REAL_HOST_COMPLETE_FLUSH_THREE_MODE_COST " +
          json.dumps(host_timing,sort_keys=True),flush=True)
    (out/"c67-performance.json").write_text(json.dumps({
        "workload": "synthetic 8x19 dynamic VB/IB Unlock + Reset",
        "host": performance,
        "host_c68": inplace_performance,
        "complete_host_flush_comparison": host_timing,
        "scheduling_diagnostic": args.diagnostic_scheduling,
        "execution_order": list(execution_order),
        "valid_full_frame_parity": False,
        "fps_claim": False,
    }, indent=2)+"\n",encoding="utf-8")
    baseline=receipts[0]["frames"]
    # A tinted texture intentionally changes the image. Compare the two
    # textured modes AGAINST EACH OTHER and demand a positive texture effect
    # against the original five untextured modes.
    textured_baseline=(next(x["frames"] for x in receipts
                           if x["mode"]=="texture-scalar-upload-v5")
                       if args.with_m74 else None)
    if textured_baseline:
        if any(baseline[n]==textured_baseline[n] for n in range(8)):
            raise RuntimeError("M74 tinted texture failed to change one of "
                               "the eight full-frame raster hashes")
    shader_baseline=(next(x["frames"] for x in receipts
                          if x["mode"]=="shader-scalar-upload-v5")
                     if args.with_m80 else None)
    if shader_baseline:
        # Proof against the original fixed-function M74 scene: the nonnull
        # Shader and its float4 c2 tint MUST change every colored frame.
        if any(shader_baseline[n]==textured_baseline[n] for n in range(8)):
            raise RuntimeError("M80 programmable texture sampling and c2 tint "
                               "did not affect the actual rendered pixels")
    for receipt in receipts[1:]:
        reference=(shader_baseline
                   if receipt["mode"]=="shader-v5-upload-v5"
                   else textured_baseline if receipt["mode"].startswith("texture-")
                   else baseline if receipt["mode"]!="shader-scalar-upload-v5"
                   else shader_baseline)
        unequal=[n for n in range(8) if reference[n]!=receipt["frames"][n]]
        if unequal:
            (out/"c66-hash-mismatch.json").write_text(
                json.dumps({"mode":receipt["mode"],"frames":{str(n):[
                    reference[n],receipt["frames"][n]] for n in unequal}},indent=2)+"\n",
                encoding="utf-8")
            raise RuntimeError("C66 full-pixel mismatches: "+str(unequal))
    if shader_baseline:
        print("M80_REAL_X86_X64_DXVK_NONNULL_PIXEL_SHADER_C2_FLOAT4_AND_TEXTURE_RESET_FULL_PIXEL_PARITY_PASS",
              flush=True)
    for n in range(8):
        print(f"C66_FULL_FRAME_HASH_PARITY_PASS cycle={n} "
              f"hash={baseline[n]['hash']} colored={baseline[n]['colored']}",flush=True)
    # Only after full-frame parity succeeded may the diagnostic artifact
    # claim semantic parity across the three real process modes.
    (out/"c67-performance.json").write_text(json.dumps({
        "workload": "synthetic 8x19 dynamic VB/IB Unlock + Reset",
        "host": performance,
        "host_c68": inplace_performance,
        "complete_host_flush_comparison": host_timing,
        "scheduling_diagnostic": args.diagnostic_scheduling,
        "execution_order": list(execution_order),
        "valid_full_frame_parity": True,
        "fps_claim": False,
    }, indent=2)+"\n", encoding="utf-8")
    print("C67_REAL_HOST_COST_ACCOUNTING_AND_PIXEL_PARITY_PASS",flush=True)
    if args.with_c68:
        print("C68_REAL_BRIDGE_INPLACE_19_TO_2_RESET_PIXEL_PARITY_PASS",flush=True)
    if args.with_m71:
        print("M71_ACTUAL_X86_X64_HOST_DXVK_V3_DRAW_AND_V5_UPLOAD_RESET_PIXEL_PARITY_PASS",
              flush=True)
    if args.with_m73:
        print("M73_ACTUAL_X86_X64_HOST_EXCLUSIVE_DRAW_ROUTING_RESET_PASS",
              flush=True)
    if args.with_m74:
        print("M74_ACTUAL_X86_X64_HOST_V4_TEXTURE_DRAW_AND_V5_UPLOAD_"
              "RESET_FULL_FRAME_PIXEL_PARITY_PASS",flush=True)
    if args.with_m75:
        print("M75_ACTUAL_X86_X64_HOST_BOUNDED_SINGLE_SESSION_DRAW_ROUTE_RESET_PASS",
              flush=True)
    if args.diagnostic_scheduling:
        print("C66_REAL_BRIDGE_SCHEDULER_TOLERANT_UPLOAD_RESET_PARITY_PASS "
              "original="+str(receipts[2]["c66_summary"][0])+
              " actual="+str(receipts[2]["c66_summary"][1]),flush=True)
    else:
        print("C66_REAL_BRIDGE_152_TO_16_DYNAMIC_VB_IB_UPLOAD_RESET_PARITY_PASS",
              flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C60 real paired x86 Bridge Client->x64 Host->modified DXVK.
Fails if post-Reset Draw uses only the old Host replay fallback.
Full-pixel hash parity is compared across two independent program roots.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

PIXEL = re.compile(
    r"C60_REAL_BRIDGE_TEXTURE_PIXEL_PASS cycle=(\d+) indexed=([01]) "
    r"colored=(\d+) red=(\d+) blue=(\d+) hash=([0-9a-f]{16})")
DIRECT = "C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS"
POST_RESET = "C55_REAL_HOST_POST_RESET_DXVK_RESOURCE_DRAW_BYPASS_PASS"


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
    args = ap.parse_args()
    files = {key: getattr(args,key).resolve() for key in
             ("client", "bridge", "host", "dxvk", "config")}
    if not all(p.is_file() for p in files.values()):
        raise RuntimeError("C60 requires exact built paired Bridge and customized DXVK")
    # Fail before process launch if the Bridge would silently ignore this
    # executable and allow Windows' ordinary system d3d9.dll instead.
    configured = re.findall(
        r"(?m)^\s*client\.targetProcess\s*=\s*(\S+)\s*$",
        files["config"].read_text(encoding="utf-8"))
    if configured != ["c60_game_client32.exe"]:
        raise RuntimeError(
            "C60 targetProcess mismatch: expected c60_game_client32.exe, "
            f"actual={configured}; refusing an unbridged false-positive")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    receipts = []
    for enabled in (False, True):
        mode = "direct-v3" if enabled else "ordinary-host"
        root = out / mode / "game"
        binpath = root / "bin"
        hostpath = binpath / ".l4d2bridge"
        hostpath.mkdir(parents=True, exist_ok=True)
        client = binpath / "c60_game_client32.exe"
        dll = binpath / "dxvk_d3d9.dll"
        for source, dest in (
            (files["client"],client), (files["bridge"],dll),
            (files["host"],hostpath/"L4D2Bridge64.exe"),
            (files["dxvk"],hostpath/"d3d9vk_x64.dll"),
            (files["config"],hostpath/"bridge.conf"),
        ):
            shutil.copy2(source,dest)
        env = dict(os.environ,
                   LDB_C51_DXVK_RESOURCES="1" if enabled else "0",
                   LDB_C54_HOST_PROOF="1",LDB_C55_HOST_RESET_PROOF="1")
        row = {"mode":mode,"success":False}
        try:
            proc = subprocess.run([str(client),str(dll)],cwd=binpath,env=env,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                  text=True,timeout=90,check=False)
            row.update(exit=proc.returncode,client_log=proc.stdout)
            print("C60_MODE",mode,"exit",proc.returncode,flush=True)
            print(proc.stdout,flush=True)
            if proc.returncode:
                raise RuntimeError("actual Bridge Client x86 process failed")
            matches = PIXEL.findall(proc.stdout)
            if len(matches)!=8:
                raise RuntimeError("C60 requires all 8 textured Bridge readbacks")
            frames={}
            for idx, indexed, color, red, blue, pixels_hash in matches:
                number=int(idx)
                if number in frames or int(indexed)!=(number&1):
                    raise RuntimeError("C60 duplicate/misaligned cycle")
                if not(500<int(color)<(128*128)//2 and int(red)>150 and int(blue)>150):
                    raise RuntimeError("C60 raster shape mismatch")
                frames[number]={"colored":int(color),"red":int(red),"blue":int(blue),"hash":pixels_hash}
            if set(frames)!=set(range(8)):
                raise RuntimeError("C60 missing D3D9 Reset lifecycle frames")
            if "C60_REAL_BRIDGE_TEXTURE_RESET_BARRIER_PASS" not in proc.stdout:
                raise RuntimeError("C60 actual Client/Host Reset did not return")
            if "C60_REAL_BRIDGE_TEXTURE_CREATE_UPDATE_BIND_RELEASE_RESET_PASS" not in proc.stdout:
                raise RuntimeError("C60 real Bridge lifecycle did not finish")
            logs=logs_under(root)
            row["observed_logs"]=list(logs)
            host_logs={name:content for name,content in logs.items()
                       if name.lower().replace("\\","/").endswith("/bridge-host-x64.log")}
            session_logs={name:content for name,content in logs.items()
                          if name.lower().replace("\\","/").endswith("/session-info.txt")}
            row["host_log_paths"]=list(host_logs)
            row["host_session_paths"]=list(session_logs)
            if len(host_logs)!=1:
                raise RuntimeError(f"C60 expected exactly ONE actual x64 Host log; got {list(host_logs)}")
            if len(session_logs)!=1 or not any(
                "role=host-x64 " in value and "bits=64" in value
                for value in session_logs.values()):
                raise RuntimeError("C60 no actual x64 Host startup/PID entry in session-info.txt")
            host_text=next(iter(host_logs.values()))
            if ("Non-RTX standard d3d9vk_x64.dll loaded" not in host_text or
                "L4D2 backend:" not in host_text):
                raise RuntimeError("C60 actual x64 Host did not load custom DXVK backend")
            # C60 reuses C54/C55 receipts proving only the VB/IB and
            # Draw prefix traversed v3. SetTexture is still scalar Host.
            row["texture_binding_direct"]=False
            row["direct_pre_reset"]=DIRECT in host_text
            row["direct_post_reset"]=POST_RESET in host_text
            print("C60_VERIFIED_REAL_X64_HOST mode="+mode+
                  " pre="+str(row["direct_pre_reset"])+
                  " post="+str(row["direct_post_reset"]),flush=True)
            if row["direct_pre_reset"]!=enabled or row["direct_post_reset"]!=enabled:
                raise RuntimeError(
                    f"C60 real Host v3 receipt mismatch mode={mode} "
                    f"pre={row['direct_pre_reset']} post={row['direct_post_reset']}")
            row["frames"]=frames
            row["success"]=True
        except (OSError,RuntimeError,subprocess.TimeoutExpired) as e:
            row["error"]=str(e)
            print("C60_REAL_BRIDGE_LIFECYCLE_FAIL",mode,str(e),flush=True)
        finally:
            receipts.append(row)
            (out/"c60-results.json").write_text(json.dumps(receipts,indent=2)+"\n",encoding="utf-8")
        if not row["success"]:
            raise RuntimeError("C60 real Bridge lifecycle failed "+mode)
    fallback=receipts[0]["frames"]
    direct=receipts[1]["frames"]
    unequal=[n for n in range(8) if fallback[n]!=direct[n]]
    if unequal:
        (out/"c60-hash-mismatch.json").write_text(
            json.dumps({str(n):[fallback[n],direct[n]] for n in unequal},indent=2)+"\n",
            encoding="utf-8")
        raise RuntimeError("C60 full-pixel hash mismatches: "+str(unequal))
    for n in range(8):
        print(f"C60_FULL_FRAME_HASH_PARITY_PASS cycle={n} "
              f"hash={fallback[n]['hash']} colored={fallback[n]['colored']}",flush=True)
    print("C60_REAL_BRIDGE_TEXTURE_LIFETIME_RESET_DRAW_PARITY_PASS",flush=True)


if __name__ == "__main__":
    main()

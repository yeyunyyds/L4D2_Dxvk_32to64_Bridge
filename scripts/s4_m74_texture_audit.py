#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 independent seven-mode genuine M74 x86/x64 custom-DXVK texture archive audit.

This audit does not rerun DXVK, claim runtime performance, or verify a
shader/constant path outside the exact original M74 C64 test coverage.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

MODES=("ordinary-host","upload-v5","merged-v5","inplace-v5",
       "direct-draw-upload-v5","texture-scalar-upload-v5",
       "texture-v4-upload-v5")
ROOT="c66-process-evidence/"
PIXELS=re.compile(r"C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=(\d+) "
                  r"indexed=(\d+) uploads=(\d+) colored=(\d+) hash=([0-9a-f]{16})")
PROC=re.compile(r"event=process-start[^\r\n]*role=(client|host-x64) "
                r"pid=(\d+) bits=(32|64) build=([^\s]+)")
SCALAR=re.compile(r"\bM73_SCALAR_ROUTE_(PRE|POST)_RESET_"
                  r"(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b")
DIRECT=re.compile(r"\bM73_DIRECT_ROUTE_(PRE|POST)_RESET_RESOURCE_DRAW_ACCEPTED\b")
V4_PRE="M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
V4_POST="M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
V3_PRE="M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED"
V3_POST="M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED"


class InvalidM74(ValueError):
    pass


def check(condition,message):
    if not condition:
        raise InvalidM74(message)


def unique(z,prefix,suffix):
    names=[x for x in z.namelist() if x.startswith(prefix) and x.endswith(suffix)]
    check(len(names)==1,"missing or ambiguous genuine M74 original log "+prefix+suffix)
    return names[0]


def run(artifact):
    artifact=Path(artifact)
    check(artifact.is_file() and artifact.stat().st_size<100_000_000,
          "missing original M74 seven-mode x86/x64 artifact ZIP")
    with zipfile.ZipFile(artifact) as z:
        names=z.namelist()
        check(len(names)<200 and len(names)==len(set(names)) and
              all(not x.startswith("/") and ".." not in Path(x).parts
                  for x in names), "original ZIP path ambiguity")
        values=json.loads(z.read(ROOT+"c66-results.json"))
        check(isinstance(values,list) and
              tuple(x.get("mode") for x in values)==MODES,
              "original real seven-mode run set wrong")
        detail=[]
        builds=set()
        host_pids=set()
        sessions=set()
        baseline=None
        texture=None
        for mode,row in zip(MODES,values):
            check(row.get("exit")==0 and row.get("success") is True,
                  "real process did not complete: "+mode)
            start=ROOT+mode+"/game/bin/L4D2BridgeLogs/"
            hn=unique(z,start,"/bridge-host-x64.log")
            cn=unique(z,start,"/bridge-client.log")
            sn=unique(z,start,"/session-info.txt")
            guid=hn.split("/")[5]
            check(cn.split("/")[5]==guid and sn.split("/")[5]==guid,
                  "genuine Host/Client session identity mismatch")
            host=z.read(hn).decode("utf-8","replace")
            client=z.read(cn).decode("utf-8","replace")
            session=z.read(sn).decode("utf-8","replace")
            process=PROC.findall(session)
            check(len(process)==2 and {p[0] for p in process}=={"client","host-x64"},
                  "no real 32/64-bit paired process")
            p={role:{"pid":int(pid),"bits":int(bits),"build":build}
               for role,pid,bits,build in process}
            check(p["client"]["bits"]==32 and p["host-x64"]["bits"]==64
                  and p["client"]["pid"]!=p["host-x64"]["pid"]
                  and p["client"]["build"]==p["host-x64"]["build"],
                  "real x86/x64 matched Bridge identity invalid")
            check("L4D2 backend:" in host and
                  "Non-RTX standard d3d9vk_x64.dll loaded" in host,
                  "genuine Host lacks non-RTX customized DXVK backend")
            builds.add(p["client"]["build"])
            host_pids.add(p["host-x64"]["pid"])
            sessions.add(guid)
            kind="v4" if mode=="texture-v4-upload-v5" else (
                "v3" if mode=="direct-draw-upload-v5" else "scalar")
            scalar={k:0 for k in ("PRE","POST")}
            direct={k:0 for k in ("PRE","POST")}
            for half in SCALAR.findall(host):scalar[half]+=1
            for half in DIRECT.findall(host):direct[half]+=1
            for half in ("PRE","POST"):
                expected_direct=4 if kind in ("v3","v4") else 0
                check(direct[half]==expected_direct and
                      scalar[half]==(0 if expected_direct else 4),
                      "real M73 Direct vs Scalar route mismatch: "+mode+" "+half)
                receipt=row.get("m73_route_audit",{}).get(
                    "pre_reset" if half=="PRE" else "post_reset",{})
                check(receipt.get("direct_v3_resource_draws")==direct[half] and
                      receipt.get("scalar_draw_handlers")==scalar[half],
                      "untrusted C66 M73 route record differs from raw Host log")
            v4=row.get("m74_texture_v4",{})
            check(v4.get("enabled") is (kind=="v4") and
                  v4.get("pre_reset_batches")==host.count(V4_PRE) and
                  v4.get("post_reset_batches")==host.count(V4_POST) and
                  host.count(V4_PRE)==(4 if kind=="v4" else 0) and
                  host.count(V4_POST)==(4 if kind=="v4" else 0),
                  "real M74 v4 texture receipt absent/mislabeled")
            check(v4.get("native_route_excludes_host_scalar_draw") is (kind=="v4"),
                  "M74 v4 verification omitted Host scalar bypass")
            v3=row.get("m71_direct_draw",{})
            check(v3.get("enabled") is (kind=="v3") and
                  v3.get("pre_reset_batches")==host.count(V3_PRE) and
                  v3.get("post_reset_batches")==host.count(V3_POST) and
                  host.count(V3_PRE)==(4 if kind=="v3" else 0) and
                  host.count(V3_POST)==(4 if kind=="v3" else 0),
                  "M74 v4 is being misattributed to v3 or vice versa")
            stdout=row.get("client_log","")
            data=PIXELS.findall(stdout)
            check(len(data)==8 and
                  "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS" in stdout and
                  "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS" in stdout,
                  "real fixture missing 8 pixels/Reset")
            hashes=[]
            for index,(cyc,indexed,unlocks,colors,digest) in enumerate(data):
                check(int(cyc)==index and int(indexed)==index%2 and
                      int(unlocks)==19 and int(colors)==4753 and
                      row.get("frames",{}).get(str(index),{}).get("hash")==digest and
                      row["frames"][str(index)].get("uploads")==19 and
                      row["frames"][str(index)].get("colored")==4753,
                      "real M74 Client source pixel parity missing")
                hashes.append(digest)
            check(len(set(hashes))==8, "stale M74 per-cycle frame hashes")
            if mode.startswith("texture-"):
                if texture is None:texture=hashes
                else:check(hashes==texture,"genuine v4 texture changed scalar pixels")
            elif baseline is None:baseline=hashes
            else:check(hashes==baseline,"nontexture control changed pixels")
            detail.append({"mode":mode,"execution":kind,
                           "direct_draws":sum(direct.values()),
                           "scalar_draws":sum(scalar.values()),
                           "v4_receiver_consumed_draws":host.count(V4_PRE)+host.count(V4_POST),
                           "v3_receiver_consumed_draws":host.count(V3_PRE)+host.count(V3_POST),
                           "pixels":hashes,"session":guid,
                           "client_pid":p["client"]["pid"],"host_pid":p["host-x64"]["pid"],
                           "build":p["client"]["build"],
                           "host_log_sha256":hashlib.sha256(z.read(hn)).hexdigest(),
                           "client_bridge_log_sha256":hashlib.sha256(z.read(cn)).hexdigest(),
                           "session_info_sha256":hashlib.sha256(z.read(sn)).hexdigest()})
        check(len(builds)==1 and len(host_pids)==7 and len(sessions)==7,
              "mixed source-build or reused real Host sessions")
        check(texture and baseline and
              all(x!=y for x,y in zip(texture,baseline)),
              "non-null texture produced no visible per-frame pixel change")
    return {"schema":"ldb.ipc3.s4-m74-real-texture-archive.v1",
            "original_archive_sha256":hashlib.sha256(artifact.read_bytes()).hexdigest(),
            "genuine_modes":7,"real_draws_per_mode":8,
            "texture_scalar_vs_v4_full_pixel_parity":True,
            "nontextured_vs_textured_pixels_different":True,
            "v3_v4_receiver_receipts_not_conflated":True,
            "genuine_reset_before_after":True,
            "actual_game_fps":None,"gameplay_p99_ms":None,
            "performance_admissible":False,
            "performance_limitations":[
                "M73 per-Draw debug route logging enabled",
                "synthetic 8-Draw fixture with non-null texture, not L4D2 flashlight workload",
                "no physically presented L4D2 frame timing or input latency"],
            "mode_evidence":detail}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out-json",type=Path,required=True)
    args=p.parse_args()
    obj=run(args.archive)
    args.out_json.parent.mkdir(parents=True,exist_ok=True)
    args.out_json.write_text(json.dumps(obj,indent=2)+"\n",encoding="utf-8")
    print("S4_M74_SEVEN_REAL_X86_X64_TEXTURE_ROUTE_PIXEL_REAUDIT_PASS",
          "modes="+str(obj["genuine_modes"]))


if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 independent raw x64 Host M75 receipt cross-check for the genuine 5-mode CI.

This is source-backed synthetic *correctness* evidence only. The source CI
enables per-Draw M73 logging, invalidating performance/observer-overhead claims.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

EXPECTED = ("ordinary-host", "upload-v5", "merged-v5", "inplace-v5",
            "direct-draw-upload-v5")
ROOT = "c66-process-evidence/"
M75_LINE = re.compile(r"\bM75_ROUTE_SESSION[ \t]+({[^\r\n]+})")
DRAW_SCALAR = re.compile(r"\bM73_SCALAR_ROUTE_(PRE|POST)_RESET_"
                         r"(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b")
DRAW_DIRECT = re.compile(r"\bM73_DIRECT_ROUTE_(PRE|POST)_RESET_RESOURCE_DRAW_ACCEPTED\b")
PIXELS = re.compile(r"C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=(\d+) "
                    r"indexed=(\d+) uploads=(\d+) colored=(\d+) "
                    r"hash=([0-9a-f]{16})")
PROCS = re.compile(r"event=process-start\b[^\r\n]*\brole=(client|host-x64)\b"
                   r"[^\r\n]*\bpid=(\d+)\b[^\r\n]*\bbits=(32|64)\b"
                   r"[^\r\n]*\bbuild=([^\s]+)")
DIGEST = lambda data: hashlib.sha256(data).hexdigest()


class EvidenceError(ValueError):
    pass


def need(ok, why):
    if not ok:
        raise EvidenceError(why)


def only(z, prefix, suffix):
    names = [name for name in z.namelist()
             if name.startswith(prefix) and name.endswith(suffix)]
    need(len(names) == 1, "missing/ambiguous independent original file "+prefix+suffix)
    return names[0]


def checked_read(z, name):
    need(name in z.namelist(), "missing original archive entry "+name)
    info = z.getinfo(name)
    need(info.file_size <= 20_000_000, "unexpectedly large original log")
    return z.read(name)


def parse_host_summary(raw):
    matches=M75_LINE.findall(raw)
    need(len(matches) == 1, "not one actual Host M75 shutdown receipt")
    try:
        obj=json.loads(matches[0])
    except ValueError as e:
        raise EvidenceError("invalid actual Host M75 receipt") from e
    need(isinstance(obj,dict) and
         obj.get("schema")=="ldb.m75.host-route.v1" and
         obj.get("source")=="bounded_session_summary" and
         obj.get("observer_mode") in ("off","summary"),
         "unrecognized M75 real Host schema or source")
    fields=("direct","native_scalar","generic_scalar","executed_draws",
            "duplicate_uid_count","different_device_draws","reset_count")
    need(all(type(obj.get(k)) is int and obj[k]>=0 for k in fields),
         "incomplete M75 real Host count fields")
    need(obj["executed_draws"]==sum(obj[k] for k in
         ("direct","native_scalar","generic_scalar")),
         "Host route counter sum different from Draw count")
    need(obj["duplicate_uid_count"]==0 and obj["different_device_draws"]==0,
         "Host saw reordered/duplicate UID or multiple devices")
    need(obj.get("reset_overflow") is False and
         obj.get("reset_epochs")==list(range(obj["reset_count"]+1)),
         "incomplete Host Reset epochs")
    need(type(obj.get("host_pid")) is int and obj["host_pid"]>0 and
         isinstance(obj.get("session_id"),str) and obj["session_id"] and
         isinstance(obj.get("device_id"),str) and obj["device_id"] not in ("","0"),
         "Host process/session/device receipt absent")
    if obj["observer_mode"]=="summary":
        need(type(obj.get("first_draw_uid")) is int and
             type(obj.get("last_draw_uid")) is int and
             0<obj["first_draw_uid"]<obj["last_draw_uid"],
             "expanded M75 UID range missing/reordered")
    else:
        need("first_draw_uid" not in obj and "last_draw_uid" not in obj,
             "observer-off unexpectedly emitted expanded UID receipt")
    return obj


def audit_zip(archive):
    archive=Path(archive)
    need(archive.is_file() and archive.stat().st_size<150_000_000,
         "actual original M75 artifact ZIP missing or too large")
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        need(len(names)<200 and len(names)==len(set(names)) and
             all(not n.startswith("/") and ".." not in Path(n).parts
                 for n in names), "unsafe/duplicate ZIP paths")
        rows=json.loads(checked_read(z,ROOT+"c66-results.json"))
        need(isinstance(rows,list) and len(rows)==5 and
             tuple(r.get("mode") for r in rows)==EXPECTED,
             "wrong genuine five-mode M75 test sequence")
        reference=None
        identities=[]
        proof=[]
        for mode,row in zip(EXPECTED,rows):
            need(row.get("exit")==0 and row.get("success") is True,
                 "real Host process failed: "+mode)
            prefix=ROOT+mode+"/game/bin/L4D2BridgeLogs/"
            host_name=only(z,prefix,"/bridge-host-x64.log")
            client_name=only(z,prefix,"/bridge-client.log")
            session_name=only(z,prefix,"/session-info.txt")
            need(len({host_name.split("/")[5],client_name.split("/")[5],
                      session_name.split("/")[5]})==1,
                 "session directory mismatch across Host/Client provenance")
            guid=host_name.split("/")[5]
            host_data=checked_read(z,host_name)
            client_data=checked_read(z,client_name)
            session_data=checked_read(z,session_name)
            host=host_data.decode("utf-8",errors="replace")
            client=client_data.decode("utf-8",errors="replace")
            session=session_data.decode("utf-8",errors="replace")
            summary=parse_host_summary(host)
            need(summary==row.get("m75_host_summary"),
                 "original x64 Host M75 receipt disagrees with CI generated JSON")
            need(summary["session_id"]==guid,
                 "Host session GUID disagrees with original directory")
            processes=PROCS.findall(session)
            need(len(processes)==2 and
                 {x[0] for x in processes}=={"client","host-x64"},
                 "original paired process provenance incomplete")
            proc={role:{"pid":int(pid),"bits":int(bits),"build":build}
                  for role,pid,bits,build in processes}
            need(proc["client"]["bits"]==32 and proc["host-x64"]["bits"]==64
                 and proc["client"]["pid"]!=proc["host-x64"]["pid"] and
                 proc["host-x64"]["pid"]==summary["host_pid"]
                 and proc["client"]["build"]==proc["host-x64"]["build"],
                 "x86→x64 genuine Bridge process/build identity mismatch")
            need("L4D2 backend:" in host and
                 "Non-RTX standard d3d9vk_x64.dll loaded" in host,
                 "x64 Host lacks actual customized DXVK backend proof")
            direct=mode=="direct-draw-upload-v5"
            pre_scalar=post_scalar=pre_direct=post_direct=0
            for phase in DRAW_SCALAR.findall(host):
                if phase=="PRE": pre_scalar+=1
                else: post_scalar+=1
            for phase in DRAW_DIRECT.findall(host):
                if phase=="PRE": pre_direct+=1
                else: post_direct+=1
            expected=(4,4,0,0) if direct else (0,0,4,4)
            observed=(pre_direct,post_direct,pre_scalar,post_scalar)
            need(observed==expected,"original M73 Draw handler entry proof mismatched")
            need((summary["direct"],summary["native_scalar"],
                  summary["generic_scalar"],summary["executed_draws"])==
                 ((8,0,0,8) if direct else (0,8,0,8)),
                 "M75 counted wrong executed Draw route")
            m73=row.get("m73_route_audit",{})
            for phase,idx in (("pre_reset",0),("post_reset",1)):
                expected_direct=pre_direct if idx==0 else post_direct
                expected_scalar=pre_scalar if idx==0 else post_scalar
                need(m73.get(phase,{}).get("direct_v3_resource_draws")==expected_direct and
                     m73.get(phase,{}).get("scalar_draw_handlers")==expected_scalar,
                     "independent Host M73 route disagrees with M75")
            need(summary["reset_count"]==1 and summary["reset_epochs"]==[0,1],
                 "real Host Reset omitted/duplicated")
            if direct:
                need(host.count("M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED")==4
                     and host.count("M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED")==4,
                     "genuine DXVK resource-bound Direct v3 completion absent")
            else:
                need("M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED" not in host
                     and "M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED" not in host,
                     "unexpected Direct v3 receipt in scalar control")
            client_stdout=row.get("client_log","")
            readbacks=PIXELS.findall(client_stdout)
            need(len(readbacks)==8 and
                 client_stdout.count("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_BARRIER_PASS")==1
                 and client_stdout.count("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS")==1,
                 "missing actual x86 fixture reset or full-frame report")
            hashes=[]
            for index,(cycle,indexed,unlocks,colored,h) in enumerate(readbacks):
                need(int(cycle)==index and int(indexed)==index%2 and
                     int(unlocks)==19 and int(colored)==4753 and
                     row.get("frames",{}).get(str(index),{}).get("hash")==h,
                     "fixture pixel/update/source report mismatch")
                hashes.append(h)
            need(len(set(hashes))==8,"stale consecutive readback hashes")
            if reference is None:reference=hashes
            else:need(hashes==reference,"different pixels across actual Host modes")
            identities.append((summary["first_draw_uid"],summary["last_draw_uid"],
                               proc["client"]["build"]))
            proof.append({"mode":mode,"direct":summary["direct"],
                          "native_scalar":summary["native_scalar"],
                          "generic_scalar":summary["generic_scalar"],
                          "reset_epochs":summary["reset_epochs"],
                          "uid_bounds":[summary["first_draw_uid"],summary["last_draw_uid"]],
                          "session":summary["session_id"],
                          "host_pid":summary["host_pid"],
                          "build":proc["host-x64"]["build"],
                          "host_log_sha256":DIGEST(host_data),
                          "client_bridge_log_sha256":DIGEST(client_data),
                          "session_info_sha256":DIGEST(session_data),
                          "full_frame_hashes":hashes})
        need(len(set(identities))==1,
             "five genuine modes emitted different UID sequence bounds or build")
        need(len({r["session"] for r in proof})==5,
             "Host session reused across genuine experiment modes")
        need(len({r["host_pid"] for r in proof})==5,
             "x64 Host PID reused across five launched independent modes")
    return {"schema":"ldb.ipc3.s4-m75-real-host-archive.v1",
            "scope":"synthetic actual x86 Client/x64 Host/custom DXVK correctness",
            "actual_original_archive_sha256":DIGEST(archive.read_bytes()),
            "actual_host_modes":len(proof), "draws_per_mode":8,
            "full_frame_readback_parity":True,
            "m73_debug_route_matches_m75_summary":True,
            "uid_bounds_consistent_across_modes":True,
            "observer_modes_present":["summary"],
            "observer_off_calibration_available":False,
            "actual_game_presented_frame_samples":None,
            "actual_game_p99_gain_percent":None,
            "observer_overhead_percent":None,
            "performance_claim_admissible":False,
            "performance_blockers":[
                "M73 per-Draw proof logging enabled in correctness CI",
                "observer-off versus summary-on paired calibration not present",
                "source Client full-frame stdout only embedded in CI JSON; raw original bridge-client.log separately retained",
                "no real game physically presented frame samples"],
            "modes":proof}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--out-json",type=Path,required=True)
    args=parser.parse_args()
    report=audit_zip(args.archive)
    args.out_json.parent.mkdir(parents=True,exist_ok=True)
    args.out_json.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("S4_M75_ORIGINAL_REAL_HOST_SHUTDOWN_REAUDIT_PASS",
          "modes="+str(report["actual_host_modes"]),
          "each_draws="+str(report["draws_per_mode"]),
          "calibration="+str(report["observer_off_calibration_available"]))


if __name__ == "__main__":
    main()

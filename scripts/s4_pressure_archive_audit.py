#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent audit of original S4 real paired x86/x64/DXVK CI ZIP.

Reads and hashes the original Client/Host/session logs; no simulated log
fallback, game FPS claim, or performance conclusion from verbose M73 traces.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = "s4-pressure-evidence/"
BASE = ("ordinary-host", "upload-v5", "direct-draw-upload-v5")
FRAME = re.compile(
    r"^S4_REAL_FRAME cycle=(\d+) draws=(\d+) colored=(\d+) hash=([0-9a-f]{16}) "
    r"wall_us=(\d+) client_cpu_us=(\d+) create_api_us=(\d+) upload_api_us=(\d+) "
    r"state_api_us=(\d+) draw_api_us=(\d+) readback_api_us=(\d+) "
    r"unlocks=(\d+) payload_bytes=(\d+) shader_mode=null\r?$", re.M)
AGG = re.compile(
    r"C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=(\d+) "
    r"updates=(\d+) bytes=(\d+) multi=(\d+) singleton=(\d+) "
    r"max_batch=(\d+) native_submit_ms=([0-9.]+)")

class AuditError(ValueError):
    pass

def require(ok, why):
    if not ok:
        raise AuditError(why)

def read(z, name):
    data = z.read(name)
    require(len(data) <= 30_000_000, "unbounded source file "+name)
    return data

def sole(names, prefix, suffix):
    matches = [n for n in names if n.startswith(prefix) and n.endswith(suffix)]
    require(len(matches) == 1, "missing/ambiguous real process file "+prefix+suffix)
    return matches[0]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def audit_zip(filename):
    filename = Path(filename)
    require(filename.is_file() and filename.stat().st_size <= 100_000_000,
            "missing or oversized actual CI artifact ZIP")
    with zipfile.ZipFile(filename) as z:
        names = z.namelist()
        require(len(names) < 1000 and len(set(names)) == len(names)
                and all(not x.startswith("/") and ".." not in Path(x).parts
                        for x in names), "ambiguous or unsafe ZIP entry")
        manifest = json.loads(read(z,ROOT+"s4-pressure-evidence.json"))
        require(manifest.get("schema") == "ldb.ipc3.s4-pressure.v1" and
                manifest.get("status") == "correctness_pass" and
                manifest.get("fps_claim") is False, "not real finished S4 CI")
        workload = manifest["workload"]
        cycles,draws = workload["cycles"],workload["draws_per_cycle"]
        require(type(cycles) is int and 2 <= cycles <= 32 and cycles%2==0
                and type(draws) is int and 1 <= draws <= 256,
                "original pressure workload is invalid")
        rounds, modes = manifest["rounds"],manifest["modes"]
        require(type(rounds) is int and 1 <= rounds <= 3 and
                len(modes) in (3,5) and tuple(modes[:3]) == BASE and
                len(manifest["records"]) == rounds*len(modes),
                "incompatible mode/round count")
        all_hashes={}
        rows=[]
        for rec in manifest["records"]:
            mode,number=rec["mode"],rec["round"]
            require(mode in modes and type(number) is int and 1 <= number <= rounds
                    and (number,mode) not in all_hashes, "duplicate/invalid mode")
            prefix=ROOT+"round-"+str(number)+"/"+mode+"/game/"
            client=read(z,prefix+"client-stdout.log")
            host=read(z,sole(names,prefix,"/bridge-host-x64.log"))
            session=read(z,sole(names,prefix,"/session-info.txt"))
            for blob,expected in ((client,rec["client_log_sha256"]),
                                  (host,rec["host_log_sha256"]),
                                  (session,rec["host_session_sha256"])):
                require(sha(blob)==expected, "raw x86/Host/session SHA256 mismatch")
            ctext=client.decode("utf-8",errors="replace")
            htext=host.decode("utf-8",errors="replace")
            require("S4_REAL_BEGIN cycles=%d draws=%d "%(cycles,draws) in ctext and
                    ctext.count("S4_REAL_RESET_PASS")==1 and
                    ctext.count("S4_REAL_COMPLETE")==1, "missing true x86 Reset/complete")
            require("L4D2 backend:" in htext and
                    "Non-RTX standard d3d9vk_x64.dll loaded" in htext and
                    b"role=host-x64 " in session and b"bits=64" in session,
                    "actual modified DXVK or x64 Host not loaded")
            frames=FRAME.findall(ctext)
            require(len(frames)==cycles, "lost actual client readback frame")
            hashes=[]
            for idx,f in enumerate(frames):
                require(int(f[0])==idx and int(f[1])==draws
                        and int(f[2])==4753 and int(f[11])==draws*19
                        and int(f[12])==draws*92,
                        "original Client Draw/Unlock/payload count drift")
                require(rec["frames"][idx]["hash"]==f[3] and
                        rec["frames"][idx]["colored"]==4753,
                        "raw x86 pixels disagree with issued CI manifest")
                hashes.append(f[3])
            require(len(set(hashes))==cycles, "stale per-cycle readbacks")
            all_hashes[number,mode]=hashes
            direct=mode=="direct-draw-upload-v5"
            half=cycles*draws//2
            pre=htext.count("M73_DIRECT_ROUTE_PRE_RESET_RESOURCE_DRAW_ACCEPTED")
            post=htext.count("M73_DIRECT_ROUTE_POST_RESET_RESOURCE_DRAW_ACCEPTED")
            scalar_pre=len(re.findall(
                r"\bM73_SCALAR_ROUTE_PRE_RESET_(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b",
                htext))
            scalar_post=len(re.findall(
                r"\bM73_SCALAR_ROUTE_POST_RESET_(?:DRAW|INDEXED_DRAW|DRAW_UP|INDEXED_DRAW_UP)\b",
                htext))
            ra=rec["host"]["route_audit"]
            require((pre,post,scalar_pre,scalar_post)==(
                ra["direct_accepted_pre_reset"],ra["direct_accepted_post_reset"],
                ra["scalar_draws_pre_reset"],ra["scalar_draws_post_reset"]),
                "actual Host route logs disagree with CI's received route counters")
            require((pre,post,scalar_pre,scalar_post)==(
                (half,half,0,0) if direct else (0,0,half,half)),
                "not genuine direct-vs-scalar exclusive execution")
            require(htext.count("M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED")==
                    (half if direct else 0) and
                    htext.count("M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED")==
                    (half if direct else 0),
                    "actual DXVK v3 Direct Draw consumed count mismatch")
            aggs=AGG.findall(htext)
            batch_count=None
            if mode=="ordinary-host":
                require(not aggs and rec["host"]["host_counters"] is None,
                        "ordinary Host executed v5 unexpectedly")
            else:
                require(len(aggs)==1 and rec["host"]["host_counters"] is not None,
                        "missing genuine Host v5 aggregate")
                batch,uploads,payload,multi,single,_max,_time=aggs[0]
                batch_count=int(batch)
                require(int(uploads)==cycles*draws*19 and
                        int(payload)==cycles*draws*92 and
                        int(multi)+int(single)==batch_count and
                        rec["host"]["host_counters"]["host_batches"]==batch_count,
                        "actual Host upload batches, bytes or unlocks mismatch")
            rows.append({"round":number,"mode":mode,
                "executed_draws":cycles*draws,
                "direct_draws":pre+post,"scalar_draws":scalar_pre+scalar_post,
                "logical_unlocks":cycles*draws*19 if batch_count is not None else None,
                "source_update_bytes":cycles*draws*92 if batch_count is not None else None,
                "host_batches":batch_count,
                "client_log_sha256":sha(client),"host_log_sha256":sha(host),
                "full_frame_hashes":hashes,
                "raw_client_wall_us":[int(f[4]) for f in frames]})
        require(all(value==all_hashes[1,BASE[0]]
                    for value in all_hashes.values()),
                "true cross-mode/round Client pixel parity failed")
        c63=[r for r in rows if r["mode"]=="upload-v5"]
        v3=[r for r in rows if r["mode"]=="direct-draw-upload-v5"]
        batch_mismatch=any(a["host_batches"]!=b["host_batches"]
                           for a,b in zip(c63,v3))
    return {"schema":"ldb.ipc3.s4-pressure-archive-audit.v1",
        "source_artifact_sha256":sha(filename.read_bytes()),
        "verified_real_modes":len(modes),"verified_real_rounds":rounds,
        "verified_draws_per_mode":cycles*draws,
        "verified_v5_unlocks_per_mode":cycles*draws*19,
        "verified_v5_source_bytes_per_mode":cycles*draws*92,
        "full_frame_pixel_parity":True,
        "actual_host_scalar_vs_direct_exclusivity":True,
        "reset_lifetime_pass":True,
        "batch_counts_differ":batch_mismatch,
        "performance_result":"not_admissible_verbose_M73_and_small_sample",
        "observed_game_fps":None,
        "rows":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out-json",type=Path,required=True)
    args=p.parse_args()
    result=audit_zip(args.archive)
    args.out_json.parent.mkdir(parents=True,exist_ok=True)
    args.out_json.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("S4_REAL_HOST_AND_CLIENT_RAW_ZIP_AUDIT_PASS",
          "draws="+str(result["verified_draws_per_mode"]),
          "mismatched_host_batch_counts="+str(result["batch_counts_differ"]))

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M80 strict genuine 9-mode evidence -> unchanged legacy M77 7-mode subset."""
import argparse,hashlib,json
from pathlib import Path
import package_ipc3_m76_field as legacy
CORE=("ordinary-host","upload-v5","merged-v5","inplace-v5",
      "direct-draw-upload-v5","texture-scalar-upload-v5","texture-v4-upload-v5")
EXTRA=("shader-scalar-upload-v5","shader-v5-upload-v5")
def need(ok,msg):
    if not ok:raise ValueError("M80 real-process receipt: "+msg)
def project(rows):
    need(isinstance(rows,list) and len(rows)==9,"nine modes required")
    need(all(isinstance(r,dict) for r in rows) and
         tuple(r.get("mode") for r in rows)==CORE+EXTRA,
         "exact nine-mode identity/order required")
    need(all(r.get("success") is True and r.get("exit")==0 for r in rows),
         "failed real x86 Client/x64 Host session")
    seven=rows[:7]
    need(legacy.validate_evidence(seven)["m74_texture_v4_paired_receiver_verified"],
         "original seven-mode real M74 parity failed")
    need(legacy.validate_m75_host_evidence(seven)["mode_count"]==7,
         "original seven-mode x64 Host route receipts missing")
    ordinary,v5=rows[7:]
    proof=v5.get("m80_live_v5")
    need(isinstance(proof,dict) and proof.get("native_batches")==8 and
         proof.get("constant_records")==16 and proof.get("actual_dxvk_v5_draws")==8,
         "actual v5 receiver must execute 16 constants and eight Draws")
    need(ordinary.get("m80_live_v5") is None,"scalar control unexpectedly used v5")
    for r,direct in ((ordinary,False),(v5,True)):
        mode=r["mode"];host=r.get("m75_host_summary",{})
        need((host.get("direct"),host.get("native_scalar"),
              host.get("generic_scalar"),host.get("executed_draws"),
              host.get("duplicate_uid_count"),host.get("different_device_draws")) ==
             ((8,0,0,8,0,0) if direct else (0,8,0,8,0,0)),
             mode+" actual Host draw/UID route mismatch")
        need(host.get("reset_count")==1 and host.get("reset_epochs")==[0,1] and
             host.get("reset_overflow") is False,mode+" Reset invalid")
        for half in ("pre_reset","post_reset"):
            detail=r.get("m73_route_audit",{}).get(half,{})
            need((detail.get("direct_v3_resource_draws"),
                  detail.get("scalar_draw_handlers")) ==
                 ((4,0) if direct else (0,4)), mode+" "+half+" route mismatch")
        need(r.get("direct_pre_reset") is True and
             r.get("direct_post_reset") is True,mode+" real upload Reset missing")
        v4=r.get("m74_texture_v4",{})
        need(v4.get("pre_reset_batches")==0 and v4.get("post_reset_batches")==0,
             mode+" falsely counted as v4")
    need(ordinary.get("m74_texture_v4",{}).get("enabled") is False and
         v5.get("m74_texture_v4",{}).get("enabled") is True,
         "M80 v5 actual texture resource capability mismatch")
    frames={}
    for r in (rows[5],ordinary,v5):
        seq=r.get("frames",{})
        need(isinstance(seq,dict) and set(seq)=={str(i) for i in range(8)},
             r["mode"]+" missing full-frame readbacks")
        colors=[seq[str(i)] for i in range(8)]
        need(all(x.get("uploads")==19 and x.get("colored")==4753
                 for x in colors),r["mode"]+" changed adversarial raster workload")
        hashes=[x.get("hash") for x in colors]
        need(all(isinstance(h,str) and len(h)==16 for h in hashes) and
             len(set(hashes))==8,r["mode"]+" stale/invalid pixels")
        frames[r["mode"]]=hashes
    need(frames[EXTRA[0]]==frames[EXTRA[1]],
         "nonnull programmable Pixel Shader scalar vs v5 pixels differ")
    need(all(x!=y for x,y in zip(frames[EXTRA[0]],frames[CORE[5]])),
         "programmable shader has no effect versus fixed-function texture")
    return seven,{
        "schema":"ldb.m80.paired-nine-to-seven.v1",
        "full_mode_count":9,"legacy_mode_count":7,
        "m80_executed":proof,"all_8_programmable_frames_match":True,
        "shader_changes_fixed_function_pixels":True,
        "independent_reset_routes_verified":True,
        "gameplay_validated":False,"fps_speedup_claim":False}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--seven-out",type=Path,required=True)
    p.add_argument("--attestation-out",type=Path,required=True)
    a=p.parse_args()
    need(len({a.input.resolve(),a.seven_out.resolve(),a.attestation_out.resolve()})==3,
         "cannot overwrite original evidence")
    raw=a.input.read_bytes()
    seven,receipt=project(json.loads(raw))
    projected=(json.dumps(seven,indent=2)+"\n").encode()
    receipt.update(original_nine_sha256=hashlib.sha256(raw).hexdigest(),
                   projected_seven_sha256=hashlib.sha256(projected).hexdigest())
    a.seven_out.write_bytes(projected)
    a.attestation_out.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("M80_NINE_PAIRED_SESSION_SHADER_V5_AND_LEGACY_SEVEN_PROVEN_PASS",flush=True)
if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 independent provenance-level audit of actual M original Reset evidence."""
import argparse,hashlib,json,re
from pathlib import Path
SCHEMA="ldb.s4.m105.p0-source-evidence-layer-review.v1"
FILES={
 "host_game":"scripts/prepare_m105_original_create_device_runtime.py",
 "host_positive":"tests/ipc-3.0/direct-span/m105_original_real_dxvk_host_one_shot_reset.inl",
 "physical_negative":"tests/ipc-3.0/direct-span/test_m105_original_reset_frozen_physical.cpp",
}
def stage(source):
    game,positive=source["host_game"],source["host_positive"]
    gate=bool(re.search(r"const bool m105ResetPositiveGateEnabled\s*=\s*false\s*;",game))
    authentic=("receiveOriginalResetDrain(" in game and
               "m105StopObserved" in game and "m105LoansReturned" in game)
    host_real=("verifyM105HostS3OneShotWithTestSuppliedStop" in positive and
               "host.receiveOriginalResetDrain(" in positive and
               "S3_LIVE_VB_ONE_SHOT_RETIRE_ACK_PASS" in positive)
    test_supplied=("TEST-SUPPLIED" in positive and
       "source_stop_physically_proven=0" in positive and
       "pool_physically_proven=0" in positive)
    not_backend=("backend_reset_executed=0" in positive and
                 "real_game_pixels=0" in positive)
    # The physical original negative may exist under several filenames;
    # its path is inspected separately, never inferred from Host positive.
    return {"schema":SCHEMA,"source_still_default_denies_reset":gate,
      "original_host_stop_pool_callsite_present":authentic,
      "real_dxvk_host_s3_positive_subsystem_source_present":host_real,
      "host_subsystem_stop_pool_are_test_supplied":test_supplied,
      "host_subsystem_did_not_execute_backend_reset_or_pixels":not_backend,
      "host_subsystem_positive_is_physical_client_host_e2e":False,
      "backend_reset_game_verified":False,"visible_game_pixels_verified":False,
      "m106_authorized":False,
      "stage":("SOURCE_LOCKED_DEFAULT_DENY_POSITIVE_SUBSYSTEM_ONLY"
         if all((gate,authentic,host_real,test_supplied,not_backend))
         else "SOURCE_DRIFT_REVIEW_REQUIRED")}
def audit(root,commit):
    if not re.fullmatch(r"[0-9a-f]{40}",commit):
        raise ValueError("exact M commit pin required")
    actual={}
    for name,path in FILES.items():
        p=root/path
        if name=="physical_negative" and not p.exists():
            continue
        actual[name]=p.read_text(encoding="utf8")
    result=stage(actual)
    result["m_commit"]=commit
    result["sha256"]={k:hashlib.sha256(v.encode()).hexdigest()
                      for k,v in actual.items()}
    result["physical_negative_source_present"]=bool(
        actual.get("physical_negative"))
    return result
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--m-checkout",required=True,type=Path)
    ap.add_argument("--m-commit",required=True)
    ap.add_argument("--out",required=True,type=Path)
    a=ap.parse_args()
    try:out=audit(a.m_checkout,a.m_commit);code=0
    except (OSError,ValueError,KeyError) as exc:
        out={"schema":SCHEMA,"stage":"FAIL_CLOSED","reason":str(exc),
             "m106_authorized":False};code=2
    a.out.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(out["stage"])
    return code
if __name__=="__main__":raise SystemExit(main())

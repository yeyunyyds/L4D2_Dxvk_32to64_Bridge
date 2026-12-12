#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M78 independent genuine Host session profile vs observed M75 Draw routes.

Requires original real Host logs, not CLI requested A/B/C or guessed FPS.
A successful A/B/C config receipt means route selection succeeded; actual
Direct execution additionally requires observed M75.direct>0.
"""
import argparse
import json
import re
from pathlib import Path
from m75_host_attest import parse_raw_log

PATTERN=re.compile(r"\bM78_PROFILE_SESSION[ \t]+({[^\r\n]+})")
MODES={"A":(False,False),"B":(True,False),"C":(True,True)}

def require(ok,why):
    if not ok:raise ValueError("M78 Host config/route attestation: "+why)

def inspect(raw,expected=None):
    m75=parse_raw_log(raw)
    receipts=PATTERN.findall(raw)
    require(len(receipts)==1,"exactly one genuine M78_PROFILE_SESSION required")
    try: profile=json.loads(receipts[0])
    except json.JSONDecodeError as error:raise ValueError("M78 profile malformed JSON") from error
    require(isinstance(profile,dict) and
            profile.get("schema")=="ldb.m78.conf-profile.v1",
            "not a source-backed M78 profile receipt")
    configured=profile.get("config_profile")
    require(configured in MODES and
            profile.get("requested_from_bridge_conf") is True and
            profile.get("invalid_config") is False,
            "not explicit valid bridge.conf A/B/C profile")
    if expected is not None:
        require(configured==expected,"actual mode differs from claimed experiment mode")
    require(profile.get("session_id")==m75["session_id"] and
            profile.get("host_pid")==m75["host_pid"] and
            profile.get("device_id")==m75["device_id"],
            "Host/M75 and M78 profile are not same process/device/session")
    direct,texture=MODES[configured]
    require(profile.get("c51_direct") is direct and
            profile.get("c63_upload_v5") is True and
            profile.get("m74_texture_v4") is texture and
            profile.get("m75_summary") is True,
            "actual Host selected inconsistent route/upload/observer flags")
    require(m75.get("observer_mode")=="summary","M75 Host summary was not enabled")
    require(m75.get("duplicate_uid_count")==0 and
            m75.get("different_device_draws")==0 and
            m75.get("reset_overflow") is False,
            "invalid duplicate UID, multiple devices or Reset epochs")
    executed=m75["executed_draws"]
    observed=m75["direct"]+m75["native_scalar"]+m75["generic_scalar"]
    require(executed==observed and executed>0,
            "no real executed Draw, or actual Host path counts do not sum")
    if configured=="A":
        require(m75["direct"]==0,"A scalar requested but DXVK Direct actually executed")
    direct_observed=bool(m75["direct"])
    return {
        "schema":"ldb.m78.conf-vs-executed-host.v1",
        "profile":configured,
        "same_actual_session_id":m75["session_id"],
        "host_pid":m75["host_pid"],
        "device_id":m75["device_id"],
        "x86_client_mode_independently_attested":False,
        "x64_host_mode_config_attested":True,
        "m75_actual_executed_draws":executed,
        "m75_actual_direct":m75["direct"],
        "m75_actual_native_scalar":m75["native_scalar"],
        "m75_actual_generic_scalar":m75["generic_scalar"],
        "m75_direct_route_observed":direct_observed,
        "direct_mode_confirmed_with_actual_executed_draws":
            direct and direct_observed,
        "selected_direct_but_no_eligible_draw_observed":direct and not direct_observed,
        "s2_fr3_client_source_measured":False,
        "s3_dxvk_stage_cost_measured":False,
        "real_game_frame_time_p99_ms":None,
        "speedup_percent":None,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host-log",type=Path,required=True)
    p.add_argument("--expected",choices=list(MODES))
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    result=inspect(a.host_log.read_text(encoding="utf-8",errors="replace"),
                   a.expected)
    data=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if a.out is not None:
        if a.out.exists():raise ValueError("refusing overwrite of previous M78 route evidence")
        a.out.write_text(data,encoding="utf-8")
    else:print(data,end="")
    print("M78_REAL_HOST_AB_C_CONFIG_AND_EXECUTED_DRAW_ROUTE_READ_NOT_FPS_PROOF",
          file=__import__("sys").stderr)

if __name__=="__main__":main()

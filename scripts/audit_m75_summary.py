#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M75 exact real x64 Host single-session route receipt gate and negatives.

Can consume actual Host log strings but does not generate gameplay data.
Every Draw remains counted individually; batch receipts are not Draws.
"""
import json
import re

PATTERN = re.compile(r"M75_ROUTE_SESSION[ \t]+({[^\r\n]+})")

def analyze(host_log: str, *, expected_direct: bool, expanded: bool) -> dict:
    matches = PATTERN.findall(host_log)
    if len(matches) != 1:
        raise RuntimeError(f"M75 expected one graceful x64 Host session receipt, found {len(matches)}")
    try:
        payload = json.loads(matches[0])
    except json.JSONDecodeError as exc:
        raise RuntimeError("M75 invalid Host route JSON") from exc
    if payload.get("schema") != "ldb.m75.host-route.v1" or \
       payload.get("source") != "bounded_session_summary":
        raise RuntimeError("M75 wrong source/schema")
    mode = "summary" if expanded else "off"
    if payload.get("observer_mode") != mode:
        raise RuntimeError("M75 incorrect real Host observer toggle")
    if not isinstance(payload.get("session_id"), str) or not payload["session_id"]:
        raise RuntimeError("M75 missing real Bridge session GUID")
    if not isinstance(payload.get("host_pid"), int) or payload["host_pid"] <= 0:
        raise RuntimeError("M75 invalid real Host PID")
    if not isinstance(payload.get("device_id"), str) or not payload["device_id"] or \
       payload["device_id"] == "0":
        raise RuntimeError("M75 Host never saw actual D3D9 device")
    for field in ("direct", "native_scalar", "generic_scalar",
                  "executed_draws", "duplicate_uid_count",
                  "different_device_draws", "reset_count"):
        if type(payload.get(field)) is not int or payload[field] < 0:
            raise RuntimeError("M75 missing bounded route field: "+field)
    got = (payload["direct"], payload["native_scalar"] + payload["generic_scalar"])
    want = (8, 0) if expected_direct else (0, 8)
    if got != want or payload["executed_draws"] != 8:
        raise RuntimeError(f"M75 Host direct/scalar bypass mismatch {got} versus {want}")
    if payload["direct"] + payload["native_scalar"] + payload["generic_scalar"] != 8:
        raise RuntimeError("M75 duplicate or missing Draw route entry")
    if payload["duplicate_uid_count"] or payload["different_device_draws"]:
        raise RuntimeError("M75 duplicate/out-of-order UID or multi-device Host detected")
    if payload["reset_count"] != 1 or payload.get("reset_epochs") != [0, 1] or \
       payload.get("reset_overflow") is not False:
        raise RuntimeError("M75 actual Reset epoch receipt mismatch")
    if expanded:
        if type(payload.get("first_draw_uid")) is not int or \
           type(payload.get("last_draw_uid")) is not int or \
           payload["first_draw_uid"] >= payload["last_draw_uid"]:
            raise RuntimeError("M75 wrong real Draw UID bounds")
    elif "first_draw_uid" in payload or "last_draw_uid" in payload:
        raise RuntimeError("M75 observer-off unexpectedly adds expanded fields")
    return payload

if __name__ == "__main__":
    def fixture(direct, expanded):
        d = {"schema":"ldb.m75.host-route.v1",
             "source":"bounded_session_summary",
             "observer_mode":"summary" if expanded else "off",
             "session_id":"guid-test", "host_pid":222, "device_id":"1234",
             "direct":8 if direct else 0,
             "native_scalar":0 if direct else 8, "generic_scalar":0,
             "executed_draws":8, "duplicate_uid_count":0,
             "different_device_draws":0, "reset_count":1,
             "reset_epochs":[0,1], "reset_overflow":False}
        if expanded:
            d.update(first_draw_uid=11,last_draw_uid=66)
        return d
    for direct in (False, True):
        for expanded in (False, True):
            row=fixture(direct,expanded)
            t="2026-12-11 Host info M75_ROUTE_SESSION "+json.dumps(row)
            assert analyze(t,expected_direct=direct,expanded=expanded)==row
            for key, value in (("duplicate_uid_count",1),("different_device_draws",1),
                               ("reset_count",0),("executed_draws",7)):
                bad=dict(row);bad[key]=value
                try: analyze("M75_ROUTE_SESSION "+json.dumps(bad),
                             expected_direct=direct,expanded=expanded)
                except RuntimeError: pass
                else: raise AssertionError("M75 failed negative gate "+key)
    try:
        analyze("M75_ROUTE_SESSION "+json.dumps(fixture(True,True))+
                "\nM75_ROUTE_SESSION "+json.dumps(fixture(True,True)),
                expected_direct=True,expanded=True)
    except RuntimeError: pass
    else: raise AssertionError("M75 accepted duplicate shutdown receipt")
    print("M75_REAL_HOST_SINGLE_SESSION_ROUTE_PARSER_NEGATIVES_PASS")

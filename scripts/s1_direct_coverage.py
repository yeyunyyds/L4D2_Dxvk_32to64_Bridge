#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 2.0 read-only opcode continuity / observed-route audit.

Consumes OFFLINE JSONL from a compatible capture. Does not instrument a live
game, estimate FPS, declare resource compatibility or infer savings. Does not
modify or replay commands. See docs/IPC-3.0-S1-RENDER-COVERAGE.md.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

# Values are from a pinned public Bridge enum, source-locked by S1 CI.
RENDER=105
TEXTURE=113
SAMPLER=117
DRAW=129
DRAW_INDEXED=130
DRAW_UP=131
DRAW_INDEXED_UP=132
DRAW_RECT_PATCH=163
DRAW_TRI_PATCH=164
VS=140
VS_CONST_F=142
STREAM=148
INDICES=152
PS=155
PS_CONST_F=157
MAX_NATIVE_RECORDS=128
# Direct receiver supports only 129/130. The denominator must count
# unsupported D3D9 DrawUP/Patch too, or route share can be inflated.
DIRECT_DRAW_OPS={DRAW,DRAW_INDEXED}
DRAW_OPS=DIRECT_DRAW_OPS|{DRAW_UP,DRAW_INDEXED_UP,
                         DRAW_RECT_PATCH,DRAW_TRI_PATCH}
PROFILES={
    "v3":{RENDER,SAMPLER,DRAW,DRAW_INDEXED,STREAM,INDICES,VS,PS},
    "v4":{RENDER,TEXTURE,SAMPLER,DRAW,DRAW_INDEXED,STREAM,INDICES,VS,PS},
    "s1-v5":{RENDER,TEXTURE,SAMPLER,DRAW,DRAW_INDEXED,STREAM,INDICES,
             VS,PS,VS_CONST_F,PS_CONST_F},
}
OP_NAMES={
    RENDER:"SetRenderState",
    TEXTURE:"SetTexture",
    SAMPLER:"SetSamplerState",
    DRAW:"DrawPrimitive",
    DRAW_INDEXED:"DrawIndexedPrimitive",
    DRAW_UP:"DrawPrimitiveUP",
    DRAW_INDEXED_UP:"DrawIndexedPrimitiveUP",
    DRAW_RECT_PATCH:"DrawRectPatch",
    DRAW_TRI_PATCH:"DrawTriPatch",
    VS:"SetVertexShader",
    VS_CONST_F:"SetVertexShaderConstantF",
    STREAM:"SetStreamSource",
    INDICES:"SetIndices",
    PS:"SetPixelShader",
    PS_CONST_F:"SetPixelShaderConstantF",
}
ROUTES={"direct","native_scalar","generic_scalar"}

def percentile(values,numerator):
    if not values:
        return None
    ordered=sorted(values)
    return ordered[max(0,(len(ordered)*numerator+99)//100-1)]

class Profile:
    def __init__(self,allowed):
        self.allowed=allowed
        self.candidate=0
        self.total=0
        self.draws=0
        self.runs=[]
        self.draws_per_run=[]
        self.barriers=Counter()
        self.barrier_followed_draw=Counter()
        self.outside=0
        self.long_prefix_draws=0
        self.length=0
        self.draw_count=0
        self.running_cap=0
        self.first_blocker=None
        self.unknown_constant_payload_records=0

    def flush(self):
        if self.draw_count:
            self.runs.append(self.length)
            self.draws_per_run.append(self.draw_count)
            if self.first_blocker:
                self.barrier_followed_draw[self.first_blocker]+=1
        elif self.length:
            self.outside+=self.length
        self.length=0
        self.draw_count=0
        self.running_cap=0
        self.first_blocker=None

    def accept(self,opcode,valid,payload_reason=None,payload_known=True):
        self.total+=1
        if opcode in DRAW_OPS:
            self.draws+=1
        if opcode not in self.allowed or valid is False:
            self.flush()
            reason=(payload_reason or "preflight_refused"
                    if valid is False and opcode in self.allowed else
                    OP_NAMES.get(opcode,f"opcode_{opcode}"))
            self.barriers[reason]+=1
            self.first_blocker=reason
            return
        self.candidate+=1
        if opcode in (VS_CONST_F,PS_CONST_F) and not payload_known:
            self.unknown_constant_payload_records+=1
        self.length+=1
        self.running_cap+=1
        if opcode in DRAW_OPS:
            self.draw_count+=1
            if self.running_cap>MAX_NATIVE_RECORDS:
                # Not a forced fallback: a scalar prefix + direct suffix is
                # possible. Flag for M to inspect, never count as an actual miss.
                self.long_prefix_draws+=1
            self.running_cap=0

    def output(self):
        self.flush()
        return {
            "opcode_eligible_records":self.candidate,
            "total_records":self.total,
            "opcode_eligible_record_share":
                round(self.candidate/self.total,6) if self.total else None,
            "total_d3d9_draw_calls":self.draws,
            "supported_direct_draw_opcode_calls":
                sum(self.draws_per_run),
            "runs_with_draw":len(self.runs),
            "run_record_length":{
                "median":percentile(self.runs,50),
                "p95":percentile(self.runs,95),
                "max":max(self.runs,default=None),
            },
            "draws_in_run":{
                "median":percentile(self.draws_per_run,50),
                "p95":percentile(self.draws_per_run,95),
                "max":max(self.draws_per_run,default=None),
            },
            "eligible_records_without_draw":self.outside,
            "unknown_constant_payload_records":
                self.unknown_constant_payload_records,
            "draws_with_over_128_record_prefix":self.long_prefix_draws,
            "barriers_by_reason":dict(sorted(self.barriers.items())),
            # These are opcode-level opportunities ONLY: resources, device,
            # Reset and Host execution must be validated elsewhere.
            "observed_direct_draw_share":None,
            "measured_frametime_saved_ns":None
        }

def read_event(line,number):
    try:
        obj=json.loads(line)
        if not isinstance(obj,dict):
            raise ValueError("JSON object required")
        for key in ("frame","seq","opcode"):
            if type(obj.get(key)) is not int or obj[key]<0:
                raise ValueError(key+" must be nonnegative integer")
        if obj["opcode"]>65535:
            raise ValueError("opcode overflows uint16")
        if "device" not in obj or not isinstance(obj["device"],(str,int)):
            raise ValueError("device must be string or integer")
        if "epoch" in obj and (type(obj["epoch"]) is not int or obj["epoch"]<0):
            raise ValueError("epoch must be nonnegative integer")
        if "preflight_ok" in obj and type(obj["preflight_ok"]) is not bool:
            raise ValueError("preflight_ok must be boolean")
        if "route" in obj and obj["route"] not in ROUTES:
            raise ValueError("route must be a known executor route")
        if "fallback_reason" in obj and (
             not isinstance(obj["fallback_reason"],str) or
             len(obj["fallback_reason"])>96):
            raise ValueError("fallback_reason must be short string")
        if "fallback_wall_ns" in obj and (
             type(obj["fallback_wall_ns"]) is not int or
             obj["fallback_wall_ns"]<0):
            raise ValueError("fallback_wall_ns must be nonnegative integer")
        for field in ("constant_start","constant_count",
                      "payload_bytes","texture_stage"):
            if field in obj and (
                type(obj[field]) is not int or obj[field]<0):
                raise ValueError(field+" must be nonnegative integer")
        return obj
    except (ValueError,TypeError) as error:
        raise ValueError(f"line {number}: {error}") from error

def payload_status(event):
    """Independent *format* gate; COM identity remains runtime-only."""
    explicit=event.get("preflight_ok")
    if explicit is False:
        return False,"preflight_refused",False
    opcode=event["opcode"]
    if opcode not in (VS_CONST_F,PS_CONST_F):
        return explicit,None,True
    count=event.get("constant_count")
    start=event.get("constant_start")
    if count is None or start is None:
        return explicit,None,False
    if not 1<=count<=14:
        return False,"v5_constant_over_14_vectors",True
    cap=256 if opcode==VS_CONST_F else 224
    if start>cap or count>cap-start:
        return False,"v5_constant_register_out_of_range",True
    byte_count=event.get("payload_bytes")
    if byte_count is None:
        # Registry range alone never proves native packed payload length.
        return explicit,None,False
    if byte_count!=8+16*count:
        return False,"v5_constant_record_bytes_mismatch",True
    return explicit,None,True

def analyze(lines,source=None):
    profiles={name:Profile(values) for name,values in PROFILES.items()}
    observed=Counter()
    reasons=Counter()
    reason_samples=defaultdict(list)
    seen=0
    last_sequence=-1
    last_group=None
    explicit_draw_routes=0
    observed_draws=0
    frames=set()
    for number,line in enumerate(lines,1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item=read_event(line,number)
        seq=item["seq"]
        if seq<=last_sequence:
            raise ValueError(f"line {number}: seq not globally increasing")
        last_sequence=seq
        group=(item["frame"],str(item["device"]),item.get("epoch"))
        if group!=last_group:
            for p in profiles.values():
                p.flush()
            last_group=group
        frames.add(group)
        opcode=item["opcode"]
        valid,payload_reason,payload_known=payload_status(item)
        route=item.get("route")
        # An observed direct receipt cannot belong to a primitive this
        # receiver never implements, or follow a known failed preflight.
        # Reject inconsistent real route evidence instead of reporting
        # an apparently favorable but impossible direct-share statistic.
        if route=="direct" and (opcode not in DIRECT_DRAW_OPS or valid is False):
            raise ValueError(
                f"line {number}: direct route incompatible with "
                "opcode or known failed preflight")
        for p in profiles.values():
            p.accept(opcode,valid,payload_reason,payload_known)
        seen+=1
        if opcode in DRAW_OPS:
            observed_draws+=1
            if route is not None:
                explicit_draw_routes+=1
                observed[route]+=1
        if route is not None and route!="direct":
            if "fallback_reason" in item:
                reason=item["fallback_reason"]
                reasons[reason]+=1
                if "fallback_wall_ns" in item:
                    reason_samples[reason].append(item["fallback_wall_ns"])
    for p in profiles.values():
        p.flush()
    actual_share=(round(observed["direct"]/observed_draws,6)
                  if observed_draws and explicit_draw_routes==observed_draws
                  else None)
    result={
        "schema":"s1-opcode-continuity-v1",
        "source":source,
        "max_native_records":MAX_NATIVE_RECORDS,
        "frames_or_device_epochs":len(frames),
        "records":seen,
        "draws":observed_draws,
        "observed_draw_route_coverage":{
            "all_draw_routes_supplied":explicit_draw_routes==observed_draws
                and observed_draws>0,
            "direct_draws":observed["direct"] if actual_share is not None else None,
            "direct_draw_share":actual_share,
            "route_counts":dict(sorted(observed.items())) if
                actual_share is not None else None,
        },
        "observed_scalar_fallbacks":{
            name:{
                "events":count,
                "measured_wall_ns_median":percentile(reason_samples[name],50),
                "measured_wall_ns_p95":percentile(reason_samples[name],95),
                "wall_samples":len(reason_samples[name]),
            } for name,count in sorted(reasons.items())
        },
        "profiles":{name:p.output() for name,p in profiles.items()},
        "limitations":[
            "Profiles are opcode-level opportunities, not successful resource preflight.",
            "S1 v5 constant count/start/bytes are checked if present; missing metadata remains unverified.",
            "No live-game path, GPU/Present timing or FPS is inferred.",
            "Missing routes/timing remain null; never turn missing timing into zero.",
            "Wall samples are not summed: Host, Client and GPU work can overlap.",
            "128-record length flags indicate batch-boundary risk, not guaranteed fallback.",
            "Actual Draw denominator includes unsupported D3D9 DrawUP and Patch opcodes 131/132/163/164.",
            "Contradictory direct-route labels on unsupported/failed commands reject the entire report.",
            "Input is an offline capture; no per-Draw profiling is enabled by this tool."
        ]
    }
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",required=True,type=Path,
                        help="offline ordered JSONL: seq, frame, device, opcode")
    parser.add_argument("--output",required=True,type=Path,
                        help="one standalone JSON evidence report")
    args=parser.parse_args()
    try:
        with args.input.open(encoding="utf-8") as src:
            report=analyze(src,str(args.input))
        args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False,
            sort_keys=True)+"\n",encoding="utf-8")
        print("S1_V2_OPCODE_CONTINUITY_AUDIT_PASS "
              f"records={report['records']} draws={report['draws']}")
    except (ValueError,OSError) as error:
        print("S1_V2_OPCODE_CONTINUITY_AUDIT_FAILED",error,file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())

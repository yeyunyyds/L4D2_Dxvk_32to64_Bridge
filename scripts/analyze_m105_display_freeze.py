#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-neutral M105 real-game display-freeze evidence from original log ZIP.

Never infer visual pixels/FPS from a successful original MUP1 block.
Inspect ZIP streams directly, do not extract private game logs into source.
"""
import argparse
import json
import re
import zipfile
from collections import defaultdict
from pathlib import PurePosixPath

MODE=re.compile(r"M105_GAME_CLIENT_DIRECT_DRAW_MODE=(\d+)")
PRESENT=re.compile(r"M105_GAME_(CLIENT|HOST)_PRESENT_(ENTER|RETURN).*?count=(\d+)")
SWAP=re.compile(r"M105_GAME_CLIENT_SWAP_PRESENT_(ENTER|ENQUEUED|RETURN|SYNC_TIMEOUT).*?count=(\d+)")
HOST_PATH=re.compile(r"M105_GAME_HOST_PRESENT_(ENTER|RETURN)\s+path=(SWAPCHAIN|DEVICE)\s+count=(\d+)")
RESET_BLOCK=re.compile(r"M105_GAME_CLIENT_RESET_BLOCKED method=(Reset|ResetEx) draw_mode=(\d+)")
DRAW_ROUTE=re.compile(r"M105_GAME_CLIENT_DRAW_ROUTE=(\d+)\s+mode=(\d+)\s+replies=(\d+)")
HOST_RESET_DENIED=re.compile(r"M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN[^\r\n]{0,512}")
HOST_RESET_FIELD=re.compile(r"\b(loans_returned|stop_observed|preflight)=(\d{1,3})\b")
PREFLIGHT={
    0:"MISSING_SESSION",1:"UNATTRIBUTED_HEAD",
    2:"SOURCE_STOP_MISSING",3:"POOL_OR_READER_BUSY",
    4:"LOAN_FENCE_BUSY",5:"HOST_ENDPOINT_MISMATCH",
    6:"VERIFIED_S3_BUSY",7:"READ_ONLY_READY_NO_ACK",
}

# Compare each process in its own log order. Do not infer wall-clock order.
PUBLISHED = re.compile(r"M105_GAME_CLIENT_DRAW_ROUTE=(\d+) mode=(\d+) replies=(\d+) epoch=(\d+) published_uid=(\d+)\b")
ACCEPTED = re.compile(r"M105_HOST_V2_PROGRESS epoch=(\d+) first_uid=(\d+) accepted_blocks=(\d+)\b")
REARM = re.compile(r"M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method=(Reset(?:Ex)?) verified=(\d+)\b")
BACKEND = re.compile(r"M105_M_GAME_HOST_POSTRESET_BACKEND_EPOCH api=(Reset(?:Ex)?) actual_backend_s_ok=(\d+) gate_ok=(\d+) next_epoch=(\d+)\b")
SWAP_OK = re.compile(r"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=\d+ hr=0\b")


def draw_evidence(client, host):
    """Report only sampled post-Reset acceptance. A return cannot prove visible pixels."""
    modes = MODE.findall(client)
    out = {"status": "incomplete", "matched_epochs": [], "pixels_proven": False}
    if (len(modes) != 1 or modes[0] not in ("0", "1", "2")
            or client.count("M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED") != 1
            or host.count("M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED") != 1):
        return out
    mode = int(modes[0])
    routes = list(PUBLISHED.finditer(client))
    progress = list(ACCEPTED.finditer(host))
    if mode == 0:
        typed = ("M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED" in host or progress
                 or any(r != "0" or m != "0" for r,m,_ in DRAW_ROUTE.findall(client)))
        out["status"] = "mode0_conflict" if typed else "legacy_baseline"
        return out
    if ("M105_M_DEVICE_INTERNAL_STOP" in host or "IPC_FULL_FAULT" in client+host
            or any(m != modes[0] or r not in ("0","1") or (r=="1" and replies!="0")
                   for r,m,replies in DRAW_ROUTE.findall(client))
            or (mode == 1 and any(x[3] != "1" for x in progress))):
        out["status"] = "path_conflict"
        return out
    resets = list(REARM.finditer(client))
    backend = list(BACKEND.finditer(host))
    if not resets or len(resets) != len(backend):
        return out
    previous = 0
    for i, (c,h) in enumerate(zip(resets,backend)):
        epoch = int(h[4])
        if (c[1] != h[1] or c[2] != "1" or (h[2],h[3]) != ("1","1") or epoch <= previous):
            return out
        previous = epoch
        cend = resets[i+1].start() if i+1 < len(resets) else len(client)
        hend = backend[i+1].start() if i+1 < len(backend) else len(host)
        sent = [x for x in routes if c.end() <= x.start() < cend and x[1]=="1"]
        seen = [x for x in progress if h.end() <= x.start() < hend]
        if len(sent)!=1 or not seen:
            return out
        uid = int(sent[0][5])
        counts = [int(x[3]) for x in seen]
        if (int(sent[0][4]) != epoch or uid >= 0xffffffff or
                any(int(x[1]) != epoch or int(x[2]) != uid for x in seen)
                or counts != [1,64,4096][:len(counts)]):
            out["status"] = "sample_mismatch"
            return out
        out["matched_epochs"].append(dict(epoch=epoch,first_uid=uid,
            accepted_blocks_at_least=counts[-1],
            later_swap_present_observed=bool(SWAP_OK.search(host,seen[-1].end(),hend))))
    out["status"] = ("continuous_sample_matched" if mode==2 and all(
        row["accepted_blocks_at_least"]>=64 for row in out["matched_epochs"])
        else "first_sample_matched")
    return out


def summarize_session(client: str,host: str,observed_frozen: bool=False)->dict:
    enabled=re.findall(r"(?m)client\.m105OriginalGameSession\s*=\s*(True|False)",client)
    draw_modes=MODE.findall(client)
    phase={
        "client_armed":"M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED" in client,
        "host_accepted":"M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED" in host,
        "first_v2_accepted":"M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED" in host,
    }
    present={}
    for source,log in (("client",client),("host",host)):
        seen=defaultdict(set)
        for side,kind,count in PRESENT.findall(log):
            if side.lower()==source:seen[kind.lower()].add(int(count))
        present[source]={"enter":sorted(seen["enter"]),"return":sorted(seen["return"])}
    # Host has independent DEVICE/SWAPCHAIN counters. Comparing counts
    # across paths would falsely "match" a stopped Swapchain Present enter
    # with an unrelated Device Present return at count 1.
    host_by_path=defaultdict(lambda:defaultdict(set))
    for kind,path,count in HOST_PATH.findall(host):
        host_by_path[path.lower()][kind.lower()].add(int(count))
    host_by_path={
        path:{kind:sorted(host_by_path[path][kind]) for kind in ("enter","return")}
        for path in ("device","swapchain")
    }
    host_unreturned=any(
        set(v["enter"])-set(v["return"]) for v in host_by_path.values()
    )
    # Actual original swapchain entry is separate from Device::Present.
    # Device::Present may forward to SwapChain::Present, or the application
    # may call the latter directly: never infer "zero Client Present" from
    # the Device-level probe alone.
    swap=defaultdict(set)
    for kind,count in SWAP.findall(client):
        swap[kind.lower()].add(int(count))
    swap={k:sorted(swap[k]) for k in
          ("enter","enqueued","return","sync_timeout")}
    reset_blocks=[{"method":method,"draw_mode":int(mode)}
                  for method,mode in RESET_BLOCK.findall(client)]
    draw_routes=[{"route":int(route),"mode":int(draw_mode),
                  "all_replies":bool(int(replies))}
                 for route,draw_mode,replies in DRAW_ROUTE.findall(client)]
    # Host P0 Reset preflight is a *read-only* reason code, not an ACK.
    # The M105 game positive gate is disabled even when code 7 appears.
    # Bound samples per session; do not copy raw logs or paths into output.
    host_reset_denied_count=0
    host_reset_preflight=[]
    for match in HOST_RESET_DENIED.finditer(host):
        host_reset_denied_count+=1
        if len(host_reset_preflight)>=32:continue
        fields={k:int(v) for k,v in HOST_RESET_FIELD.findall(match.group())}
        code=fields.get("preflight")
        host_reset_preflight.append({
            "preflight_code":code,
            "preflight_reason":PREFLIGHT.get(code,"UNKNOWN_OR_UNINSTRUMENTED"),
            "stop_observed_logged":fields.get("stop_observed"),
            "loans_returned_logged":fields.get("loans_returned"),
            "physical_stop_independently_proven":False,
            "host_reset_ack_proven":False,
            "backend_reset_proven":False,
        })
    mode=int(draw_modes[-1]) if draw_modes else None
    config=enabled[-1] if enabled else None
    if config!="True":
        stage="M105_NOT_CONFIRMED_ENABLED"
    elif not phase["client_armed"] or not phase["host_accepted"]:
        stage="HANDSHAKE_NOT_CONFIRMED"
    elif mode is None:
        stage=("FIRST_BLOCK_ACCEPTED_BUT_PRESENT_UNINSTRUMENTED"
               if phase["first_v2_accepted"] else "PRESENT_UNINSTRUMENTED_SOURCE_UNKNOWN")
    elif mode==0 and phase["first_v2_accepted"]:
        stage="MODE0_UNEXPECTED_DIRECT_V2_BLOCK"
    elif mode==0 and any(route["route"]!=0 for route in draw_routes):
        stage="MODE0_UNEXPECTED_NONLEGACY_DRAW_ROUTE"
    elif reset_blocks:
        stage="M105_CLIENT_RESET_BLOCKED_DEVICELOST"
    else:
        c,h=present["client"],present["host"]
        if host_unreturned:
            stage="HOST_PRESENT_ENTER_WITHOUT_MATCHING_RETURN"
        elif swap["enter"]:
            if any(n not in swap["enqueued"] for n in swap["enter"]):
                stage="CLIENT_SWAP_PRESENT_ENQUEUE_NOT_OBSERVED"
            elif any(n not in swap["return"] for n in swap["enqueued"]):
                stage=("CLIENT_SWAP_PRESENT_SYNC_TIMEOUT"
                       if swap["sync_timeout"] else
                       "CLIENT_SWAP_PRESENT_ENQUEUED_WITHOUT_RETURN")
            elif h["return"]:
                stage="CLIENT_SWAP_AND_HOST_PRESENT_RETURN_PIXELS_UNPROVEN"
            else:
                stage="CLIENT_SWAP_PRESENT_RETURN_HOST_NOT_OBSERVED"
        elif c["enter"]:
            if any(n not in c["return"] for n in c["enter"]):
                stage="CLIENT_DEVICE_PRESENT_ENTER_WITHOUT_RETURN"
            else:
                stage="CLIENT_DEVICE_PRESENT_RETURN_SWAP_NOT_OBSERVED"
        elif h["return"]:
            stage="HOST_PRESENT_RETURN_CLIENT_NOT_OBSERVED"
        else:
            stage="CLIENT_SWAP_PRESENT_NOT_OBSERVED_IN_DIAGNOSTIC_LOG"
    return {
        "effective_m105_config":config,"configured_draw_mode_logged":mode,
        "mode0_requires_no_direct_v2":(mode==0),
        "client_reset_block_events":reset_blocks,
        "sampled_host_reset_denials":host_reset_preflight,
        "host_reset_denied_event_count":host_reset_denied_count,
        "client_draw_indexed_route_first_seen":draw_routes,
        "postreset_draw":draw_evidence(client,host),
        "markers":phase,"sampled_present":present,
        "sampled_actual_swapchain_present":swap,
        "sampled_host_present_by_path":host_by_path,
        "display_frozen_user_report":observed_frozen,"evidence_stage":stage,
        "pixels_updated_proven":False,"frames_per_second_proven":False,
    }

def analyze_zip(path,observed_frozen: bool=False)->dict:
    pairs=defaultdict(dict)
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            filename=PurePosixPath(info.filename)
            if filename.name not in ("bridge-client.log","bridge-host-x64.log"):
                continue
            if info.file_size>16*1024*1024:
                raise ValueError("refuse oversized individual bridge log")
            folder=str(filename.parent)
            kind="client" if filename.name=="bridge-client.log" else "host"
            if kind in pairs[folder]:raise ValueError("duplicate session log "+kind)
            with archive.open(info) as stream:
                pairs[folder][kind]=stream.read().decode("utf-8","replace")
    if not pairs:raise ValueError("no original game Client/Host logs in ZIP")
    sessions=[]
    for folder,logs in sorted(pairs.items()):
        if "client" not in logs or "host" not in logs:
            sessions.append({"session":folder,"evidence_stage":"MISSING_CLIENT_OR_HOST_LOG"})
        else:
            row=summarize_session(logs["client"],logs["host"],observed_frozen)
            row["session"]=folder
            sessions.append(row)
    return {
        "schema":"ldb.m105.display-freeze-evidence.v1",
        "sessions":sessions,"real_game_rendering_verified":False,
        "note":"First V2 Accepted is NOT proof of updating pixels, Present, FPS or playable gameplay.",
    }

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("zip_path")
    ap.add_argument("--user-observed-frozen",action="store_true")
    args=ap.parse_args()
    print(json.dumps(analyze_zip(args.zip_path,args.user_observed_frozen),
                     indent=2,sort_keys=True))

if __name__=="__main__":
    main()

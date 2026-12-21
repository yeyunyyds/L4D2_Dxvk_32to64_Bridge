#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 original queue / freeze: conservative sparse Present timeline.

Only emits numeric M-owned marker counts and within-log clock intervals.
No raw log content, no names, no cross-process total event order, and no
claim of updating pixels. Source-only; unrelated to game installation.
"""
from __future__ import annotations
from collections import defaultdict
import re
from typing import Optional

MODE = re.compile(r"(?<![\w])M105_GAME_CLIENT_DIRECT_DRAW_MODE=([012])(?!\d)")
SESSION_ENABLED = re.compile(r"(?m)client\.m105OriginalGameSession\s*=\s*(True|False)")
PRESENT = re.compile(
    r"(?<![\w])M105_GAME_(CLIENT|HOST)_PRESENT_(ENTER|RETURN)"
    r"(?:\s+path=(SWAPCHAIN|DEVICE))?\s+count=(\d+)"
    r"(?:\s+hr=(\d+))?"
)
CLOCK = re.compile(r"(?<!\d)([0-2]\d):([0-5]\d):([0-5]\d)(?:\.(\d{1,6}))?(?!\d)")
SWAP = re.compile(
    r"(?<![\w])M105_GAME_CLIENT_SWAP_PRESENT_"
    r"(ENTER|ENQUEUED|SYNC_TIMEOUT|RETURN)\s+count=(\d+)"
    r"(?:\s+hr=(\d+))?"
)
SAMPLED_MILESTONES = (1, 120, 600)
SWAP_MILESTONES = (1, 2, 3, 16, 60, 120, 600)


def _clock_ms(line: str) -> Optional[int]:
    match = CLOCK.search(line)
    if not match or int(match.group(1))>23:
        return None
    hh,mm,ss = [int(match.group(i)) for i in (1,2,3)]
    fractional=(match.group(4) or "").ljust(6,"0")
    return ((hh*3600+mm*60+ss)*1000) + (int(fractional)//1000)


def _side(text: str,side: str) -> dict:
    entries=defaultdict(lambda:defaultdict(lambda:{"enter":[],"return":[]}))
    total=0
    for line in text.splitlines():
        for event in PRESENT.finditer(line):
            if event.group(1).lower()!=side:
                continue
            path=(event.group(3) or "DEVICE") if side=="host" else "CLIENT"
            kind=event.group(2).lower()
            count=int(event.group(4))
            if count>100000000:
                continue
            entries[path][count][kind].append(_clock_ms(line))
            total+=1

    streams={}
    for path,per_count in sorted(entries.items()):
        enters=sorted(k for k,v in per_count.items() if v["enter"])
        returns=sorted(k for k,v in per_count.items() if v["return"])
        enter_without_return=sorted(k for k,v in per_count.items()
                                    if v["enter"] and not v["return"])
        return_without_enter=sorted(k for k,v in per_count.items()
                                    if v["return"] and not v["enter"])
        time_observations=[]
        for n in sorted(per_count):
            v=per_count[n]
            if not v["enter"] or not v["return"]:
                continue
            # Within one log, and same path/count. If a new process appended
            # its old count=1 to same text, duplicate evidence is ambiguous.
            if len(v["enter"])!=1 or len(v["return"])!=1:
                continue
            start,end=v["enter"][0],v["return"][0]
            if start is None or end is None or end<start:
                continue
            time_observations.append({"count":n,"duration_ms_logged":end-start})
        streams[path]={
            "sampled_enter_counts":enters,
            "sampled_return_counts":returns,
            "enter_without_observed_return":enter_without_return,
            "return_without_observed_enter":return_without_enter,
            "paired_same_log_durations_ms":time_observations,
            "duplicate_count_markers":sorted(
                n for n,v in per_count.items()
                if len(v["enter"])>1 or len(v["return"])>1),
        }
    return {"marker_count":total,"paths":streams}


def _swap(text: str) -> dict:
    """Original SwapChain Present source old FIFO: only ENQUEUED, not Host ACK."""
    samples=defaultdict(lambda:{"enter":[],"enqueued":[],
                                   "sync_timeout":[],"return":[]})
    for line_index,line in enumerate(text.splitlines()):
        for m in SWAP.finditer(line):
            count=int(m.group(2))
            if count>100000000:
                continue
            samples[count][m.group(1).lower()].append(
                (line_index,_clock_ms(line)))
    result={"enter":[],"enqueued":[],"sync_timeout":[],"return":[],
            "enter_without_observed_enqueue":[],
            "enqueue_without_observed_return":[],
            "order_violations":[],"duplicate_marker_counts":[],
            "same_log_entry_to_enqueue_ms":[],"same_log_enqueue_to_return_ms":[]}
    for count,events in sorted(samples.items()):
        for event in ("enter","enqueued","sync_timeout","return"):
            if events[event]:
                result[event].append(count)
            if len(events[event])>1 and count not in result["duplicate_marker_counts"]:
                result["duplicate_marker_counts"].append(count)
        if events["enter"] and not events["enqueued"]:
            result["enter_without_observed_enqueue"].append(count)
        if events["enqueued"] and not events["return"]:
            result["enqueue_without_observed_return"].append(count)
        for earlier,later in (("enter","enqueued"),("enqueued","return")):
            if len(events[earlier])!=1 or len(events[later])!=1:
                continue
            a,ma=events[earlier][0]
            b,mb=events[later][0]
            if b<a:
                if count not in result["order_violations"]:
                    result["order_violations"].append(count)
            elif ma is not None and mb is not None and mb>=ma:
                result["same_log_"+("entry_to_enqueue" if earlier=="enter"
                                    else "enqueue_to_return")+"_ms"].append(
                    {"count":count,"duration_ms_logged":mb-ma})
    return result


def summarize(client: str|None,host: str|None,observed_frozen: bool|None=None)->dict:
    client=client or ""
    host=host or ""
    modes=[int(m) for m in MODE.findall(client)]
    mode=modes[-1] if modes else None
    conf=SESSION_ENABLED.findall(client)
    enabled=conf[-1] if conf else None
    marker={
        "host_offer_accepted":"M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED" in host,
        "client_session_armed":"M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED" in client,
        "host_first_v2_accepted":"M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED" in host,
        "host_offer_declined":"M105_GAME_HOST_ORIGINAL_SESSION_DECLINED" in host,
        "client_legacy_declined":"M105_GAME_CLIENT_ORIGINAL_SESSION_DECLINED_LEGACY" in client,
    }
    marker_counts={
        "host_offer_accepted":host.count("M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED"),
        "host_offer_declined":host.count("M105_GAME_HOST_ORIGINAL_SESSION_DECLINED"),
        "client_session_armed":client.count("M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED"),
        "client_legacy_declined":client.count("M105_GAME_CLIENT_ORIGINAL_SESSION_DECLINED_LEGACY"),
        "host_first_v2_accepted":host.count("M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED"),
    }
    source_present=_side(client,"client")
    client_swap=_swap(client)
    host_present=_side(host,"host")
    issues=[]
    if len(set(modes))>1:
        issues.append("more_than_one_mode_logged_in_session")
    if any(value>1 for value in marker_counts.values()):
        issues.append("multiple_game_sessions_or_duplicate_markers_in_same_log")
    if len(modes)>1:
        issues.append("multiple_mode_events_in_same_log_requires_source_uid_correlation")
    if client_swap["order_violations"]:
        issues.append("client_original_swap_fifo_marker_order_violation")
    if client_swap["duplicate_marker_counts"]:
        issues.append("client_original_swap_present_duplicate_sample_count")
    if enabled=="False" and marker["client_session_armed"]:
        issues.append("config_false_but_arm_marker")
    if mode==0 and marker["host_first_v2_accepted"]:
        issues.append("mode0_must_not_have_real_v2_block")
    if mode==1 and marker["host_first_v2_accepted"] and not marker["client_session_armed"]:
        issues.append("mode1_v2_without_client_arm_marker")
    if marker["host_first_v2_accepted"] and not marker["host_offer_accepted"]:
        issues.append("v2_accept_without_host_handshake_marker")
    for prefix,obj in (("client",source_present),("host",host_present)):
        for name,info in obj["paths"].items():
            if info["duplicate_count_markers"]:
                issues.append(prefix+"_duplicate_present_"+name.lower())

    cpaths=source_present["paths"]
    hpaths=host_present["paths"]
    cent=cpaths.get("CLIENT",{}).get("sampled_enter_counts",[])
    cret=cpaths.get("CLIENT",{}).get("sampled_return_counts",[])
    henter=any(v["sampled_enter_counts"] for v in hpaths.values())
    hreturn=any(v["sampled_return_counts"] for v in hpaths.values())
    client_return_observed=bool(cret or client_swap["return"])
    unpaired_client=cpaths.get("CLIENT",{}).get(
        "enter_without_observed_return",[])
    unpaired_host=any(v["enter_without_observed_return"] for v in hpaths.values())
    have_swap=bool(client_swap["enter"])
    if "multiple_game_sessions_or_duplicate_markers_in_same_log" in issues:
        divergence="multiple_session_markers_unpaired_by_uid"
    elif mode is None:
        divergence="draw_mode_not_logged"
    elif not marker["host_offer_accepted"] or not marker["client_session_armed"]:
        divergence="session_markers_incomplete"
    elif mode==0 and marker["host_first_v2_accepted"]:
        divergence="mode0_violated_by_v2_accept_marker"
    elif client_swap["sync_timeout"]:
        divergence="client_original_swap_sync_timeout_observed"
    elif client_swap["enter_without_observed_enqueue"]:
        divergence="client_swap_fifo_enqueue_not_observed_at_sampled_count"
    elif client_swap["enqueue_without_observed_return"]:
        divergence="client_swap_return_not_observed_at_sampled_count"
    elif not cent and not have_swap:
        divergence="client_present_enter_not_observed"
    elif unpaired_client:
        divergence="client_present_return_not_observed_at_sampled_count"
    elif unpaired_host:
        divergence="host_present_return_not_observed_at_sampled_count"
    elif not henter:
        divergence="host_present_enter_not_observed"
    elif client_return_observed and hreturn:
        divergence="client_host_present_returns_seen_pixels_not_verified"
    elif client_return_observed:
        divergence="client_present_returns_seen_host_return_unknown"
    else:
        divergence="insufficient_sparse_present_evidence"

    return {
        "m105_config_logged":enabled,
        "draw_mode_logged":mode,
        "draw_mode_samples":modes,
        "markers":marker,
        "marker_counts":marker_counts,
        "session_uid_or_original_stream_proven":False,
        "client_present":source_present,
        "client_original_swap_present":client_swap,
        "host_present":host_present,
        "first_missing_or_divergent_observation":divergence,
        "review_flags":issues,
        "client_and_host_log_available":bool(client and host),
        # The old original logs do not currently expose the exact first
        # typed Draw UID, next *new* native Draw UID and credit returned:
        # cannot backfill them from the accepted count or elapsed seconds.
        "mode1_first_typed_uid":None,
        "mode1_next_new_native_uid":None,
        "mode1_original_reply_credit_return":None,
        "mode1_order_and_credit_verified":False,
        "visible_frame_updates_proven":False,
        "present_continuity_proven":False,
        "rendering_fps_or_p99_proven":False,
        "gameplay_freeze_user_report":observed_frozen,
        "sampling_caveat":(
            "Client Device/Host Present sampled at 1/120/600; actual "
            "Client original SwapChain Present at 1/2/3/16/60/120/600. "
            "Swap ENQUEUED means ORIGINAL source FIFO publication only, "
            "not Host delivery or displayed pixels. Absent sparse marker "
            "means unknown, not no work. Durations use one log clock only; "
            "cannot establish cross-process causal order."
        ),
    }

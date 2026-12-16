# SPDX-License-Identifier: MIT
"""Read one #196 Mode0 session ZIP locally. Emit only diagnostic fields, never raw logs."""
import argparse
import json
import re
import zipfile
from pathlib import PurePosixPath

CLIENT = "bridge-client.log"
HOST = "bridge-host-x64.log"
LIMIT = 64 * 1024 * 1024
CLOCK = re.compile(r"\b(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d[.,]\d{3,6}\b")
STAGES = set("""null-output offset-out-of-bounds device-bridge-unhealthy
sharedheap-allocation sharedheap-buffer-mapping section-map-view reserved-blob-null
reserved-lock-commit lock-metadata-bad-alloc""".split())
MARKERS = {
    CLIENT: {
        "M105_M_CLIENT_INDEX_LOCK_FAIL": ("branch", "stage nth hr offset size buffer_bytes usage flags shared_heap mapped_shadow device_bridge_healthy"),
        "M105_M_INDEX_LOCK_HRESULT": ("return", "hr offset size flags desc_size device_bridge_healthy"),
        "Sending Terminate": ("client_stop", ""),
    },
    HOST: {
        "M105_M_DEVICE_INTERNAL_STOP": ("internal_stop", "site op reason"),
        "M105_M_HOST_DEVICE_FIFO_EXIT_WITNESS": ("device_exit", "done explicit_terminate terminal_wait_result bridge_running device_healthy before_module_stop no_retry"),
        "M105_M_HOST_MODULE_STOP_AFTER_DEVICE": ("stop_signal", "signal device_loop_returned module_join_not_yet_done"),
        "M105_M_ORIGINAL_HOST_MODULE_FIFO_EXIT_WITNESS": ("module_exit", "wait_result signal_end module_healthy destroy_received bridge_running no_retry"),
    },
}


def events(name, log):
    # reportFault clears gbBridgeRunning before logging. A later unhealthy
    # lock can thus be a symptom. Retain file order, never infer causality.
    markers = dict(MARKERS[name])
    markers["IPC_FULL_FAULT "] = ("ipc_fault", "command uid request_words result")
    rows = []
    for number, line in enumerate(log.splitlines(), 1):
        for marker, (kind, keys) in markers.items():
            if marker not in line:
                continue
            tail = line.split(marker, 1)[1]
            clock = CLOCK.search(line.split(marker, 1)[0])
            row = dict(event=kind, line=number, time=clock[0] if clock else None)
            if kind == "internal_stop" and re.search(r"\breason=(?:lifetime|hint)\b", tail):
                keys += " uid live capacity poisoned last_rejection"
            for key in keys.split():
                values = re.findall(r"\b" + key + r"=(\S+)", tail)
                if len(values) != 1:
                    raise ValueError("missing or duplicate " + key)
                value = values[0]
                if key == "stage":
                    valid = value in STAGES
                elif key in ("result", "op", "reason", "last_rejection"):
                    valid = re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value)
                elif key == "request_words":
                    valid = re.fullmatch(r"[0-9]{1,20}", value)
                elif key in ("hr", "usage", "flags"):
                    valid = re.fullmatch(r"0x[0-9a-fA-F]{8}", value)
                else:
                    valid = re.fullmatch(r"-?\d{1,10}", value)
                if not valid:
                    raise ValueError("invalid " + key)
                row[key] = value.lower()
            rows.append(row)
            if len(rows) > 32:
                raise ValueError("unexpected event count")
    return rows


def analyze(path):
    logs = {}
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            p = PurePosixPath(item.filename.replace(chr(92), "/"))
            if p.name not in MARKERS:
                continue
            if p.name in logs or item.file_size > LIMIT:
                raise ValueError("expected one session, max 64 MiB per log")
            logs[p.name] = (p.parent, archive.read(item).decode("utf-8-sig", "replace"))
    if len(logs) != 2 or logs[CLIENT][0] != logs[HOST][0]:
        raise ValueError("need one Client and one x64 Host log in the same folder")
    client, host = logs[CLIENT][1], logs[HOST][1]
    c, h = events(CLIENT, client), events(HOST, host)
    branches = [x for x in c if x["event"] == "branch"]
    returns = [x for x in c if x["event"] == "return"]
    match = False
    if branches and returns:
        a, b = branches[0], returns[0]
        match = (a["nth"] == "0" and c.index(b) == c.index(a) + 1
                 and a["buffer_bytes"] == b["desc_size"]
                 and all(a[k] == b[k] for k in ("hr", "offset", "size", "flags")))
    device = [x for x in h if x["event"] == "device_exit"]
    stop = [x for x in h if x["event"] == "stop_signal"]
    module = [x for x in h if x["event"] == "module_exit"]
    reason = "unknown"
    if len(device) == 1 and device[0]["before_module_stop"] == "1":
        d = device[0]
        if (d["done"], d["explicit_terminate"], d["terminal_wait_result"]) == ("1", "1", "-1"):
            reason = "explicit_terminate"
        elif (d["done"], d["explicit_terminate"], d["terminal_wait_result"]) == ("1", "0", "-1"):
            reason = "internal_stop_without_terminate"
        elif d["done"] == d["explicit_terminate"] == "0":
            reason = "device_wait_ended"
    # The Module thread may observe bSignalDone before the stop log is written.
    signaled = (len(device) == len(stop) == len(module) == 1
                and device[0]["line"] < min(stop[0]["line"], module[0]["line"])
                and stop[0]["signal"] == stop[0]["device_loop_returned"] == module[0]["signal_end"] == "1")
    fault = next((x for x in c if x["event"] == "ipc_fault"), None)
    lock = next((x for x in c if x["event"] in ("branch", "return")), None)
    modes = set(re.findall(r"client\.m105OriginalDrawMode\s*=\s*(\d+)|M105_GAME_CLIENT_DIRECT_DRAW_MODE=(\d+)", client))
    return dict(mode0_observed=bool(modes) and all((x or y) == "0" for x, y in modes)
                and client.count("M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED") == 1
                and host.count("M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED") == 1,
                client_fault_logged_before_lock_failure=(
                    fault["line"] < lock["line"] if fault and lock else None),
                first_lock_fields_match=match, device_exit=reason,
                module_signal_consistent_with_shutdown=signaled,
                client_events=c, host_events=h, first_fault="undetermined")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session_zip")
    try:
        print(json.dumps(analyze(parser.parse_args().session_zip), indent=2))
    except (ValueError, zipfile.BadZipFile, OSError, RuntimeError) as error:
        parser.error(str(error))

# SPDX-License-Identifier: MIT
"""Fail-closed genuine S2 IPC1 Client32 DLL -> Host64 EXE handshake probe.

Only a fresh pair of ORIGINAL session logs with the same GUID and the
SYN/ACK/CONTINUE chronology can pass. No game device, pixels or FPS.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work/ipc1-native"
CLIENT = ROOT / ".deps/ipc1-nvidia-original/bridge/_ipc1_x86/src/client/d3d9.dll"
HOST = ROOT / ".deps/ipc1-nvidia-original/bridge/_ipc1_x64/src/server/L4D2Bridge64.exe"
CONFIG = ROOT / ".deps/ipc1-nvidia-original/bridge/bridge.conf"
PROBE = WORK / "ipc1_s2_real_client_entry.exe"
RECEIPT = WORK / "real-session-handshake-receipt.json"
GUID_PATTERN = r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
CLIENT_ORDER = ("Sending SYN command, waiting for ACK from server",
                "Ack received! Handshake completed! Telling server to continue")
HOST_ORDER = ("Server started up, waiting for connection from client",
              "Sync request received, sending ACK response",
              "Handshake completed! Now waiting for incoming commands")

def ordered(data, needles):
    pos = 0
    for needle in needles:
        idx = data.find(needle, pos)
        if idx < 0:
            return False
        pos = idx + len(needle)
    return True

def verify(client, host):
    if not ordered(client, CLIENT_ORDER) or not ordered(host, HOST_ORDER):
        raise ValueError("missing/disordered genuine original Bridge SYN/ACK/CONTINUE")
    a = re.search(r"Launching server with GUID\s+" + GUID_PATTERN, client)
    b = re.search(r"Launched server with GUID\s+" + GUID_PATTERN, host)
    if not a or not b or a.group(1).lower() != b.group(1).lower():
        raise ValueError("original Client/Host authenticated GUID mismatch")
    if "Timeout. Connection not established" in client or "Failed to connect to client" in host:
        raise ValueError("original session also reports connection failure")
    return a.group(1).lower()

def find_fresh_log_pair(lab):
    # Strict fresh session path; no prior/game logs can fill gaps.
    logs = tuple(lab.rglob("*.log"))
    clients = [p for p in logs if p.name.lower() == "bridge-client.log"]
    hosts = [p for p in logs if p.name.lower() == "bridge-host-x64.log"]
    accepted = []
    for c in clients:
        for h in hosts:
            if c.parent != h.parent:
                continue
            try:
                guid = verify(c.read_text(encoding="utf-8", errors="replace"),
                              h.read_text(encoding="utf-8", errors="replace"))
            except ValueError:
                continue
            if guid in str(c.parent).lower():
                accepted.append((guid, c, h))
    if len(accepted) != 1:
        raise ValueError("exactly one new Client/Host session required; got "+str(len(accepted)))
    return accepted[0]

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def selftest():
    guid = "12345678-1234-4234-8234-1234567890ab"
    c = "Launching server with GUID "+guid+"\n"+"\n".join(CLIENT_ORDER)
    h = "Launched server with GUID "+guid+"\n"+"\n".join(HOST_ORDER)
    assert verify(c,h) == guid
    for bad_c,bad_h in (
        (c.replace("Ack received!", "ACK MISSING!"),h),
        (c,h.replace(guid,"11111111-1111-4111-8111-111111111111")),
        (c,h.replace(HOST_ORDER[1],"NOT_ACK")),
        (c.replace(CLIENT_ORDER[0], "NOT_SYN"),h)):
        try: verify(bad_c,bad_h)
        except ValueError: continue
        raise AssertionError("handshake oracle incorrectly accepted missing evidence")
    print("IPC1_S2_HANDSHAKE_ORACLE_NEGATIVES_PASS",flush=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--timeout",type=int,default=35)
    args = p.parse_args()
    if args.self_test:
        selftest()
        return 0
    if sys.platform != "win32":
        raise RuntimeError("genuine PE32/PE32+ Windows native session required")
    if not 5 <= args.timeout <= 90:
        raise ValueError("timeout must be bounded")
    for path in (CLIENT, HOST, PROBE, CONFIG):
        if not path.is_file():
            raise FileNotFoundError(str(path))
    source = json.loads((ROOT/"work/ipc1-s2-source-receipt.json").read_text(encoding="utf-8"))
    binary = json.loads((WORK/"paired-binary-receipt.json").read_text(encoding="utf-8"))
    if source.get("source_commit") != "9aa74f8dfad2188efbd0f717c64d9f8fa909787e":
        raise RuntimeError("not original upstream NVIDIA")
    if len(source.get("ipc_blobs",{})) != 7 or binary.get("original_ipc_blobs_verified") != 7:
        raise RuntimeError("original transport source proof missing")
    lab = WORK / ("real-entry-" + str(uuid.uuid4()))
    lab.mkdir(parents=True,exist_ok=False)
    runtime = lab / ".l4d2bridge"
    runtime.mkdir()
    dll = lab / "d3d9.dll"
    exe = lab / "ipc1_s2_real_client_entry.exe"
    host = runtime / "L4D2Bridge64.exe"
    shutil.copy2(CLIENT,dll)
    shutil.copy2(PROBE,exe)
    shutil.copy2(HOST,host)
    shutil.copy2(CONFIG,runtime/"bridge.conf")
    receipt = {
        "actual_client32_sha256":digest(dll),
        "actual_host64_sha256":digest(host),
        "original_upstream_transport_files":7,
        "same_guid_syn_ack_continue":False,
        "real_two_process_session_proven":False,
        "game_device_created":False,
        "game_pixels":False,
        "performance_claim_authorized":False,
        "player_ready":False
    }
    error = None
    proc = None
    try:
        proc = subprocess.Popen([str(exe),str(dll)],cwd=lab,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                text=True,errors="replace")
        out,err = proc.communicate(timeout=args.timeout)
        receipt["client32_exit_code"] = proc.returncode
        if proc.returncode != 0 or "IPC1_S2_REAL_ENTRY_CALLED" not in out:
            raise ValueError("actual Client32 D3D9 entry failed; stderr="+err[-160:])
        guid,c,h = find_fresh_log_pair(lab)
        receipt["same_guid_syn_ack_continue"] = True
        receipt["real_two_process_session_proven"] = True
        receipt["session_guid_sha256"] = hashlib.sha256(guid.encode("ascii")).hexdigest()
        receipt["client_log_sha256"] = digest(c)
        receipt["host_log_sha256"] = digest(h)
        print("IPC1_S2_ORIGINAL_CLIENT32_HOST64_REAL_SYN_ACK_CONTINUE_PASS "
              "real_client32=1 real_host64=1 same_guid=1 true_syn_ack_continue=1 "
              "device_created=0 game_pixels=0 player_ready=0",flush=True)
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
        error = type(exc).__name__ + ": " + str(exc)[:220]
        receipt["failure_class"] = error
        print("IPC1_S2_ORIGINAL_REAL_HANDSHAKE_NOT_PROVEN "+error,flush=True)
    finally:
        if proc is not None and proc.poll() is None:
            # Kill the entire launcher tree, not only the test Client32.
            subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],
                           capture_output=True,timeout=10,check=False)
        RECEIPT.parent.mkdir(parents=True,exist_ok=True)
        RECEIPT.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return int(error is not None)

if __name__ == "__main__":
    sys.exit(main())

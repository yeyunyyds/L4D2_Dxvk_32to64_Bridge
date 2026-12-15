# SPDX-License-Identifier: MIT
"""Smoke real compiled IPC1 PE binaries without a game or D3D9 device.

Strictly negative Host auth check and actual native 32-bit LoadLibrary.
Neither test proves a working two-process original Bridge session.
"""
from pathlib import Path
from subprocess import run, TimeoutExpired
import json
import struct

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / ".deps/ipc1-nvidia-original/bridge/_ipc1_x86/src/client/d3d9.dll"
HOST = ROOT / ".deps/ipc1-nvidia-original/bridge/_ipc1_x64/src/server/L4D2Bridge64.exe"
LOADER = ROOT / "work/ipc1-native/ipc1_s2_native_client_loader.exe"

def machine(path):
    data=path.read_bytes()
    if data[:2] != b"MZ":
        raise RuntimeError("Not a PE: "+str(path))
    ofs=struct.unpack_from("<I",data,0x3c)[0]
    if data[ofs:ofs+4] != b"PE\0\0":
        raise RuntimeError("Invalid PE header: "+str(path))
    return struct.unpack_from("<H",data,ofs+4)[0]

def bounded(command, label, timeout=15):
    try:
        p=run([str(x) for x in command],cwd=HOST.parent,
              capture_output=True,text=True,timeout=timeout)
    except TimeoutExpired as exc:
        raise RuntimeError(label+": TIMEOUT (not proof of bridge)") from exc
    if p.returncode != 0:
        print(label+" returncode="+str(p.returncode)+" stdout="+p.stdout[-1500:]
              +" stderr="+p.stderr[-1500:],flush=True)
    return p

def main():
    if machine(CLIENT)!=0x14c or machine(LOADER)!=0x14c or machine(HOST)!=0x8664:
        raise RuntimeError("Wrong physical Win32/Win64 PE machine")
    client=bounded([LOADER, CLIENT],"client32_LoadLibrary")
    if client.returncode!=0 or "IPC1_S2_REAL_X86_CLIENT_DLL_LOAD_PASS" not in client.stdout:
        raise RuntimeError("Real 32-bit Client DLL load/export/unload failed")
    print(client.stdout.strip(),flush=True)
    # Host accepts two launcher args; a deliberately invalid GUID MUST be
    # rejected before opening any named IPC channel / waiting for a Client.
    # This is NOT a successful Host launch or handshake.
    host=bounded([HOST,"not-a-valid-ipc1-guid","not-a-valid-version"],
                 "host64_invalid_guid",timeout=15)
    if host.returncode!=1:
        raise RuntimeError(
          "Actual Host did not fail closed on invalid GUID: exit="+str(host.returncode))
    print("IPC1_S2_REAL_X64_HOST_BAD_GUID_REJECT_PASS actual_host_exe=1 "
          "actual_host_exit=1 genuine_client_syn=0 uid_ack=0 game_pixels=0",
          flush=True)
    # Exercise the NEXT auth gate independently: a syntactically valid
    # GUID but a deliberately incompatible Client/Host version must exit
    # BEFORE Module/Device Bridge session establishment.
    wrong_version=bounded(
        [HOST,"00000000-0000-4000-8000-000000000000",
         "IPC1_S2_INCOMPATIBLE_VERSION_NEVER_MATCH"],"host64_wrong_version",
        timeout=15)
    if wrong_version.returncode!=1:
        raise RuntimeError(
          "Actual Host accepted incompatible version or crashed: exit="+
          str(wrong_version.returncode))
    print("IPC1_S2_REAL_X64_HOST_BAD_VERSION_REJECT_PASS "
          "syntactically_valid_guid=1 actual_host_exit=1 "
          "version_mismatch=1 genuine_client_syn=0 uid_ack=0 game_pixels=0",
          flush=True)
    receipt={"client32_load_export_unload":True,
             "host64_invalid_guid_rejected":True,
             "host64_valid_guid_wrong_version_rejected":True,
             "host64_invalid_guid_exit_code":host.returncode,
             "actual_client32_host64_IPC_handshake":False,
             "game_render":False,
             "fps_approved":False}
    path=ROOT/"work/ipc1-native/runtime-smoke-receipt.json"
    path.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",
                    encoding="utf-8")
if __name__=="__main__":
    main()

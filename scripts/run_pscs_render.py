#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the standalone x86/x64 render closure; no game installation changes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import uuid

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--host",type=Path,required=True)
    p.add_argument("--backend",required=True,help="system or absolute path to an existing x64 D3D9 DLL")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--allow-system-unavailable",action="store_true",
        help="CI only: classify missing native HAL separately; never accepts DXVK failure")
    a=p.parse_args()
    if a.allow_system_unavailable and a.backend!="system":p.error("skip only valid for system backend")
    backend=a.backend if a.backend=="system"else str(Path(a.backend).resolve(strict=True))
    a.out.mkdir(parents=True,exist_ok=True)
    data=dict(status="failed",backend=backend,
        backend_sha256=None if backend=="system"else hashlib.sha256(Path(backend).read_bytes()).hexdigest(),
        binaries={r:hashlib.sha256(v.read_bytes()).hexdigest()for r,v in (("client",a.client),("host",a.host))})
    children=[]
    try:
        session=str(uuid.uuid4())
        for role,exe,extra in (("host",a.host,[backend]),("client",a.client,[])):
            children.append((role,subprocess.Popen([str(exe.resolve()),session,*extra],stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,text=True,cwd=str(a.out.resolve()))))
        for role,child in children:
            log=child.communicate(timeout=45)[0]
            data[role]=dict(exit=child.returncode,log=log)
            print(role,log,flush=True)
            if role=="host"and child.returncode==77 and a.allow_system_unavailable:
                data["status"]="backend_unavailable";break
            if child.returncode:raise RuntimeError(f"{role} failed")
        if data["status"]!="backend_unavailable":
            if "PSCS_RENDER_HOST_PASS"not in data["host"]["log"]or "PSCS_RENDER_CLIENT_PASS"not in data["client"]["log"]:
                raise RuntimeError("missing end-to-end render receipt")
            data["status"]="passed"
    except (OSError,RuntimeError,subprocess.TimeoutExpired)as e:
        data["error"]=str(e)
    finally:
        for role,child in children:
            if child.poll()is None:child.kill()
            if role not in data:
                log=child.communicate(timeout=5)[0]
                data[role]=dict(exit=child.returncode,log=log)
            child.wait(timeout=5)
        (a.out/"render-result.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    print("PSCS_RENDER_STATUS",data["status"],flush=True)
    return 0 if data["status"]in ("passed","backend_unavailable")else 1
if __name__=="__main__":raise SystemExit(main())

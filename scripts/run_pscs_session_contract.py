#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import uuid
def main():
    p=argparse.ArgumentParser()
    for k in ("client","host","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);rows=[]
    for i in range(8):
        session=str(uuid.uuid4());children=[];row={"iteration":i,"valid":False}
        try:
            for role in ("host","client"):
                exe=getattr(a,role)
                children.append((role,subprocess.Popen([str(exe.resolve()),role,session],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)))
            for role,c in children:
                log=c.communicate(timeout=35)[0];row[role]={"exit":c.returncode,"log":log}
                print(log,flush=True)
                m=re.search(r"PSCS_SESSION_PASS role=(client|host) bits=(\d+) replies=(\d+) upload_waits=(\d+) mapped_bytes=(\d+)",log)
                bits=32 if platform.system()=="Windows"and role=="client"else 64
                if c.returncode or not m or m[1]!=role or int(m[2])!=bits or int(m[3])!=512:
                    raise RuntimeError("session receipt")
                if role=="client"and int(m[4])<1:raise RuntimeError("missing upload wait")
            row["valid"]=True
        except (OSError,RuntimeError,subprocess.TimeoutExpired)as e:row["error"]=str(e)
        finally:
            for role,c in children:
                if c.poll()is None:c.kill()
                if role not in row:row[role]={"log":c.communicate(timeout=5)[0],"exit":c.returncode}
                c.wait(timeout=5)
            rows.append(row);(a.out/"session-results.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
        if not row["valid"]:raise RuntimeError(row)
    print("PSCS_SESSION_CONTRACT_PASS 8 process pairs")
if __name__=="__main__":main()

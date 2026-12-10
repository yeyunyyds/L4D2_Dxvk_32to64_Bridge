#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Target the first observed C14 failure without masking it with retries.
Fresh GUID per pair; alternate launch order, host architecture, stream/mixed.
Keep failed and successful logs with launch identity and child process IDs.
"""
import json,os,subprocess,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BIN=ROOT/"work/ipc-full-native"
OUT=ROOT/"work/pscs-native-hotpath/startup-results.json"
def main():
    rows=[]
    for i in range(32):
        arch="64" if i%4<2 else "32"
        mode="stream" if i%8<4 else "mixed"
        order=("host","client") if i%2==0 else ("client","host")
        guid=str(uuid.uuid4());batch="1" if i<16 else "8"
        row=dict(iteration=i,guid=guid,host_arch=arch,mode=mode,batch=batch,order=order,valid=False)
        children={}
        env=dict(os.environ,LDB_TEST_IPC_BATCH=batch)
        try:
            for role in order:
                exe=BIN/("transport-client32.exe" if role=="client" else f"transport-host{arch}.exe")
                c=subprocess.Popen([str(exe),guid,mode],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                children[role]=c;row[role]={"pid":c.pid}
            for role,c in children.items():
                log=c.communicate(timeout=35)[0]
                row[role].update(exit=c.returncode,log=log)
            row["valid"]=all(row[r]["exit"]==0 and "IPC_FULL_BRIDGE_PASS" in row[r]["log"] for r in order)
        except (OSError,subprocess.TimeoutExpired) as e:row["error"]=str(e)
        finally:
            for role,c in children.items():
                if c.poll() is None:c.kill()
                if "log" not in row[role]:
                    row[role].update(log=c.communicate(timeout=5)[0],exit=c.returncode)
                c.wait(timeout=5)
            rows.append(row);OUT.write_text(json.dumps(rows,indent=2),encoding="utf-8")
        if not row["valid"]:
            print(json.dumps(row),flush=True)
            raise RuntimeError("native startup/RPC failure, not retried")
        print("PSCS_NATIVE_STARTUP_PASS",i,arch,mode,batch,order,flush=True)
    print("PSCS_NATIVE_STARTUP_MATRIX_PASS",len(rows),flush=True)
if __name__=="__main__":main()

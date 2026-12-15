# SPDX-License-Identifier: MIT
"""Independent oracle for the isolated F07LAB03 duplex pair."""
import argparse
import json
from pathlib import Path
import secrets
import struct
import subprocess
import uuid
from ipc1_f07_mixed_bitness_lab import machine, require, parse

COUNT=64
MASK=(1<<64)-1

def digest(reply):
    h=14695981039346656037
    for seq in range(1,COUNT+1):
        result=int(reply and seq%3==0)
        words=0 if result else 1+seq%8
        payload=[((seq*127+i*31)^(0xabcdef01 if reply else 0x12345678))&0xffffffff
                 if i<words else 0 for i in range(8)]
        data=struct.pack("<QQII8I",seq,10000+seq*3,result,words,*payload)
        for b in data:
            h=((h^b)*1099511628211)&MASK
    return h

def run(client,host,mode):
    name="Local\\IPC1-F07-Duplex-"+uuid.uuid4().hex
    generation=secrets.randbits(62)+1
    pp=[]
    try:
        for path,role in ((client,"client"),(host,"host")):
            pp.append(subprocess.Popen([str(path),role,name,str(generation),mode],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        logs=[p.communicate(timeout=20)[0] for p in pp]
        codes=tuple(p.returncode for p in pp)
    finally:
        for p in pp:
            if p.poll() is None:
                p.kill()
                p.communicate()
    print(f"F07_DUPLEX_PAIR mode={mode} codes={codes}\n"+ "\n".join(logs),flush=True)
    if mode=="duplex":
        require(codes==(0,0),"duplex run failed")
        c,h=[parse(log,"DUPLEX_PASS") for log in logs]
        for record,bits,tx,rx,zero in ((c,32,digest(False),digest(True),COUNT//3),
                                       (h,64,digest(True),digest(False),0)):
            require(record["bits"]==bits and record["generation"]==generation,"role/session")
            require(record["tx"]==record["rx"]==COUNT,"incomplete duplex")
            require(record["tx_hash"]==tx and record["rx_hash"]==rx,"independent oracle")
            require(record["zero"]==zero and record["full"]>=1,"missing zero reply/slot saturation")
        return {"mode":mode,"client":c,"host":h}
    if mode=="client_exit":
        require(codes==(31,13),"client exit did not cancel host")
        require("DUPLEX_CLIENT_EXIT_INJECTED" in logs[0],"client exit injection missing")
        h=parse(logs[1],"DUPLEX_PEER_EXIT")
        require(h==dict(bits=64,req_pub=1,req_ack=0,rsp_pub=0,rsp_ack=0),"client death state")
        return {"mode":mode,"host":h}
    if mode=="host_exit":
        require(codes==(13,32),"host exit did not cancel client")
        require("DUPLEX_HOST_EXIT_INJECTED" in logs[1],"host exit injection missing")
        c=parse(logs[0],"DUPLEX_PEER_EXIT")
        require(c["bits"]==32 and c["req_ack"]==1 and c["rsp_pub"]==c["rsp_ack"]==0,
                "request credit incorrectly treated as reply")
        return {"mode":mode,"client":c}
    require(mode=="wrong_uid" and codes[0]==19 and codes[1] in (12,13),"wrong UID not rejected")
    c=parse(logs[0],"DUPLEX_BAD_PACKET")
    require(c["rsp_ack"]==0 and c["rsp_pub"]==4,"wrong UID credited")
    return {"mode":mode,"client":c}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--host",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    client,host=a.client.resolve(),a.host.resolve()
    machine(client,(0x14c,0x10b));machine(host,(0x8664,0x20b))
    cases=[run(client,host,mode) for mode in ("duplex","client_exit","host_exit","wrong_uid")]
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    a.receipt.write_text(json.dumps({"profile":"F07LAB03","cases":cases,
        "actual_mixed_bitness":True,"actual_ldb":False,"player_ready":False},
        indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("IPC1_F07_DUPLEX_LIFECYCLE_PASS requests=64 responses=64 slots=4 zero_payload_replies=21 "
          "positive=1 negative=3 original_ipc_modified=0 actual_ldb=0 player_ready=0")

if __name__=="__main__":
    main()

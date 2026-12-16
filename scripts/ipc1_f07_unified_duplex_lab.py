# SPDX-License-Identifier: MIT
"""Independent oracle for F07LAB04 variable-size duplex + borrowed data."""
import argparse
import json
from pathlib import Path
import secrets
import struct
import subprocess
import uuid
from ipc1_f07_mixed_bitness_lab import machine, require, parse

COUNT=96
CAPACITY=4096
MASK=(1<<64)-1

def oracle(reply):
    h=14695981039346656037
    end=wraps=total=0
    for seq in range(1,COUNT+1):
        if reply and seq%5==0:
            continue
        p=bytearray(struct.pack("<II",0x80000319 if reply else 319,seq))
        for field in (0,1):
            if field:
                p+=struct.pack("<I",seq^0xa55a)
            if seq<=8:
                n=7+seq+field*3
            elif not field:
                n=(3901 if reply else 4801)+(seq%3)*401
            else:
                n=0 if seq%7==0 else (2103 if reply else 3003)+(seq%4)*109
            p+=struct.pack("<I",n)
            p+=bytes((seq*17+field*53+i*31+(i>>4)+(91 if reply else 0))&255
                     for i in range(n))
            p+=bytes((-n)%4)
        total+=len(p)
        words=len(p)//4
        if end%CAPACITY+words>=CAPACITY:
            end+=CAPACITY-end%CAPACITY;wraps+=1
        end+=words
        for b in p:
            h=((h^b)*1099511628211)&MASK
    return dict(hash=h,bytes=total,wraps=wraps,end=end)

def run(client,host,mode):
    name="Local\\IPC1-F07-Unified-"+uuid.uuid4().hex
    gen=secrets.randbits(62)+1
    pp=[]
    try:
        for path,role in ((client,"client"),(host,"host")):
            pp.append(subprocess.Popen([str(path),role,name,str(gen),mode],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        logs=[p.communicate(timeout=30)[0] for p in pp]
        codes=tuple(p.returncode for p in pp)
    finally:
        for p in pp:
            if p.poll() is None:
                p.kill()
                p.communicate()
    print(f"F07_UNIFIED_PAIR mode={mode} codes={codes}\n"+"\n".join(logs),flush=True)
    if mode in ("duplex","lease"):
        require(codes==(0,0),"unified run failed")
        c,h=[parse(log,"UNIFIED_PASS") for log in logs]
        request,response=oracle(False),oracle(True)
        for record,bits,tx,rx,zero in ((c,32,request,response,COUNT//5),
                                       (h,64,response,request,0)):
            require(record["bits"]==bits and record["generation"]==gen,"identity")
            require(record["tx"]==record["rx"]==COUNT,"incomplete")
            for direction,expected in (("tx",tx),("rx",rx)):
                require(all(record[f"{direction}_{k}"]==v for k,v in expected.items()),
                        f"independent {direction} mismatch: {record} vs {expected}")
            require(record["zero"]==zero and record["slot_full"]>=1,"slot/empty result")
            if mode=="lease":
                require(record["held"]>0,"missing actual held borrow")
        require(c["byte_full"]>0 or h["byte_full"]>0,"no byte pressure")
        return {"mode":mode,"client":c,"host":h}
    if mode in ("lease_exit","after_ack_exit"):
        code=41 if mode=="lease_exit" else 42
        ack=0 if mode=="lease_exit" else 1
        require(codes==(13,code),"peer exit not detected")
        c=parse(logs[0],"UNIFIED_PEER_EXIT")
        require(c["req_ack"]==ack and c["rsp_pub"]==c["rsp_ack"]==0,
                "lease/credit confused with reply")
        return {"mode":mode,"client":c}
    require(mode=="wrong_uid" and codes[0]==17 and codes[1] in (12,13),"wrong UID accepted")
    c=parse(logs[0],"UNIFIED_BAD_FRAME")
    require(c["rsp_ack"]==0 and c["rsp_pub"]==4,"wrong UID credited")
    return {"mode":mode,"client":c}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--host",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    c,h=a.client.resolve(),a.host.resolve()
    machine(c,(0x14c,0x10b));machine(h,(0x8664,0x20b))
    cases=[run(c,h,m) for m in ("duplex","lease","lease_exit","after_ack_exit","wrong_uid")]
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    a.receipt.write_text(json.dumps({"profile":"F07LAB04","cases":cases,
      "request_oracle":oracle(False),"response_oracle":oracle(True),
      "actual_mixed_bitness":True,"actual_ldb":False,"player_ready":False},
      indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("IPC1_F07_UNIFIED_DUPLEX_PASS requests=96 responses=96 "
          "positive=2 negative=3 descriptor_slots=4 words_per_direction=4096 "
          "zero_payload_replies=19 original_ipc_modified=0 actual_ldb=0 player_ready=0")

if __name__=="__main__":
    main()

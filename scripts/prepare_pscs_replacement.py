#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Create independent replacement fixtures with frozen production comparators."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from extract_pscs_production_pool import main as extract, ROOT, OUT

CORE=ROOT/"experiments/ipc-3.0/core/stream.h"
MATCHED=ROOT/"work/ipc-full-native"

def once(s,old,new):
    if s.count(old)!=1:raise RuntimeError("replacement seam: "+old[:120])
    return s.replace(old,new,1)

def hybrid():
    extract()
    shutil.copy2(CORE,OUT/"pscs_core.h")
    src=ROOT/"tests/ipc-3.0/hybrid_stream.cpp"
    s=src.read_text(encoding="utf-8")
    s=once(s,'#include "pscs_fixed_stream.h"','#include "pscs_core.h"')
    s=once(s,"using namespace ldb_pscs;","using pscs_core::Lane;")
    s=once(s,"cfg.build[0]^=0x50534335u;","cfg.build[0]^=pscs_core::BuildTag;")
    s=once(s,"FixedWriter w(*forward,sizeof(Wire),batch,128);","pscs_core::StreamWriter w(*forward,batch,128);")
    s=once(s,"Reader replies(*reverse,5000,128);","pscs_core::StreamReader replies(*reverse);")
    s=once(s,'''        check(replies.consume([&](Message& m){
          uint32_t v=0;return m.header.command==5&&m.header.uid==id&&m.scalar(v)&&v==value;
        })==Result::Success,"ordered reply");''','''        replies.consume([&](const pscs_core::Header& h,const uint8_t* p){
          uint32_t v=0;if(h.bytes!=4)return false;
          std::memcpy(&v,p,4);
          return h.opcode==5&&h.lane==Lane::Control&&h.uid==id&&h.object==0&&v==value;
        },1);''')
    s=once(s,"        const uint32_t id=uid++,value=token(tid,index);",
        "        w.flushDue();\n        const uint32_t id=uid++,value=token(tid,index);")
    s=once(s,'''        w.append(id,reinterpret_cast<const uint8_t*>(record.data()));
        if(op!=0)w.flush(); // external and control are semantic boundaries''','''        // Native opcode, object and UID are in the wire header, not duplicated in an envelope.
        if(op==0){
          const uint32_t body[]{index,value,record[3],record[4],record[5]};
          w.append({1,Lane::Scalar,id,tid,sizeof(body)},body);
        }else if(op==1){
          w.append({2,Lane::Upload,id,tid,24},record.data()+2);
        }else{
          const uint32_t body[]{index,value};
          w.append({static_cast<uint16_t>(op+1),Lane::Control,id,tid,sizeof(body)},body);
        }''')
    s=once(s,"Writer replies(*reverse,5000,128);","pscs_core::StreamWriter replies(*reverse,1);")
    s=once(s,"FixedReader r(*forward,sizeof(Wire),128);","pscs_core::StreamReader r(*forward);")
    s=once(s,'''        r.consume([&](uint32_t id,uint32_t seq,const uint8_t* p,uint32_t size){
          Wire a{};if(size!=sizeof(a)||id!=uid||seq!=uid)return false;
          std::memcpy(a.data(),p,sizeof(a));''','''        r.consume([&](const pscs_core::Header& h,const uint8_t* p){
          const uint32_t id=h.uid;
          if(id!=uid||h.opcode<1||h.opcode>4)return false;
          Wire a{};a[0]=h.opcode-1;a[1]=h.object;
          if(h.opcode==1){
            if(h.lane!=Lane::Scalar||h.bytes!=20)return false;
            uint32_t body[5]{};std::memcpy(body,p,sizeof(body));
            a[2]=body[0];a[7]=body[1];a[3]=body[2];a[4]=body[3];a[5]=body[4];
          }else if(h.opcode==2){
            if(h.lane!=Lane::Upload||h.bytes!=24)return false;
            std::memcpy(a.data()+2,p,24);
          }else{
            if(h.lane!=Lane::Control||h.bytes!=8)return false;
            uint32_t body[2]{};std::memcpy(body,p,sizeof(body));
            a[2]=body[0];a[7]=body[1];
          }''')
    s=once(s,'''            auto e=replies.begin(5,0,id,4);
            if(!e.valid()||!e.scalar(value)||e.finish()!=Result::Success)return false;''',
        '''            replies.append({5,Lane::Control,id,0,4},&value);''')
    out=OUT.parent/"replacement_hybrid.cpp";out.write_text(s,encoding="utf-8")
    manifest={x.relative_to(ROOT).as_posix():hashlib.sha256(x.read_bytes()).hexdigest()for x in(src,CORE,out,OUT.parent/"source-manifest.json")}
    (OUT.parent/"replacement-source-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")

def matched():
    subprocess.run([sys.executable,str(ROOT/"scripts/prepare_pscs_matched_commands.py")],cwd=ROOT,check=True)
    shutil.copy2(CORE,MATCHED/"pscs_core.h")
    p=MATCHED/"matched_commands.h";s=p.read_text(encoding="utf-8")
    s=once(s,'#include "pscs_fixed_stream.h"','#include "pscs_core.h"')
    s=once(s,"  using namespace ldb_pscs;","  using namespace pscs_core;")
    s=once(s,"cfg.build[0]^=0x50534334u;","cfg.build[0]^=BuildTag;")
    s=once(s,'''  std::unique_ptr<FixedWriter> w;std::unique_ptr<FixedReader> r;
  if(client)w.reset(new FixedWriter(*ch,sizeof(Words),batch,128));
  else r.reset(new FixedReader(*ch,sizeof(Words),128));''',
        '''  std::unique_ptr<StreamWriter> w;std::unique_ptr<StreamReader> r;
  if(client)w.reset(new StreamWriter(*ch,batch,128));
  else r.reset(new StreamReader(*ch,128));''')
    s=once(s,'''        auto append=[&]{w->append(uid,reinterpret_cast<const uint8_t*>(a.data()));};''',
        '''        auto append=[&]{
          w->flushDue();
          w->append({static_cast<uint16_t>(a[0]),Lane::Scalar,uid,a[1],
            streamSource(a)?16u:8u},a.data()+2);
        };''')
    s=once(s,'''      while(uid<base+n)r->consume([&](uint32_t id,uint32_t seq,const uint8_t* p,uint32_t bytes){
        const auto a=command(uid,mixed);
        if(id!=uid||seq!=uid||bytes!=sizeof(Words)||std::memcmp(p,a.data(),sizeof(Words)))return false;''',
        '''      while(uid<base+n)r->consume([&](const pscs_core::Header& h,const uint8_t* p){
        const auto a=command(uid,mixed);
        const uint32_t bytes=streamSource(a)?16u:8u;
        if(h.uid!=uid||h.opcode!=a[0]||h.object!=a[1]||h.lane!=Lane::Scalar||
           h.bytes!=bytes||std::memcmp(p,a.data()+2,bytes))return false;''')
    s=s.replace('L"fixed-lock"','L"replacement-lock"').replace('L"fixed-spsc"','L"replacement-spsc"')
    p.write_text(s,encoding="utf-8")
    manifest={name:hashlib.sha256((MATCHED/name).read_bytes()).hexdigest()for name in
      ("ipc_transport.cpp","matched_commands.h","pscs_core.h","full-source-manifest.json")}
    (MATCHED/"matched-source-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("phase",choices=("hybrid","matched"))
    {"hybrid":hybrid,"matched":matched}[p.parse_args().phase]()

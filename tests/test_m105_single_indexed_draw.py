# SPDX-License-Identifier: MIT
"""Compile the staged route and use the real mapper, writer and receiver decoder."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import m105_stage_draw_path as draw

BASE = ROOT / "experiments/ipc-3.0/direct-span"
CPP = r'''
#include "m105_source_resource_receipts.h"
#include "m105_pscs_original_uid_receipt.h"
#include <atomic>
#include <cassert>
#include <thread>
#include <vector>
using namespace ldb_m100;
using namespace ldb_m101_callsite;
namespace bridge_util { enum class Result { Success, Failure }; }
using HRESULT=int;
constexpr int E_INVALIDARG=-1,D3DERR_DEVICELOST=-2;
#define FAILED(x) ((x)<0)
using D3DPRIMITIVETYPE=unsigned;
struct Device {
  int calls=0,status=0;
  int DrawIndexedPrimitive(unsigned type,int base,unsigned minV,unsigned n,unsigned start,unsigned count){
    assert(type==4 && base==-1 && minV==0 && n==3 && !start && count==1);
    ++calls;return status;
  }
};
Delivery receive(Device* device,const uint8_t* borrowed,unsigned bytes,const BlockHeader* trusted,
                 unsigned expected,bool requireOriginalUid=true) {
    unsigned capacity=1,done=0,*executed=&done;
    struct ResultSlot {unsigned uid,hresult;} results[1]{};
    auto orderedSource=&expected;
    auto uidAuthority=+[](unsigned* value,uint64_t ordinal,unsigned uid){
      return ordinal==1 && uid==*value;
    };
    @RECEIVER@
    return Delivery::PreflightRejectedNoEffects; // fallback sentinel for this harness
}
@RUNTIME@
void poison(){runtime().faulted=true;}
@MODE@
struct Bridge {
    static inline std::atomic<unsigned> submissions{0};
    static inline bool fail=false;
    static bool healthy(){return true;}
    static bridge_util::Result m105SubmitOriginalTyped(uint64_t session,uint32_t stream,
            uint32_t epoch,const Call* calls,uint32_t count,const TrustedIdentity& id,
            const ResourceAuthority& auth,uint32_t& first,bool*) {
        first=++submissions;
        if(fail)return bridge_util::Result::Failure;
        assert(preflightBatch(calls,count,id,auth)==Result::FastEligible);
        const uint32_t prefix=ldb_m105_provenance::prefixBytes(count);
        @GRANT@
        assert(totalReserve==188 && blockCapacity==120);
        uint8_t bytes[189]{};
        bytes[188]=0xab;
        ldb_m101::Grant g{bytes+prefix,blockCapacity,session,1,1,1,stream,epoch,SupportedCapabilities};
        ldb_m101::Writer w{};
        uint32_t size=0;
        uint8_t reference[120]{};
        auto refGrant=g;
        refGrant.mappedBytes=reference;
        ldb_m101::Writer ref{};
        uint32_t refSize=0;
        assert(ref.begin(refGrant) && appendBatchAuthorized(ref,calls,count,id,auth,&first));
        assert(ref.seal(&refSize) && refSize==120);
        auto& writer=w;
        auto identity=id;
        auto uid=first;
        auto direct=[&](){return @DIRECT@;};
        assert(singleIndexed && w.begin(g));
        identity.deviceEpoch=0;
        assert(!direct());
        identity=id;
        uid=UINT32_MAX;
        assert(!direct());
        uid=first;
        assert(direct() && !direct());
        assert(w.seal(&size) && size==120 && bytes[188]==0xab);
        assert(std::memcmp(reference,bytes+prefix,size)==0);
        ldb_m105_provenance::Envelope e{};
        e.uidCount=count;e.sessionNonce=session;e.streamId=stream;e.deviceEpoch=epoch;
        e.leaseId=1;e.blockSequence=1;e.firstSequence=1;e.blockBytes=size;
        assert(ldb_m105_provenance::writePrefix(bytes,totalReserve,e,&first));
        ldb_m105_provenance::Borrowed b{};
        assert(ldb_m105_provenance::borrow(bytes,totalReserve,4096,session,stream,epoch,1,1,b));
        assert(ldb_m105_provenance::originalUid(b,1,first));
        BlockHeader h{};std::memcpy(&h,b.block,sizeof(h));
        DecodedBatch decoded{};
        assert(decodeOnce(b.block,b.blockBytes,h,decoded)==Delivery::Accepted);
        assert(decoded.count==1 && decoded.records[0].uid==first);
        Device dev;
        assert(receive(&dev,b.block,size,&h,first+1)==Delivery::PreflightRejectedNoEffects);
        assert(receive(&dev,b.block,size,&h,first,false)==Delivery::PreflightRejectedNoEffects);
        assert(!dev.calls && receive(&dev,b.block,size,&h,first)==Delivery::Accepted);
        dev.status=-2;
        assert(receive(&dev,b.block,size,&h,first)==Delivery::DeviceLost);
        dev.status=-1;
        assert(receive(&dev,b.block,size,&h,first)==Delivery::PartialExecutionStopNoReplay);
        bytes[187]^=1;
        assert(receive(&dev,b.block,size,&h,first)==Delivery::PreflightRejectedNoEffects);
        assert(dev.calls==3);
        assert(decodeOnce(b.block,b.blockBytes,h,decoded)!=Delivery::Accepted);
        return bridge_util::Result::Success;
    }
};
@ROUTE@
int main(){
    auto& s=runtime();
    s.enabled=true;s.identity={1,7,1,1,true};
    auto send=[](unsigned type,unsigned vertices,unsigned count,bool reply=false){
        uint32_t uid=0;
        auto r=originalIndexedDraw<Bridge>(7,type,-1,0,vertices,0,count,reply,&uid);
        assert((r==IndexedDrawRoute::OriginalTypedPublished)==(uid!=0));
        return r;
    };
    assert(configureOriginalDrawMode(0));
    assert(send(4,3,1)==IndexedDrawRoute::LegacyBeforePublish);
    assert(configureOriginalDrawMode(1));
    send(5,3,1);send(4,0,1);send(4,3,0);send(4,3,1,true);
    assert(!Bridge::submissions && !s.oneShotDrawClaimed);
    std::vector<std::thread> threads;
    for(int i=0;i<12;++i)threads.emplace_back([&]{send(4,3,1);});
    for(auto& t:threads)t.join();
    assert(Bridge::submissions==1);
    ++s.identity.deviceEpoch;
    assert(configureOriginalDrawMode(1));
    send(4,3,1);send(4,3,1);
    assert(Bridge::submissions==2);
    assert(configureOriginalDrawMode(2));
    for(int i=0;i<4096;++i)send(4,3,1);
    assert(Bridge::submissions==4098);
    Bridge::fail=true;
    assert(send(4,3,1)==IndexedDrawRoute::StopNoReplay);
    assert(send(4,3,1)==IndexedDrawRoute::StopNoReplay && Bridge::submissions==4099);
}
'''


class DrawPath(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "requires g++")
    def test_staged_route(self):
        src=draw.client((BASE/"m105_original_client_resource_callsites.h").read_text())
        cpp=CPP.replace("@RUNTIME@",src[src.index("using Identity="):src.index("// An attached")])
        cpp=cpp.replace("@MODE@",src[src.index("inline bool configureOriginalDrawMode"):src.index("inline bool makeOriginalControlHint")])
        cpp=cpp.replace("@ROUTE@",src[src.index("enum class IndexedDrawRoute"):src.index("inline bool originalResetMustStop")])
        cpp=cpp.replace("@GRANT@",draw.GRANT).replace("@DIRECT@",draw.DIRECT)
        rx=draw.receiver((BASE/"m103_dxvk_receiver.cpp").read_text())
        cpp=cpp.replace("@RECEIVER@",rx[rx.index("  DecodedBatch decoded{};"):rx.index("  ScopedPins pins(provider);")])
        host=draw.host_adapter((BASE/"m105_host_dxvk_v2_adapter.h").read_text())
        self.assertIn("return consumeBounded<1>",host)
        self.assertIn("return consumeBounded<ldb_m100::MaxRecords>",host)
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/"test"
            subprocess.run(["g++","-std=c++17","-O2","-pthread","-I",str(BASE),"-x","c++","-","-o",str(exe)],
                           input=cpp,text=True,check=True)
            subprocess.run([str(exe)],check=True,timeout=15)

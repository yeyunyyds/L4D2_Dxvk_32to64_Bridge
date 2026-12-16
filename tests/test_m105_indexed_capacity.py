# SPDX-License-Identifier: MIT
"""Exercise both staged tables with sparse IDs, colliding buckets and Reset."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from m105_stage_resource_capacity import CAPACITY, INDEX, client, host
from m105_m_stage_host_device_fifo_exit_witness import FLAG, patch_ledger

BASE = ROOT/'experiments/ipc-3.0/direct-span'
CPP = r'''
#include "m105_host_source_lifecycle_receipts.h"
#include "m105_source_resource_receipts.h"
#include <cassert>
#include <cstring>
using namespace ldb_m105_host_lifecycle;
using namespace ldb_m105;
using namespace ldb_m100;
static unsigned adds;
static Receipt sent;
constexpr unsigned limit=65536;
static Ledger<limit> ledger;
static ldb_m105_source::Receipts<limit> client;
static unsigned objects[limit];
int main() {
    DeviceKey d{1,1,3,7};
    ldb_m101_callsite::TrustedIdentity id{1,7,1,3,true};
    ResourceApi api{};
    api.onRegister=[](void*,const DeviceKey&,const ResourceToken&,void*){++adds;return true;};
    api.onRetire=[](void*,const DeviceKey&,const ResourceToken&){return true;};
    api.resolveAndPin=[](void*,const DeviceKey&,const ResourceToken&,PinnedResource*){return false;};
    api.releasePin=[](void*,const DeviceKey&,PinnedResource*){};
    api.verifyOriginalUid=[](void*,const DeviceKey&,uint64_t a,uint32_t b){return a==b;};
    ReplyLane reply{nullptr,[](void*,const Receipt& r){sent=r;return true;}};
    Negotiated n{Abi,0,SupportedCapabilities,SupportedCapabilities,
                 SupportedCapabilities,CanonicalM100V1Fingerprint,true,true,true};
    assert(client.start(id) && ledger.install(d,api,reply,n));
    constexpr auto kind=Kind::IndexBuffer;
    auto add=[&](unsigned key,unsigned uid){
        if(!ledger.created(d,key,kind,&objects[(uid-1)%limit],uid,uid))return false;
        return client.confirmedCreate(id,key,kind,sent.token,true);
    };
    ResourceToken a{},b{};
    // 1 and 65536 collide in the mixed source-ID index.
    for(unsigned i=1;i<=limit;++i)assert(add(i,i));
    assert(adds==limit && !add(90001,limit+1) && adds==limit);
    assert(!std::strcmp(ledger.m105LastRejection(),"no-slot"));
    for(unsigned i=1;i<=limit;++i){
        assert(ledger.current(d,i,&a) && client.lookup(id,i,kind,&b));
        assert(a.slot==i && b.slot==i && a.generation==b.generation);
    }
    assert(!client.confirmedCreate(id,90000,kind,b,true));
    assert(client.beginRetire(id,limit,b));
    assert(!client.lookup(id,limit,kind,&a));
    assert(!client.freezeForHostEpochRevocation(id,true,true));
    assert(!client.confirmedCreate(id,limit,kind,b,true));
    assert(ledger.retired(d,limit,70000,70000));
    assert(client.confirmedRetire(id,limit,b,true));
    assert(add(90000,70001));
    assert(client.lookup(id,90000,kind,&a) && a.slot==limit && a.generation==2);
    assert(!client.beginRetire(id,90000,b));
    assert(client.lookup(id,1,kind,&a));
    assert(client.freezeForHostEpochRevocation(id,true,true));
    assert(!client.lookup(id,1,kind,&a));
    assert(client.acknowledgeHostEpochRevocation(id,true,true));
    assert(client.finishAfterBackendReset(id,true,true));
    assert(client.start(id) && !client.lookup(id,1,kind,&a));
    assert(ledger.revokeLiveForAuthenticatedReset(d,true,true)==Ledger<limit>::EpochRevocation::AllRetired);
    assert(ledger.clearAfterDrain());
    assert(ledger.install(d,api,reply,n) && add(1,70002));
}
'''


class Capacity(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'), 'needs g++')
    def test_indexed_pair(self):
        self.assertEqual(CAPACITY,65536)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            shutil.copy(INDEX,path)
            h='m105_host_source_lifecycle_receipts.h'
            c='m105_source_resource_receipts.h'
            (path/h).write_text(host(patch_ledger((BASE/'m105_s3_lost_overlay'/h).read_text())))
            (path/c).write_text(client((BASE/c).read_text()))
            (path/'check.cpp').write_text(CPP)
            subprocess.run(['g++','-std=c++17','-O2','-I',str(BASE),f'-D{FLAG}=1',
                            'check.cpp','-o','check'],cwd=tmp,check=True)
            subprocess.run([str(path/'check')],cwd=tmp,check=True,timeout=15)

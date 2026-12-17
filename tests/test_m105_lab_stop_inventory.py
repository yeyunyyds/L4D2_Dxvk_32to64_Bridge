# SPDX-License-Identifier: MIT
"""Linux offline regression for the exact staged Host ledger, using stub callbacks."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from scripts.m105_m_stage_host_device_fifo_exit_witness import patch_ledger, FLAG

BASE = Path(__file__).resolve().parents[1] / "experiments/ipc-3.0/direct-span"
HEADER = "m105_host_source_lifecycle_receipts.h"
CPP = r'''
#include "m105_host_source_lifecycle_receipts.h"
#include <cassert>
#include <cstring>
using namespace ldb_m105_host_lifecycle;
using namespace ldb_m105;
using namespace ldb_m100;
static unsigned adds, replies;
int main() {
    DeviceKey d{0x12345678abcdef00ULL,1,3,0x54321};
    ResourceApi api{};
    api.onRegister = [](void*, const DeviceKey&, const ResourceToken&, void*) { ++adds; return true; };
    api.onRetire = [](void*, const DeviceKey&, const ResourceToken& t) {
        return t.slot==1 && t.generation==1;
    };
    api.resolveAndPin = [](void*, const DeviceKey&, const ResourceToken&, PinnedResource*) { return false; };
    api.releasePin = [](void*, const DeviceKey&, PinnedResource*) {};
    api.verifyOriginalUid = [](void*, const DeviceKey&, uint64_t ordinal, uint32_t uid) {
        return ordinal==uid;
    };
    ReplyLane reply{nullptr, [](void*, const Receipt&) { ++replies; return true; }};
    Negotiated n{Abi,0,SupportedCapabilities,SupportedCapabilities,
                 SupportedCapabilities,CanonicalM100V1Fingerprint,true,true,true};
    static Ledger<4096> ledger;
    static unsigned objects[4097];
    assert(ledger.install(d,api,reply,n));
    auto create = [&](unsigned id, unsigned uid) {
        return ledger.created(d,id,Kind::Texture2D,&objects[id-1],uid,uid);
    };
    for(unsigned i=1;i<=4096;++i) assert(create(i,i));
    assert(!create(4097,4097));
#if LDB_M105_DEVICE_QUEUE_EXIT_REASON_LAB
    uint32_t live=0,poison=0,capacity=0;
    ledger.m105StopInventory(live,poison,capacity);
    assert(live==4096 && !poison && capacity==4096);
    assert(!std::strcmp(ledger.m105LastRejection(),"no-slot"));
#endif
    assert(!create(1,4098));
#if LDB_M105_DEVICE_QUEUE_EXIT_REASON_LAB
    assert(!std::strcmp(ledger.m105LastRejection(),"duplicate-live"));
#endif
    assert(replies==4096 && adds==4096);
    assert(ledger.retired(d,1,4099,4099));
    assert(create(4097,4100));
    ResourceToken token{};
    assert(ledger.current(d,4097,&token) && token.slot==1 && token.generation==2);
}
'''


class Inventory(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "requires g++")
    def test_capacity_and_reuse(self):
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / "ledger.cpp"
            src.write_text(CPP, encoding="utf-8")
            header = (BASE / "m105_s3_lost_overlay" / HEADER).read_text(encoding="utf-8")
            (src.parent / HEADER).write_text(patch_ledger(header), encoding="utf-8")
            exe = src.with_suffix(".exe")
            for flag in (0, 1):
                with self.subTest(flag=flag):
                    subprocess.run(["g++", "-std=c++17", "-O2", "-I", str(BASE),
                                    f"-D{FLAG}={flag}", str(src), "-o", str(exe)], check=True)
                    subprocess.run([str(exe)], check=True, timeout=15)

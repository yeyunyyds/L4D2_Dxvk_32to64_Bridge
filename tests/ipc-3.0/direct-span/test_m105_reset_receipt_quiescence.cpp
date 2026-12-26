// SPDX-License-Identifier: MIT
// Strict local M105 original Client Reset preflight. Source-only: passing
// this DOES NOT establish original FIFO or Host S3 COM quiescence.
#include "../../../experiments/ipc-3.0/direct-span/m105_source_resource_receipts.h"
#include <cstdio>
#include <stdexcept>
using ldb_m105_source::Receipts;
using ldb_m100::ResourceToken;
using ldb_m100::Kind;
using ldb_m101_callsite::TrustedIdentity;
static void ck(bool ok,const char* message) {
  if(!ok)throw std::runtime_error(message);
}
int main() {
  try {
    const TrustedIdentity dev{0x90123ULL,0x100u,7,2,true};
    const TrustedIdentity next{0x90123ULL,0x100u,7,3,true};
    Receipts<3> r;
    ck(!r.quiescent(),"unarmed table must not prove Reset");
    ck(r.start(dev) && r.quiescent(),"empty verified source table is locally drained");
    const ResourceToken vb{1,1,2,uint16_t(Kind::VertexBuffer),0};
    const ResourceToken ib{2,1,2,uint16_t(Kind::IndexBuffer),0};
    ck(r.confirmedCreate(dev,100,Kind::VertexBuffer,vb,true),
       "actual Host registered VB receipt");
    ck(!r.quiescent(),"live source VB must block Reset even if no typed Draw");
    ck(r.confirmedCreate(dev,101,Kind::IndexBuffer,ib,true),
       "second resource in original epoch");
    ck(r.beginRetire(dev,100,vb),"source begins VB retire under original lock");
    ck(!r.quiescent(),"unacknowledged tombstone blocks Reset");
    ck(r.confirmedRetire(dev,100,vb,true),"Host verified VB retirement");
    ck(!r.quiescent(),"second live resource still blocks Reset");
    ck(r.beginRetire(dev,101,ib),"second resource enters retiring");
    ck(!r.quiescent(),"pending original Host receipt blocks Reset");
    ck(!r.confirmedRetire(next,101,ib,true),
       "future deviceEpoch cannot retire current original token");
    ck(!r.quiescent(),"foreign epoch reply must not clear tombstone");
    ck(r.confirmedRetire(dev,101,ib,true) && r.quiescent(),
       "all original Host retire replies acknowledged locally");
    r.reset(); // caller must INDEPENDENTLY have confirmed Host drain.
    ck(!r.quiescent(),"cleared receipts are unarmed, not proof of new epoch");
    ck(r.start(next) && r.quiescent(),
       "fresh epoch starts empty only after external Reset protocol");
    ck(!r.confirmedCreate(next,100,Kind::VertexBuffer,vb,true),
       "old-epoch token must not enter new source epoch");
    std::puts("M105_ORIGINAL_SOURCE_RESET_RECEIPT_QUIESCENCE_PASS "
              "live=blocked tombstone=blocked wrong_epoch=blocked new_epoch=empty "
              "host_and_fifo_still_required=1");
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"M105_ORIGINAL_SOURCE_RESET_RECEIPT_FAIL %s\n",e.what());
    return 1;
  }
}

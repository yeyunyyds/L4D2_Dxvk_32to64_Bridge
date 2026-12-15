#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage bounded same-original-writer live coverage on the exact #172 source."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".deps/dxvk-remix/bridge/src"
DEST=BASE/"util/ipc_full"
UTIL=BASE/"util/util_bridgecommand.h"
HEADER=ROOT/"experiments/ipc-3.0/direct-span/m105_s2_live_draw_coverage.h"
PREV=ROOT/"work/m105-s2-native-draw-accepted.json"
OUT=ROOT/"work/m105-s2-live-draw-coverage.json"
GUARD="#if defined(LDB_M105_S2_WRITER_EPOCH_COUNTERS) && LDB_M105_S2_WRITER_EPOCH_COUNTERS && defined(LDB_M105_S2_NATIVE_DRAW_COUNTERS) && LDB_M105_S2_NATIVE_DRAW_COUNTERS && defined(LDB_M105_S2_LIVE_COVERAGE) && LDB_M105_S2_LIVE_COVERAGE"
NATIVE="""      ldb_m105_s2::originalNativeDrawEpoch().note(
        uint64_t(object),uid,c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive,ok);"""
TYPED="      if(note==ldb_m105_s2::PublicationNote::Sample) {"
METHOD=r'''  static void m105S2LogCombinedLive(uint32_t uid) noexcept {
    const auto s=ldb_m105_s2::liveDrawCoverage(
      ldb_m105_s2::originalNativeDrawEpoch(),
      ldb_m105_s2::originalWriterEpochPublications(),uid);
    try {
      Logger::info("M105_S2_DRAW_LIVE_SOURCE session="+
        std::to_string(s.native.key.session)+" source="+
        std::to_string(s.native.key.source)+" stream="+
        std::to_string(s.native.key.stream)+" epoch="+
        std::to_string(s.native.key.epoch)+" start_uid="+
        std::to_string(s.native.startUid)+" cut_uid="+
        std::to_string(s.cutUid)+" typed_published="+
        std::to_string(s.typed.count)+" native_indexed_accepted="+
        std::to_string(s.native.indexed)+" native_nonindexed_accepted="+
        std::to_string(s.native.nonindexed)+" valid="+
        std::to_string(uint32_t(s.valid))+
        " terminal=0 scope=scalar_indexed_nonindexed");
    } catch (...) { /* observation only */ }
  }
'''
def sha(b): return hashlib.sha256(b).hexdigest()
def once(s,a,b):
    if s.count(a)!=1: raise ValueError("live source anchor drift: "+a[:100])
    return s.replace(a,b,1)
def patch(s):
    anchor='#include "ipc_full/m105_s2_native_draw_epoch.h"'
    s=once(s,anchor,anchor+'\n'+GUARD+'\n#include "ipc_full/m105_s2_live_draw_coverage.h"\n#endif')
    anchor="  template<size_t N>\n  static Result submitNativeScalar("
    s=once(s,anchor,GUARD+"\n"+METHOD+"#endif\n"+anchor)
    native_replacement="""      {
        const bool sample=ldb_m105_s2::originalNativeDrawEpoch().note(
          uint64_t(object),uid,c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive,ok);
"""+GUARD+"""
        if(sample)m105S2LogCombinedLive(uid);
#else
        (void)sample;
#endif
      }"""
    s=once(s,NATIVE,native_replacement)
    s=once(s,TYPED,TYPED+"\n"+GUARD+"\n        m105S2LogCombinedLive(first);\n#endif")
    return s
def main():
    p=json.loads(PREV.read_text("utf-8"))
    u=UTIL.read_bytes()
    if (p.get("schema")!="ldb.m105.s2.native-draw-accepted-source.v1"
        or p.get("game_run") is not False
        or p["source_sha256"][UTIL.name]["after"]!=sha(u)
        or (DEST/HEADER.name).exists() or OUT.exists()):
        raise ValueError("not exact prepared #172 source")
    for name in ("m105_s2_native_draw_epoch.h","m105_s2_writer_epoch_publications.h"):
        canonical=ROOT/"experiments/ipc-3.0/direct-span"/name
        if (DEST/name).read_bytes()!=canonical.read_bytes():
            raise ValueError("live observer staged header drift: "+name)
    a=patch(u.decode("utf-8")).encode("utf-8")
    h=HEADER.read_bytes()
    (DEST/HEADER.name).write_bytes(h);UTIL.write_bytes(a)
    OUT.write_text(json.dumps({
      "schema":"ldb.m105.s2.live-draw-coverage-source.v1",
      "source_sha256":{UTIL.name:{"before":sha(u),"after":sha(a)},HEADER.name:sha(h)},
      "same_writer_cut":True,"sampled_routes_only":True,
      "full_draw_denominator":False,"terminal":False,"new_locks":0,
      "new_ipc":0,"default_off":True,"game_run":False
    },sort_keys=True,indent=2)+"\n","utf-8")
    print("S2_M105_LIVE_DRAW_COVERAGE_SOURCE_STAGED terminal=0 game=0")
if __name__=="__main__":
    main()

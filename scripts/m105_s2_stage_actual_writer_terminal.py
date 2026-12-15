#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-locked lab-only Client32 publication ledger and verified old-drain cut."""
import hashlib
import json
from pathlib import Path
from m105_s2_generate_writer_epoch_publication_candidate import generate

ROOT=Path(__file__).resolve().parents[1]
CANON=ROOT/"experiments/ipc-3.0/direct-span"
BASE=ROOT/".deps/dxvk-remix/bridge/src"
DEST=BASE/"util/ipc_full"
UTIL=BASE/"util/util_bridgecommand.h"
OLD=DEST/"m105_original_create_device_client.h"
COUNTER=CANON/"m105_s2_writer_epoch_publications.h"
TYPED=CANON/"m105_original_typed_bridge_methods.inl"
PREV=ROOT/"work/m105-m-client32-true-next-fffd-sender-source.json"
OUT=ROOT/"work/m105-s2-actual-writer-terminal.json"
GUARD="#if defined(LDB_M105_S2_WRITER_EPOCH_COUNTERS) && LDB_M105_S2_WRITER_EPOCH_COUNTERS"
ACK_CALLBACK="""            return ldb_m105_client_lifecycle::
                originalResetHostEpochRevokedAfterAck();"""
CUT=r'''            const bool m105OldSourceRevoked=ldb_m105_client_lifecycle::
                originalResetHostEpochRevokedAfterAck();
#if defined(LDB_M105_S2_WRITER_EPOCH_COUNTERS) && LDB_M105_S2_WRITER_EPOCH_COUNTERS
            if(m105OldSourceRevoked) {
              ldb_m105_s2::PublishedWindow cut{};
              const bool captured=ldb_m105_s2::originalWriterEpochPublications()
                .closeAtVerifiedDrain(
                  {oldHostKey.sessionNonce,uint64_t(exactOriginalX86Device),
                   oldHostKey.streamId,oldHostKey.deviceEpoch},reservedUid,cut);
              // Original 72B ACK verified; old typed publisher still sealed.
              // This is a source cut, not a GPU completion or S4 terminal row.
              try {
                Logger::info("M105_S2_WRITER_PUBLISHED_OLD_DRAIN session="+
                  std::to_string(oldHostKey.sessionNonce)+" source="+
                  std::to_string(exactOriginalX86Device)+" stream="+
                  std::to_string(oldHostKey.streamId)+" epoch="+
                  std::to_string(oldHostKey.deviceEpoch)+" drain_uid="+
                  std::to_string(reservedUid)+" count="+
                  std::to_string(cut.count)+" first_uid="+
                  std::to_string(cut.firstUid)+" last_uid="+
                  std::to_string(cut.lastUid)+" source_cut="+
                  std::to_string(uint32_t(captured))+" terminal=0");
              } catch (...) { /* observation failure never changes ACK result */ }
            }
#endif
            return m105OldSourceRevoked;'''
def sha(b): return hashlib.sha256(b).hexdigest()
def once(s,a,b):
    if s.count(a)!=1: raise ValueError("source anchor drift: "+a[:80])
    return s.replace(a,b,1)
def patch_util(s,typed):
    canonical=typed.decode("utf-8")
    candidate=generate(typed).decode("utf-8")
    # Later M overlays may have changed unrelated original functions; the
    # typed method itself must still be byte-exact to the reviewed snippet.
    s=once(s,canonical,candidate)
    anchor='#include "ipc_full/m101_d3d9_typed_mapper.h"'
    return once(s,anchor,anchor+"\n"+GUARD+
                '\n#include "ipc_full/m105_s2_writer_epoch_publications.h"\n#endif')
def patch_old(s):
    if not s.index("ldb_m105_reset::verifyAccept(")<s.index("m105FinishOriginalResetAfterAck(")<s.index(ACK_CALLBACK):
        raise ValueError("ACK/callback ordering drift")
    return once(s,ACK_CALLBACK,CUT)
def main():
    prev=json.loads(PREV.read_text("utf-8"))
    u=UTIL.read_bytes().replace(b"\r\n",b"\n")
    old=OLD.read_bytes().replace(b"\r\n",b"\n")
    if (prev.get("schema")!="ldb.m105.m.original-client32-next-fffd-sender-compiled-uninvoked.v1"
        or prev.get("game_executed") is not False
        or prev.get("real_original_second_offer_method_called_by_game") is not False
        or prev.get("source_sha256",{}).get("existing_original_0xfffd_client_header")!=sha(old)
        or (DEST/COUNTER.name).exists() or OUT.exists()):
        raise ValueError("not exact M #162 prepared original Client32")
    typed=TYPED.read_bytes().replace(b"\r\n",b"\n")
    a=patch_util(u.decode("utf-8"),typed).encode("utf-8")
    b=patch_old(old.decode("utf-8")).encode("utf-8")
    c=COUNTER.read_bytes()
    (DEST/COUNTER.name).write_bytes(c)
    UTIL.write_bytes(a)
    OLD.write_bytes(b)
    OUT.write_text(json.dumps({
      "schema":"ldb.m105.s2.actual-writer-publication-terminal-source.v1",
      "source_success_only":True,"old_drain_callback_under_original_writer_lock":True,
      "requires_verified_old_uid72_ack":True,"source_cut_not_gpu_completion":True,
      "new_locks":0,"new_ipc":0,"default_off":True,"game_run":False,
      "all_draw_apis_covered":False,"legacy_actual_send_proven":False,
      "s4_terminal_snapshot_proven":False,"fps_proven":False,
      "source_sha256":{"util_bridgecommand.h":{"before":sha(u),"after":sha(a)},
        OLD.name:{"before":sha(old),"after":sha(b)},COUNTER.name:sha(c)}
    },indent=2,sort_keys=True)+"\n","utf-8")
    print("S2_M105_ACTUAL_WRITER_PUBLICATION_SOURCE_CUT_STAGED no_game=1")
if __name__=="__main__":
    main()

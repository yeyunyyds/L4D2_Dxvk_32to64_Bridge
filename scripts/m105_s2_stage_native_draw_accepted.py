#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opt-in original C53 Native Draw admission observer; compose after #169."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".deps/dxvk-remix/bridge/src"
DEST=BASE/"util/ipc_full"
UTIL=BASE/"util/util_bridgecommand.h"
OLD=DEST/"m105_original_create_device_client.h"
NEW=DEST/"m105_m_original_client_next_fffd_sender.h"
HEADER=ROOT/"experiments/ipc-3.0/direct-span/m105_s2_native_draw_epoch.h"
PREV=ROOT/"work/m105-s2-actual-writer-terminal.json"
OUT=ROOT/"work/m105-s2-native-draw-accepted.json"
GUARD="#if defined(LDB_M105_S2_NATIVE_DRAW_COUNTERS) && LDB_M105_S2_NATIVE_DRAW_COUNTERS"
def sha(b): return hashlib.sha256(b).hexdigest()
def once(s,a,b):
    if s.count(a)!=1: raise ValueError("native Draw source anchor drift: "+a[:100])
    return s.replace(a,b,1)
def patch_util(s):
    start=s.index("static Result submitNativeScalar(")
    end=s.index("return ok?Result::Success:Result::Failure;",start)
    body=s[start:end]
    checks=("lock.lock();","admitTypedPublicationUnderWriterLock()","ok=q->submitNative(",
            "++s_cmdUID;++s_cmdCounter;s_commandOwned=false;")
    indexes=[body.index(x) for x in checks]
    if indexes!=sorted(indexes) or any(body.count(x)!=1 for x in checks):
        raise ValueError("C53 actual native admission order drift")
    hook=r'''
#if defined(LDB_M105_S2_NATIVE_DRAW_COUNTERS) && LDB_M105_S2_NATIVE_DRAW_COUNTERS
    if(c==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
       c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive)
      ldb_m105_s2::originalNativeDrawEpoch().note(
        uint64_t(object),uid,c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive,ok);
#endif
    '''
    s=s[:end]+hook+s[end:]
    anchor='#include "ipc_full/m105_s2_writer_epoch_publications.h"'
    return once(s,anchor,anchor+'\n'+GUARD+
                '\n#include "ipc_full/m105_s2_native_draw_epoch.h"\n#endif')
def patch_arm(s,identity):
    anchor=("return actualUid!=UINT32_MAX && actualOrdinal!=UINT64_MAX &&\n"
            +("             " if identity=="id" else "             ")
            +"ldb_m105_client_lifecycle::arm(")
    # Preserve the existing callback's short-circuit check and arm result,
    # allowing formatting differences only in indentation and line wrapping.
    import re
    pattern=(r"return actualUid!=UINT32_MAX && actualOrdinal!=UINT64_MAX &&\s*"
             r"ldb_m105_client_lifecycle::arm\(\s*"+identity+
             r",true,trusted\.hostDeviceId\);")
    matches=list(re.finditer(pattern,s))
    if len(matches)!=1: raise ValueError("authenticated source arm anchor drift")
    m=matches[0]
    if s.index("m105CommitSourceArmAtOriginalWriterFence(")>m.start():
        raise ValueError("arm outside original writer fence")
    replacement=m.group(0).replace("return ","const bool m105NativeDrawArmed=",1)+r'''
#if defined(LDB_M105_S2_WRITER_EPOCH_COUNTERS) && LDB_M105_S2_WRITER_EPOCH_COUNTERS && defined(LDB_M105_S2_NATIVE_DRAW_COUNTERS) && LDB_M105_S2_NATIVE_DRAW_COUNTERS
         if(m105NativeDrawArmed)
           (void)ldb_m105_s2::originalNativeDrawEpoch().begin(
             {trusted.sessionNonce,uint64_t(exactOriginalX86Device),
              trusted.streamId,trusted.deviceEpoch},actualUid);
#endif
         return m105NativeDrawArmed;'''
    return s[:m.start()]+replacement+s[m.end():]
def patch_old(s):
    s=patch_arm(s,"source")
    anchor="              // Original 72B ACK verified; old typed publisher still sealed."
    return once(s,anchor,r'''#if defined(LDB_M105_S2_NATIVE_DRAW_COUNTERS) && LDB_M105_S2_NATIVE_DRAW_COUNTERS
              ldb_m105_s2::NativeDrawCut nativeCut{};
              const bool nativeValid=ldb_m105_s2::originalNativeDrawEpoch().close(
                {oldHostKey.sessionNonce,uint64_t(exactOriginalX86Device),
                 oldHostKey.streamId,oldHostKey.deviceEpoch},reservedUid,nativeCut);
              try {
                Logger::info("M105_S2_NATIVE_DRAW_OLD_DRAIN session="+
                  std::to_string(oldHostKey.sessionNonce)+" source="+
                  std::to_string(exactOriginalX86Device)+" stream="+
                  std::to_string(oldHostKey.streamId)+" epoch="+
                  std::to_string(oldHostKey.deviceEpoch)+" drain_uid="+
                  std::to_string(reservedUid)+" start_uid="+
                  std::to_string(nativeCut.startUid)+" indexed_accepted="+
                  std::to_string(nativeCut.indexed)+" nonindexed_accepted="+
                  std::to_string(nativeCut.nonindexed)+" source_cut="+
                  std::to_string(uint32_t(nativeValid))+" terminal=0");
              } catch (...) { /* observer only */ }
#endif
'''+anchor)
def main():
    prev=json.loads(PREV.read_text("utf-8"))
    u=UTIL.read_bytes();o=OLD.read_bytes();n=NEW.read_bytes()
    if (prev.get("schema")!="ldb.m105.s2.actual-writer-publication-terminal-source.v1"
        or prev.get("game_run") is not False
        or prev["source_sha256"][UTIL.name]["after"]!=sha(u)
        or prev["source_sha256"][OLD.name]["after"]!=sha(o)
        or (DEST/HEADER.name).exists() or OUT.exists()):
        raise ValueError("not exact prepared #169 source cut")
    m=json.loads((ROOT/"work/m105-m-client32-true-next-fffd-sender-source.json").read_text("utf-8"))
    if m["source_sha256"]["new_sender_header"]!=sha(n):
        raise ValueError("next sender source drift")
    a=patch_util(u.decode("utf-8")).encode("utf-8")
    b=patch_old(o.decode("utf-8")).encode("utf-8")
    c=patch_arm(n.decode("utf-8"),"id").encode("utf-8")
    h=HEADER.read_bytes()
    (DEST/HEADER.name).write_bytes(h)
    UTIL.write_bytes(a);OLD.write_bytes(b);NEW.write_bytes(c)
    OUT.write_text(json.dumps({
      "schema":"ldb.m105.s2.native-draw-accepted-source.v1",
      "source_sha256":{UTIL.name:{"before":sha(u),"after":sha(a)},
        OLD.name:{"before":sha(o),"after":sha(b)},
        NEW.name:{"before":sha(n),"after":sha(c)},HEADER.name:sha(h)},
      "native_acceptance_not_individual_fifo_publish":True,
      "authenticated_epoch_only":True,"full_draw_denominator":False,
      "new_locks":0,"new_ipc":0,"default_off":True,"game_run":False
    },sort_keys=True,indent=2)+"\n","utf-8")
    print("S2_M105_NATIVE_DRAW_ACCEPTED_SOURCE_STAGED no_game=1")
if __name__=="__main__":
    main()

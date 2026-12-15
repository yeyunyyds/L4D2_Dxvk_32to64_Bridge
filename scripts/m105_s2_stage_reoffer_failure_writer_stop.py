#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opt-in prepared C53 Client failure fence after genuine M #180 reoffer.

Not a result=5 fix. Only terminal failed reoffer paths close the same original
DeviceBridge writer gate. The successful path and shipping defaults stay intact.
"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".deps/dxvk-remix/bridge/src"
UTIL=BASE/"util/util_bridgecommand.h"
DEVICE=BASE/"client/d3d9_device.cpp"
PREV=ROOT/"work/m105-m-real-client32-reset-resetex-next-fffd-lab-callsite.json"
OUT=ROOT/"work/m105-s2-reoffer-failure-writer-stop.json"
GUARD="#if defined(LDB_M105_S2_REOFFER_FAILURE_WRITER_STOP_LAB) && LDB_M105_S2_REOFFER_FAILURE_WRITER_STOP_LAB"
ANCHOR="  template<class SourceQuiescence>\n  static bool m105SealOriginalWriterForReset("
FAIL="""        if(!m105NextOriginalRearmOk) {
          m_resetState.failTransport();
          ldb_m105_client_lifecycle::poison();
        }"""
HELPER=r'''  // Only called on terminal post-reset reoffer failure, outside the
  // original Command and reply lifetimes. No Host wait or new IPC.
  static bool m105StopOriginalWriterAfterReofferFailure() {
    if(!std::is_same<BridgeId,::BridgeId::Device>::value ||
       !s_pWriterChannel)return false;
    // Never fail a terminal fence merely because ANOTHER thread currently
    // owns a Command. Taking the original mutex waits until its publication
    // completes, then irrevocably closes all new original admissions.
    // The Reset callback is outside any Command/response ownership.
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    // The old backend success reopened this gate for implicit Link/Offer.
    // Source Runtime may already be disarmed and identity cleared.
    // Poison the whole original Device FIFO, including ordinary handles.
    m105OriginalResetWriterBarrier().poison();
    // A Command ownership anomaly is separately a failure. Still keep the
    // barrier poisoned; never reopen on this diagnostic failure.
    const bool unexpectedOwner=s_commandOwned ||
      s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire);
    return !unexpectedOwner &&
      m105OriginalResetWriterBarrier().state()==
        ldb_m105_reset::OriginalSourceWriterBarrier::State::Poisoned;
  }
'''
def sha(b): return hashlib.sha256(b).hexdigest()
def once(s,a,b):
    if s.count(a)!=1: raise ValueError("source anchor drift: "+a[:90])
    return s.replace(a,b,1)
def patch_util(s):
    for token in ("m105AdmitOriginalCommandUnderWriterLock(",
                  "m105-reset-native-publisher-sealed",
                  "m105OriginalResetWriterBarrier()",
                  "admitTypedPublicationUnderWriterLock()"):
        if token not in s: raise ValueError("original writer admission missing: "+token)
    if "m105StopOriginalWriterAfterReofferFailure(" in s:
        raise ValueError("duplicate terminal writer fence")
    return once(s,ANCHOR,GUARD+"\n"+HELPER+"#endif\n"+ANCHOR)
def patch_device(s):
    for method in ("Reset","ResetEx"):
        anchor="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::%s("%method
        if s.count(anchor)!=1: raise ValueError("original Reset method drift")
        a=s.index(anchor); b=s.find("template<bool EnableSync>",a+len(anchor))
        if b<0: raise ValueError("original Reset method bound missing")
        section=s[a:b]
        if (section.count("requestNextEpochOnOriginalQueue<DeviceBridge>(")!=1 or
            section.count("M105_M_REAL_CLIENT32_POSTRESET_NEXT_FFFD_CALLED_EXPLICIT_LAB")!=1 or
            section.count(FAIL)!=1):
            raise ValueError("not real M #180 reoffer failure branch")
        if section.index("requestNextEpochOnOriginalQueue<DeviceBridge>(")>section.index(FAIL):
            raise ValueError("terminal branch before reoffer")
        replacement=FAIL.replace("          ldb_m105_client_lifecycle::poison();",
          "          ldb_m105_client_lifecycle::poison();\n"+GUARD+r'''
          const bool m105TerminalWriterStopped=
              DeviceBridge::m105StopOriginalWriterAfterReofferFailure();
          Logger::info("M105_S2_REOFFER_FAILED_WRITER_STOP method='''+method+r''' stopped="+
            std::to_string(uint32_t(m105TerminalWriterStopped))+
            " runtime_faulted=1 reset_transport_failed=1");
#endif''')
        section=once(section,FAIL,replacement)
        s=s[:a]+section+s[b:]
    if s.count("DeviceBridge::m105StopOriginalWriterAfterReofferFailure()")!=2:
        raise ValueError("both original Reset paths must be fenced")
    return s
def main():
    p=json.loads(PREV.read_text("utf-8"))
    d=DEVICE.read_bytes();u=UTIL.read_bytes()
    if (p.get("schema")!="ldb.m105.m.original-C53-Client32-Reset-ResetEx-real-next-fffd-lab-gated.v1"
        or p.get("real_game_executed") is not False
        or p["source_sha256"]["original_client_cpp_after"]!=sha(d) or OUT.exists()):
        raise ValueError("not exact prepared #180 source")
    a=patch_util(u.decode("utf-8")).encode("utf-8")
    b=patch_device(d.decode("utf-8")).encode("utf-8")
    UTIL.write_bytes(a);DEVICE.write_bytes(b)
    OUT.write_text(json.dumps({
      "schema":"ldb.m105.s2.actual-client-reoffer-failure-writer-stop.v1",
      "failure_only":True,"new_hotpath_lock":False,
      "new_ipc":0,"default_off":True,"host_result5_fix":False,
      "game_run":False,"fps_proven":False,
      "source_sha256":{"util_bridgecommand.h":{"before":sha(u),"after":sha(a)},
                       "d3d9_device.cpp":{"before":sha(d),"after":sha(b)}}
    },indent=2,sort_keys=True)+"\n","utf-8")
    print("S2_M105_ACTUAL_CLIENT_REOFFER_FAILURE_WRITER_STOP_STAGED no_game=1")
if __name__=="__main__":
    main()

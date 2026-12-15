#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Install ONLY opt-in Host M105 original-queue-head V2 hook in a disposable
source-locked Native+C53 prepared tree, after the M105 Typed Client overlay.
No Host Endpoint/game resource lifecycle is auto-registered or default-enabled.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL, once
SRC=ROOT/"experiments/ipc-3.0/direct-span"
DEST=UTIL/"ipc_full"
HOST=UTIL.parent/"server/main.cpp"
CLIENT=UTIL/"util_bridgecommand.h"
ORIGINAL=ROOT/"work/ipc-full-build.json"
TYPED=ROOT/"work/m105-source-typed-bridge-overlay.json"
OUT=ROOT/"work/m105-host-original-head-v2-overlay.json"
NEW={
 "m105_host_ordered_v2_runtime.h":"cc9d9e477477a2a308955477cc37555b25be3669",
 "m105_host_source_lifecycle_receipts.h":"5df4c923e2d6b3e59ec518b7f3bd7a060cb29f6b",
 "m105_original_lifecycle_reply_wire.h":"70a24703efb3869cff1bed98ca2b144d2f7b0887",
 "m105_original_host_head_probe.inl":"4dededd6e9e694ae33744031ed62451c51e40fb4",
}
COPY=(
 "m100_host_handoff.h",
 "m105_integration_seam.h",
 "m103_dxvk_receiver.h",
 "m105_dxvk_uid_v2.h",
 "m105_host_dxvk_v2_adapter.h",
 "m105_host_original_queue_dxvk_dispatch.h",
 "m105_host_ordered_v2_runtime.h",
 "m105_host_source_lifecycle_receipts.h",
 "m105_original_lifecycle_reply_wire.h",
)
def sha(b):return hashlib.sha256(b).hexdigest()
def gitblob(b):
 return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def main():
 old=json.loads(ORIGINAL.read_text("utf-8"))
 typed=json.loads(TYPED.read_text("utf-8"))
 if old["variant"]!="pscs-native-c53-dxvk-shared-host" or not typed["original_writer_mutex_and_uid"] or typed["host_dispatch_connected"]:
  raise RuntimeError("M105 Host requires source-locked exact Native+C53+Typed staging")
 key=HOST.relative_to(ROOT).as_posix()
 oldHost=HOST.read_bytes()
 if sha(oldHost)!=old["source_hashes"][key]:
  raise RuntimeError("Host source drift after C53")
 keyC=CLIENT.relative_to(ROOT).as_posix()
 oldClient=CLIENT.read_bytes()
 if sha(oldClient)!=typed["source_sha"][keyC]["after"]:
  raise RuntimeError("original Client typed staging drift")
 probe=(SRC/"m105_original_host_head_probe.inl").read_bytes().replace(b"\r\n",b"\n")
 runtime=(SRC/"m105_host_ordered_v2_runtime.h").read_bytes().replace(b"\r\n",b"\n")
 if gitblob(probe)!=NEW["m105_original_host_head_probe.inl"] or gitblob(runtime)!=NEW["m105_host_ordered_v2_runtime.h"]:
  raise RuntimeError("M105 host contract drift")
 # Append the Host-only probe INSIDE original DeviceBridge specialization.
 client=once(oldClient.decode("utf-8"),
             "// The original x64 DeviceBridge reader remains the only legal queue owner.",
             probe.decode("utf-8")+"\n// The original x64 DeviceBridge reader remains the only legal queue owner.")
 CLIENT.write_text(client,encoding="utf-8",newline="\n")
 # Add the original-queue gate before original Native/generic dispatch.
 host=once(oldHost.decode("utf-8"),'#include <windows.h>',
    '#include <windows.h>\n'
    '// Independent M105 Host dispatch. Not inside the optional C46/C50/C53\n'
    '// macros, which are disabled by default in actual Native+C53 Bridge.\n'
    '#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK\n'
    '#include "ipc_full/m105_host_ordered_v2_runtime.h"\n#endif')
 host=once(host,
    "  while (!done && DeviceBridge::waitForCommand() == Result::Success) {\n#if !defined(_DEBUG) && !defined(DEBUGOPT)",
    """  while (!done && DeviceBridge::waitForCommand() == Result::Success) {
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
    // Original UploadPool 0xfffe marker has no ordinary D3D9 equivalent.
    // The queue-head has already been acquired by original waitForCommand.
    if(DeviceBridge::m105OriginalHeadReady()) {
      if(!ldb_m105_host_runtime::consumeOriginalHead<DeviceBridge>()) {
        done=true;break; // faulted; never pass marker to scalar replay
      }
      // This fires once on the first truly accepted original game M100
      // block, *after* the same real Host reader owns the FIFO head and
      // the official DXVK261 V2 receiver has returned Accepted.
      // No per-Draw diagnostic formatting or source-code disclosure.
      if(auto* m105Proof=ldb_m105_host_runtime::active().load(
           std::memory_order_acquire)) {
        if(m105Proof->accepted==1)
          Logger::info("M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED");
      }
      continue; // original finishRead/credit/ACK already occurred
    }
#endif
#if !defined(_DEBUG) && !defined(DEBUGOPT)""")
 HOST.write_text(host,encoding="utf-8",newline="\n")
 changes={
   key:{"before":sha(oldHost),"after":sha(HOST.read_bytes())},
   keyC:{"before":sha(oldClient),"after":sha(CLIENT.read_bytes())},
 }
 # Existing original M100 + UID headers stay unchanged.
 for name in COPY:
  target=DEST/name
  if target.exists():raise RuntimeError("M105 Host dependency duplicate "+name)
  data=(SRC/name).read_bytes().replace(b"\r\n",b"\n")
  if name in NEW and gitblob(data)!=NEW[name]:
   raise RuntimeError("Host runtime SHA drift "+name)
  target.write_bytes(data)
  changes[target.relative_to(ROOT).as_posix()]={"before":None,"after":sha(data)}
 OUT.parent.mkdir(parents=True,exist_ok=True)
 OUT.write_text(json.dumps({
   "schema":"ldb.ipc3.m105.original-host-queue-v2-default-off.v1",
   "original_queued_reader":True,
   "new_queue_count":0,
   "host_opcode_body_scans":0,
   "host_scalar_fallback_after_publish":False,
   "original_upload_pool_credit":True,
   "host_v2_binding_required_before_publication":True,
   "host_v2_binding_in_game":False,
   "game_resource_lifecycle_registered":False,
   "runtime_compiled_by_default":False,
   "gameplay_benchmark_supported":False,
   "source_sha":changes,
   "host_probe_git_blob":NEW["m105_original_host_head_probe.inl"],
   "host_runtime_git_blob":NEW["m105_host_ordered_v2_runtime.h"],
 },indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print("M105_HOST_ORIGINAL_QUEUE_HEAD_V2_SOURCE_STAGED_PASS default_off=1 no_scalar_replay=1 endpoint_unbound=1")
if __name__=="__main__":main()

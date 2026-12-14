# SPDX-License-Identifier: MIT
"""IPC1 outer callsite ABI adapter; NEVER edits original NVIDIA seven IPC files.

This intentionally does not emulate newer Bridge Command::finish(), healthy(),
faultChannel(), C19 Native, or PSCS. Build must fail on unresolved semantics.
"""
from pathlib import Path
import argparse, json, re
from prepare_ipc1_nvidia_original import PINNED, assert_bytes

UPSTREAM_SEVEN={"bridge/src/util/"+n for n in PINNED}
API_SCOPE="ldb_c32::ApiEntryScope _ipcApiEntry; "
def adapt(source:Path)->dict:
 source=source.resolve()
 assert_bytes(source)
 modified={}
 for p in sorted((source/"bridge/src").rglob("*")):
  if not p.is_file() or p.suffix not in (".cpp",".h"):continue
  rel=p.relative_to(source).as_posix()
  if rel in UPSTREAM_SEVEN:continue
  raw=p.read_bytes()
  try: old=raw.decode("utf-8")
  except UnicodeDecodeError:continue
  new=old
  # The original NVIDIA Bridge ABI defines a plain bool, not the later
  # LDB atomic flag. Restore exact type only in outer LDB declarations.
  new=new.replace("std::atomic<bool> gbBridgeRunning", "bool gbBridgeRunning")
  new=re.sub(r"\bgbBridgeRunning\.load\(std::memory_order_acquire\)",
             "gbBridgeRunning",new)
  new=re.sub(r"\bgbBridgeRunning\.store\(false,\s*std::memory_order_release\)",
             "gbBridgeRunning = false",new)
  # Source baseline used to transitively include diagnostic declarations
  # from LDB's modified util_bridgecommand.h. With the genuine NVIDIA
  # header restored, include the same independent diagnostics explicitly
  # at their OWNER sites, not by patching original transport.
  diagnostics={
   "bridge/src/client/d3d9_lss.h":("data_diagnostics.h",),
   "bridge/src/server/main.cpp":("data_diagnostics.h","exception_diagnostics.h"),
   "bridge/src/server/module_processing.cpp":
       ("data_diagnostics.h","exception_diagnostics.h"),
  }
  if rel in diagnostics:
   headers="".join('#include "'+h+'"\n' for h in diagnostics[rel]
                   if '#include "'+h+'"' not in new)
   if headers:
    match=re.search(r"^#include\s",new,re.M)
    if not match:raise RuntimeError("Missing include anchor in "+rel)
    new=new[:match.start()]+headers+new[match.start():]
  # Original NVIDIA Command publishes from its DESTRUCTOR, not
  # LDB's later finish(). Check the real original transport fault flag
  # AFTER the scope/destructor, preserving publication ordering.
  if rel in ("bridge/src/client/retention_runtime.h",
             "bridge/src/client/pageblock_runtime.h"):
   original="if (command.finish() != Result::Success) { return D3DERR_DEVICELOST; } }"
   if original not in new:
    raise RuntimeError("IPC1 command destructor adapter source drift: "+rel)
   new=new.replace(original,
      "} if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }")
  # The genuine NVIDIA Bridge exposes only the original running flag;
  # source callers must not assume LDB's later C32/PSCS health methods.
  # This reuses ORIGINAL failure policy, not a fake always-healthy stub.
  new=new.replace("DeviceBridge::healthy()", "gbBridgeRunning")
  new=new.replace("ModuleBridge::healthy()", "gbBridgeRunning")
  new=new.replace("DeviceBridge::faultChannel()", "(gbBridgeRunning = false)")
  # Original NVIDIA has no later DeviceBridge::reportFault(). Host
  # resource errors must remain terminal: record original LDB exception
  # diagnostics and disable the genuine upstream running flag.
  if rel=="bridge/src/server/main.cpp":
   helper_anchor="bool gbBridgeRunning { true };"
   if helper_anchor not in new or "DeviceBridge::reportFault(" not in new:
    raise RuntimeError("IPC1 original Host fault hook source drift")
   helper=(
    "\\nstatic inline void ipc1S2HostFault(const char* reason, "
    "uint32_t cmd, uint32_t uid) {\\n"
    "  bridge_exception::recordFault(reason, cmd, uid);\\n"
    "  gbBridgeRunning = false; // never manufacture a successful ACK\\n"
    "}\\n"
   )
   new=new.replace(helper_anchor,helper_anchor+helper,1)
   new=new.replace("DeviceBridge::reportFault(","ipc1S2HostFault(")
  # C32's ApiEntryScope was a later optimization's internal diagnostic
  # and cannot be resurrected from PR6 inside the IPC1 control arm.
  new=new.replace(API_SCOPE, "")
  if new!=old:
   p.write_bytes(new.encode("utf-8"))
   modified[rel]={
     "old_size":len(raw),"new_size":len(new.encode("utf-8")),
     "c32_scope_removed":old.count(API_SCOPE)-new.count(API_SCOPE),
     "original_bool_abi_restored":
       old.count("std::atomic<bool> gbBridgeRunning")-
       new.count("std::atomic<bool> gbBridgeRunning"),
     "atomic_reads_reverted":
       old.count("gbBridgeRunning.load(std::memory_order_acquire)")-
       new.count("gbBridgeRunning.load(std::memory_order_acquire)")
   }
 assert_bytes(source)
 if sum(x["c32_scope_removed"] for x in modified.values())<1:
  raise RuntimeError("No C32 ApiEntryScope macro found; source drift")
 if sum(x["original_bool_abi_restored"] for x in modified.values())<1:
  raise RuntimeError("No later LDB atomic running declaration found")
 result={"compat_phase":"minimal-outer-ABI", "transport_seven_unchanged":True,
         "changed_outer_files":modified,
         "unresolved_on_purpose":["Command.finish","Bridge.healthy",
             "Bridge.faultChannel","extra waitForCommand parameters",
             "later native/PSCS source entrypoints"]}
 print("IPC1_S2_OUTER_ABI_ADAPTER_PASS",json.dumps(result,sort_keys=True))
 return result

if __name__=="__main__":
 a=argparse.ArgumentParser()
 a.add_argument("--source",type=Path,required=True)
 args=a.parse_args()
 adapted=adapt(args.source)
 target=Path("work/ipc1-s2-outer-abi.json")
 target.parent.mkdir(parents=True,exist_ok=True)
 target.write_text(json.dumps(adapted,indent=2,sort_keys=True)+"\n")

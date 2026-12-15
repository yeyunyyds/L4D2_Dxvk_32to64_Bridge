# SPDX-License-Identifier: MIT
"""IPC1 outer callsite ABI adapter; NEVER edits original NVIDIA seven IPC files.

This intentionally does not emulate newer Bridge Command::finish(), healthy(),
faultChannel(), C19 Native, or PSCS. Build must fail on unresolved semantics.
"""
from pathlib import Path
import argparse, hashlib, json, re, subprocess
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
   "bridge/src/client/lockable_buffer.h":("data_diagnostics.h",),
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
  # Newer LDB uses the C19 buildIdentity diagnostic variable, which is
  # not part of the original NVIDIA data or command wire schema. Keep
  # original version logging, never create a fake C19 namespace.
  if rel in ("bridge/src/client/d3d9_lss.cpp",
             "bridge/src/server/main.cpp"):
   new=new.replace("bridge_data::buildIdentity = BRIDGE_VERSION;",
                   "/* original IPC1: no C19 buildIdentity */")
  # The original Bridge header did not provide the later fork's
  # transitive data-diagnostics declarations. Explicitly include this
  # independent diagnostic header only for outer callers that use it.
  if "l4d2_data::" in new and '#include "data_diagnostics.h"' not in new:
   include_at=re.search(r"^#include\s",new,re.M)
   if not include_at:raise RuntimeError("No diagnostics include site: "+rel)
   new=new[:include_at.start()]+'#include "data_diagnostics.h"\n'+new[include_at.start():]
  # Retain the later outer callsite's specific catch syntax without
  # importing its newer transport exception implementation. NVIDIA
  # itself does not throw this type; Host can still throw it explicitly
  # when it detects malformed Lock data. This is a TYPE shim only.
  if "BridgeReadFailure" in new:
   support='#include "ipc1_s2_original_outer_compat.h"'
   if support not in new:
    match=re.search(r"^#include\s",new,re.M)
    if not match:raise RuntimeError("IPC1 catch include anchor missing: "+rel)
    new=new[:match.start()]+support+"\n"+new[match.start():]
  # NVIDIA's original waitForCommand uses parameter two as the actual
  # timeout (five arguments); preserve the LDB opt-in timeout value.
  if rel=="bridge/src/client/d3d9_device_base.cpp":
   oldcall="Commands::Bridge_Response, 0, nullptr, true, currentUID, createDeviceTimeout)"
   if oldcall not in new:raise RuntimeError("original wait ABI drift")
   new=new.replace(oldcall,
       "Commands::Bridge_Response, createDeviceTimeout, nullptr, true, currentUID)")
  if rel=="bridge/src/client/d3d9_device.cpp":
   old_reset_wait=(
    "GlobalOptions::getCommandTimeout(), nullptr, true, uid, 300000)"
   )
   if new.count(old_reset_wait)!=1:
    raise RuntimeError("IPC1 original Reset response 6-arg wait ABI drift")
   # In original NVIDIA the second argument is the actual timeout, not
   # a later separate maxTimeout. Keep the intended 300-second bound.
   new=new.replace(old_reset_wait,"300000, nullptr, true, uid)")
  if rel=="bridge/src/client/readback_recovery.h":
   # The original source publishes its Command on destructor, so never
   # test publication in a still-live Command scope.
   original_failure="""      if (command.finish() != Result::Success) {
        failure(id, repeat, "request-submit", D3DERR_DEVICELOST, "IPC-channel-failed"); c.enabled = false; break;
      }"""
   if new.count(original_failure)!=1:
    raise RuntimeError("IPC1 readback source finish pattern drift")
   new=new.replace(original_failure,
       "      // IPC1: original Command publishes when this scope ends.")
   scope_end="""    }
    const DWORD wait = recovered.wait(20000);"""
   if new.count(scope_end)!=1:
    raise RuntimeError("IPC1 readback post-publication boundary drift")
   new=new.replace(scope_end,
      """    }
    if (!gbBridgeRunning) {
      failure(id, repeat, "request-submit", D3DERR_DEVICELOST, "IPC-channel-failed");
      c.enabled = false; break;
    }
    const DWORD wait = recovered.wait(20000);""")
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
    "\nstatic inline void ipc1S2HostFault(const char* reason, "
    "uint32_t cmd, uint32_t uid) {\n"
    "  bridge_exception::recordFault(reason, cmd, uid);\n"
    "  gbBridgeRunning = false; // never manufacture a successful ACK\n"
    "}\n"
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
 # This Host helper performs a D3D9 readback, then constructs ONE
 # original Bridge_Response by destructor. LDB's later Command::abort
 # cannot be faithfully adapted: throwing while a live original Command
 # unwinds its destructor and can publish partial/corrupt payload.
 # Restore the exact original whole helper instead; recorded as a
 # functional regression/confound (ATI rows diagnostics no longer present).
 original_helper=subprocess.check_output(
   ["git","show","HEAD:bridge/src/server/main.cpp"],cwd=source,text=True)
 return_marker="HRESULT ReturnSurfaceDataToClient("
 finish_marker="\ntemplate<typename T>\nstatic bool dumpLeakedObjects("
 current_helper_path=source/"bridge/src/server/main.cpp"
 current_helper=current_helper_path.read_text(encoding="utf-8")
 def extract_helper(txt):
  start=txt.find(return_marker)
  if start<0 or txt.count(return_marker)!=1:
   raise RuntimeError("Original response helper start ambiguous")
  end=txt.find(finish_marker,start)
  if end<0:raise RuntimeError("Original response helper end missing")
  return txt[start:end]
 baseline_helper=extract_helper(original_helper)
 selected_helper=extract_helper(current_helper)
 current_helper=current_helper.replace(selected_helper,baseline_helper,1)
 current_helper_path.write_text(current_helper,encoding="utf-8",newline="\n")
 return_helper_sha=hashlib.sha256(baseline_helper.encode("utf-8")).hexdigest()
 # Restore the original D3D9 Surface UnlockRect sender as one unit.
 # This removes C19's four-argument constructor and abort/finish while
 # preserving the original field/blob wire consumed by upstream Host.
 # The later HRESULT interface is retained by an explicit result return.
 surface_path=source/"bridge/src/client/d3d9_surface.cpp"
 surface_text=surface_path.read_text(encoding="utf-8")
 surface_original=subprocess.check_output(
   ["git","show","HEAD:bridge/src/client/d3d9_surface.cpp"],cwd=source,text=True)
 surface_old_anchor="HRESULT Direct3DSurface9_LSS::sendDataToServer("
 surface_git_anchor="void Direct3DSurface9_LSS::sendDataToServer("
 surface_end="\nstd::tuple<size_t, size_t> Direct3DSurface9_LSS::getRectDimensions("
 def extract_function(txt,begin):
  if txt.count(begin)!=1:raise RuntimeError("IPC1 Surface sender ambiguous: "+begin)
  start=txt.index(begin)
  end=txt.find(surface_end,start)
  if end<0:raise RuntimeError("IPC1 Surface sender end missing")
  return txt[start:end]
 replaced_surface=extract_function(surface_text,surface_old_anchor)
 original_surface=extract_function(surface_original,surface_git_anchor)
 if "ClientMessage c(" not in original_surface:
  raise RuntimeError("Original Surface sender lacks real ClientMessage")
 surface_function=original_surface.replace(
   surface_git_anchor,surface_old_anchor,1)
 # LDB's outer surface class changed this method to non-const when it
 # introduced retention/mapping bookkeeping. Match the actual declared
 # signature; the original *wire body* remains unaltered.
 upstream_signature="sendDataToServer(const LockInfo& lockInfo) const {"
 if surface_function.count(upstream_signature)!=1:
  raise RuntimeError("IPC1 Surface original const signature drift")
 surface_function=surface_function.replace(
   upstream_signature,"sendDataToServer(const LockInfo& lockInfo) {",1)
 end_brace=surface_function.rfind("\n}")
 if end_brace<0:raise RuntimeError("Original Surface sender end brace missing")
 surface_function=surface_function[:end_brace]+(
   "\n  return gbBridgeRunning ? S_OK : D3DERR_DEVICELOST;"
 )+surface_function[end_brace:]
 surface_text=surface_text.replace(replaced_surface,surface_function,1)
 surface_path.write_text(surface_text,encoding="utf-8",newline="\n")
 surface_sender_sha=hashlib.sha256(original_surface.encode("utf-8")).hexdigest()
 # Original Client Present is published on Command destructor. Keep the
 # existing LDB fail-closed outcome but check only after the scope.
 chain_path=source/"bridge/src/client/d3d9_swapchain.cpp"
 chain=chain_path.read_text(encoding="utf-8")
 present_finish="    if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\n"
 present_boundary="  }\n\n  extern HRESULT syncOnPresent();"
 if chain.count(present_finish)!=1 or chain.count(present_boundary)!=1:
  raise RuntimeError("Original Present publish scope drift")
 chain=chain.replace(present_finish,"",1)
 chain=chain.replace(present_boundary,
    "  }\n  if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }\n\n"
    "  extern HRESULT syncOnPresent();",1)
 chain_path.write_text(chain,encoding="utf-8",newline="\n")
 # C53 original Command has no abort() or finish(); validate Volume
 # upload row traversal BEFORE entering the original publishing scope.
 # If the same deterministic row walk ever unexpectedly fails after
 # Command started, terminate without unwinding/publishing a partial UID.
 volume_path=source/"bridge/src/client/d3d9_volume.cpp"
 volume=volume_path.read_text(encoding="utf-8")
 volume_begin="""    m_dataTrace.upload(layout.bytes);
    ClientMessage c(Commands::IDirect3DVolume9_UnlockBox, getId());"""
 volume_pref="""    m_dataTrace.upload(layout.bytes);
    if (!l4d2_volume::visitRows(lockedVolume.pBits, lockedVolume.RowPitch,
        lockedVolume.SlicePitch, layout,
        [](const uint8_t*, uint32_t) {})) {
      return D3DERR_INVALIDCALL; // Before original Command constructor
    }
    ClientMessage c(Commands::IDirect3DVolume9_UnlockBox, getId());"""
 if volume.count(volume_begin)!=1:
  raise RuntimeError("IPC1 Volume preflight source drift")
 volume=volume.replace(volume_begin,volume_pref,1)
 volume_bad="if (!layoutValid) { c.abort(); return D3DERR_INVALIDCALL; }"
 volume_finish="if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }"
 if volume.count(volume_bad)!=1 or volume.count(volume_finish)!=1:
  raise RuntimeError("IPC1 Volume later command finish/abort source drift")
 volume=volume.replace(volume_bad,
   "if (!layoutValid) { std::abort(); /* no incomplete original UID publication */ }",1)
 volume=volume.replace(volume_finish,
   "// NVIDIA original Command publishes on destruction.",1)
 if '#include <cstdlib>' not in volume:
  loc=re.search(r"^#include\s",volume,re.M)
  if not loc:raise RuntimeError("IPC1 Volume std::abort include missing")
  volume=volume[:loc.start()]+"#include <cstdlib>\n"+volume[loc.start():]
 volume_path.write_text(volume,encoding="utf-8",newline="\n")
 # Restore exactly eight transport-facing ORIGINAL Host switch handlers
 # from the pinned NVIDIA upstream Git tree. They are non-transport FILES,
 # but later LDB changes in these case bodies parse C19 packet layouts,
 # hold PSCS read pins and assume a non-original get_packet<> API.
 # Keep all other v1.3.8 Host application adaptation untouched.
 original_host=subprocess.check_output(
   ["git","show","HEAD:bridge/src/server/main.cpp"],cwd=source,text=True)
 host=source/"bridge/src/server/main.cpp"
 changed_host=host.read_text(encoding="utf-8")
 cases=(
   "IDirect3DDevice9Ex_SetStreamSource",
   "IDirect3DDevice9Ex_SetIndices",
   "IDirect3DVertexBuffer9_Destroy",
   "IDirect3DVertexBuffer9_Lock",
   "IDirect3DVertexBuffer9_Unlock",
   "IDirect3DIndexBuffer9_Destroy",
   "IDirect3DIndexBuffer9_Lock",
   "IDirect3DIndexBuffer9_Unlock",
 )
 restored={}
 def original_case(text,name):
  anchor="      case "+name+":"
  if text.count(anchor)!=1:
   raise RuntimeError("Original Host switch case missing/duplicate: "+name)
  start=text.index(anchor)
  next_case=re.search(r"^      (?:case |default:)",text[start+len(anchor):],re.M)
  if not next_case:raise RuntimeError("Original Host case terminator missing: "+name)
  end=start+len(anchor)+next_case.start()
  return text[start:end]
 for opcode in cases:
  clean=original_case(original_host,opcode)
  old=original_case(changed_host,opcode)
  changed_host=changed_host.replace(old,clean,1)
  restored[opcode]=hashlib.sha256(clean.encode("utf-8")).hexdigest()
 # CRITICAL original IPC1 outer migration completeness: the later LDB
 # transport replaced Host-owned reader credit with its own IPC2 mechanism,
 # deleting the original main.cpp post-command block. Restoring only seven
 # transport files leaves the writer waiting for a credit nobody returns.
 # Restore the WHOLE exact upstream block, at its original location before
 # end_read_data(), not a new/fixed semaphore policy.
 credit_start="    *DeviceBridge::getReaderChannel().serverDataPos = DeviceBridge::get_data_pos();\n"
 credit_end="    const auto count = DeviceBridge::end_read_data();"
 credit_decl="bool gOverwriteConditionAlreadyActive = false;"
 if original_host.count(credit_start)!=1 or original_host.count(credit_end)!=1:
  raise RuntimeError("original Host reader credit anchor drift")
 ca=original_host.index(credit_start)
 ce=original_host.index(credit_end,ca)
 credit=original_host[ca:ce]
 for required in ("clientDataExpectedPos", "serverResetPosRequired",
                  "dataSemaphore->release(1)", "gOverwriteConditionAlreadyActive"):
  if required not in credit:
   raise RuntimeError("incomplete upstream Host reader credit block: "+required)
 if changed_host.count(credit_end)!=1 or credit_start in changed_host:
  raise RuntimeError("expected absent Host credit block or destination drift")
 if original_host.count(credit_decl)!=1 or changed_host.count(credit_decl)!=1:
  raise RuntimeError("original Host credit state declaration missing or ambiguous")
 changed_host=changed_host.replace(credit_end,credit+credit_end,1)
 if changed_host.count(credit)!=1 or changed_host.count(credit_start)!=1:
  raise RuntimeError("original Host credit block restoration verification failed")
 host_credit_sha=hashlib.sha256(credit.encode("utf-8")).hexdigest()
 restored["original_post_command_reader_credit"]=host_credit_sha
 print("IPC1_S2_ORIGINAL_HOST_READER_CREDIT_RESTORED source_exact=1 "
       "algorithm_changed=0 seven_transport_files_unchanged=1 sha256="+host_credit_sha,
       flush=True)
 if "DeviceBridge::get_packet<" in changed_host:
  raise RuntimeError("C19 get_packet still present outside original restored cases")
 host.write_text(changed_host,encoding="utf-8",newline="\n")
 # Restore ORIGINAL NVIDIA Client serialization, matching the upstream
 # Host switch handler set. Audit every exact transplanted region by SHA.
 # This intentionally removes later C19 Packet/PSCS and dedup optimizations
 # from these methods; these are PERFORMANCE confounds, not pure ABI shims.
 client_methods={
  "bridge/src/client/d3d9_device.cpp":(
   ("#define SetShaderConst(", "\n\nextern NamedSemaphore*"),
   ("template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::SetStreamSource(", "\ntemplate<bool EnableSync>"),
   ("template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::SetIndices(", "\ntemplate<bool EnableSync>"),
   ("template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::EndStateBlock(", "\ntemplate<bool EnableSync>"),
  ),
  "bridge/src/client/d3d9_query.cpp":(
   ("HRESULT Direct3DQuery9_LSS::Issue(", "\nHRESULT Direct3DQuery9_LSS::GetData("),
   ("HRESULT Direct3DQuery9_LSS::GetData(", None),
  ),
 }
 restored_client={}
 for rel,regions in client_methods.items():
  original=subprocess.check_output(
    ["git","show","HEAD:"+rel],cwd=source,text=True)
  target=source/rel
  current=target.read_text(encoding="utf-8")
  for begin,ending in regions:
   def span(text):
    if text.count(begin)!=1:
     raise RuntimeError("Original Client method anchor missing/duplicate: "+rel+" "+begin)
    start=text.index(begin)
    if ending is None: end=len(text)
    else:
     end=text.find(ending,start+len(begin))
     if end<0:raise RuntimeError("Missing Client region ending: "+rel+" "+ending)
    return start,end
   os,oe=span(original)
   cs,ce=span(current)
   piece=original[os:oe]
   current=current[:cs]+piece+current[ce:]
   restored_client[rel+"::"+begin.split("(")[0]]=hashlib.sha256(
     piece.encode("utf-8")).hexdigest()
  target.write_text(current,encoding="utf-8",newline="\n")
 # Restore the original Unlock serializer in place but retain LDB's
 # HRESULT public method signature and mapped-shadow lifetime cleanup.
 # Preserve the original 4-word / blob order for VB/IB Host readers.
 lock_path=source/"bridge/src/client/lockable_buffer.h"
 lock_text=lock_path.read_text(encoding="utf-8")
 marker_start="        if (m_bUseSharedHeap || m_optimizedLock) {"
 marker_end="\n      }\n      if (lockInfo.discardedBufferId"
 if lock_text.count(marker_start)!=1:raise RuntimeError("Unlock C19 source drift")
 a=lock_text.index(marker_start)
 e=lock_text.index(marker_end,a)
 replacement="""        ClientMessage c(UnlockCmd, getId(), cmdFlags);
        c.send_many(offset, size, lockInfo.flags);
        if (m_bUseSharedHeap) {
          c.send_data(lockInfo.bufferId);
        } else if (m_optimizedLock) {
          const uint32_t dataOffset = static_cast<uint32_t*>(ptr) -
            DeviceBridge::getWriterChannel().get_data_ptr();
          c.send_data(dataOffset);
        } else {
          c.send_data(size, ptr);
        }"""
 lock_text=lock_text[:a]+replacement+lock_text[e:]
 # The original Command destructor, not finish, publishes the Lock header.
 # Keep the diagnostic mapped view alive until the original send completes.
 old_lock_finish="if (c.finish() != Result::Success) { *ppbData = nullptr; return D3DERR_DEVICELOST; }"
 if lock_text.count(old_lock_finish)!=1:
  raise RuntimeError("Optimized Lock finish adapter source drift")
 lock_text=lock_text.replace(old_lock_finish,"// Original NVIDIA Command destructor publishes after this scope.")
 lock_path.write_text(lock_text,encoding="utf-8",newline="\n")
 restored_client["bridge/src/client/lockable_buffer.h::original_unlock_wire"] = hashlib.sha256(
   replacement.encode("utf-8")).hexdigest()
 # Validate the actually prepared C32↔Host64 matched legacy payload
 # layout; no later direct packet constructor may remain in the Client.
 # This is source compatibility, NOT live x86→x64 IPC runtime proof.
 client_root=source/"bridge/src/client"
 c19_calls=[]
 for candidate in client_root.rglob("*"):
  if candidate.suffix not in (".cpp",".h"):continue
  raw=candidate.read_text(encoding="utf-8",errors="replace")
  if "bridge_data::fields(" in raw or "bridge_data::payload(" in raw:
   c19_calls.append(str(candidate.relative_to(source)))
 if c19_calls:raise RuntimeError("C19 serializer still in IPC1 Client: "+str(c19_calls))
 for label in ("d3d9_device.cpp::", "d3d9_query.cpp::", "lockable_buffer.h::"):
  if not any(label in k for k in restored_client):
   raise RuntimeError("IPC1 expected original Client serialization absent: "+label)
 assert_bytes(source)
 # A type-only outer shim is never injected into the original seven.
 shim=source/"bridge/src/util/ipc1_s2_original_outer_compat.h"
 shim.write_text("// SPDX-License-Identifier: MIT\n#pragma once\n"
                 "// Original NVIDIA does not throw this later LDB exception.\n"
                 "struct BridgeReadFailure {};\n",encoding="utf-8")
 assert_bytes(source)
 if sum(x["c32_scope_removed"] for x in modified.values())<1:
  raise RuntimeError("No C32 ApiEntryScope macro found; source drift")
 if sum(x["original_bool_abi_restored"] for x in modified.values())<1:
  raise RuntimeError("No later LDB atomic running declaration found")
 result={"compat_phase":"minimal-outer-ABI", "transport_seven_unchanged":True,
         "changed_outer_files":modified,
         "restored_original_host_switch_cases":restored,
         "restored_original_readback_response_sha256":return_helper_sha,
         "restored_original_surface_sender_sha256":surface_sender_sha,
         "restored_original_client_methods":restored_client,
         "legacy_client_c19_constructor_count":len(c19_calls),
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

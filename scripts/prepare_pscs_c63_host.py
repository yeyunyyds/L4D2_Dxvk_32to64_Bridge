#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C63 opt-in real x64 Host Unlock batching, after C53 before build freeze.

This is an independent source-locked overlay on a disposable prepared public
Bridge tree. The original x86 wire format, original fallback path, default
runtime behavior and all legacy DXVK v3/v4 exports remain unchanged.
"""
from pathlib import Path
import hashlib,json,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL,once

SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/pscs-c63-host"

def do():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    changes={}
    def edit(path,fn):
        key=path.relative_to(ROOT).as_posix()
        old=path.read_text(encoding="utf-8")
        if manifest.get(key,{}).get("after")!=hashlib.sha256(old.encode()).hexdigest():
            raise RuntimeError("C63 Host refuses untracked source: "+key)
        updated=fn(old)
        if updated==old:raise RuntimeError("C63 no source changed: "+key)
        path.write_text(updated,encoding="utf-8",newline="\n")
        manifest[key]["after"]=hashlib.sha256(updated.encode()).hexdigest()
        changes[key]=manifest[key]

    def queue_overlay(old):
        # End-of-published-block detection is REQUIRED: an idle Client may
        # never submit another command, so Host cannot hold updates forever.
        # The actual original reader clears m_current on EVERY finishRead,
        # including intermediate records in a published block. Guard this
        # semantics contract before injecting the tail helper: the first
        # real C64 A/B failed because it wrongly used m_current as a tail
        # predicate and immediately committed every singleton Unlock.
        if "void finishRead() {" not in old:
            raise RuntimeError("C63 original queue finishRead not found")
        read = old[old.index("void finishRead() {"):]
        if ("++m_recordsRead;" not in read or
            "m_current = false;" not in read or
            "m_offset = m_recordsRead = 0;" not in read):
            raise RuntimeError("C63 published-block cursor lifecycle changed")
        queue=once(old,
          "  bool nativeReady() const { return m_current && m_native && !m_readCursor; }",
          """  bool nativeReady() const { return m_current && m_native && !m_readCursor; }
  // C63: true only when a later record already belongs to this published
  // block. No speculative peek, no additional IPC reader or deadline.
  bool c63HasPublishedTail() const {
    // finishRead() *always* resets m_current after EACH record, including
    // intermediate records of the SAME already-published block. Therefore
    // m_current must NOT gate an end-of-command tail check. The reader
    // resets m_recordsRead to zero exactly when the block is exhausted.
    return m_recordsRead != 0 &&
      m_recordsRead < m_channel.block(m_sequence).records;
  }""")
        # The REAL pinned PSCS adapter no longer contains the old
        # pushExternal/commit API. Its external upload producer is:
        # MessageQueue::finish(bool force) -> Lane::Upload,
        # and StreamWriter::append proactively flushes every non-Scalar/
        # non-Native record. Both auto-publication sites must opt in
        # together or each Unlock still becomes a singleton.
        queue=once(queue,"  bool finish(bool force) {",
          """  // C63 only in real 32-bit Client and only when explicitly opted in.
  // A synchronous caller's force=true is NEVER cleared.
  static bool c63ExternalUploadOptIn() {
#if defined(REMIX_BRIDGE_CLIENT)
    static const bool enabled=[] {
      char value[4]{};
      return GetEnvironmentVariableA("LDB_C63_BUFFER_UPLOAD_V5",value,
        sizeof(value))==1 && value[0]=='1';
    }();
    return enabled;
#else
    return false;
#endif
  }
  bool c63CanBatchExternalUnlock(Commands::D3D9Command command) const {
    return c63ExternalUploadOptIn() && m_batch>1 &&
      (command==Commands::IDirect3DVertexBuffer9_Unlock ||
       command==Commands::IDirect3DIndexBuffer9_Unlock);
  }
  bool finish(bool force) {""")
        queue=once(queue,"        force = true;\n      } else {",
          """        // Only asynchronous VB/IB Unlock in the exact C63 opt-in
        // may defer publication. All other Upload packets and explicit
        // synchronous callers retain their original force=true behavior.
        force = force || !c63CanBatchExternalUnlock(m_writeHeader.command);
      } else {""")
        queue=once(queue,
          "std::make_unique<pscs_core::StreamWriter>(m_channel, 128, 128, false, m_name.c_str())",
          """std::make_unique<pscs_core::StreamWriter>(
        m_channel, 128, 128, false, m_name.c_str(),
        c63ExternalUploadOptIn())""")
        return queue
    edit(UTIL/"ipc_full/message_queue.h",queue_overlay)

    def pscs_writer_overlay(old):
        # Source locked to the actual Native PSCS StreamWriter, not the
        # removed old IPC v2 pushExternal method.
        s=once(old,"  const bool ownDeadline;",
          "  const bool ownDeadline,allowUploadGroup;")
        s=once(s,
          "bool clock=true,const char* channelName=nullptr)\n    :c(channel),batch(gear),spins(spin),ownDeadline(clock)",
          """bool clock=true,const char* channelName=nullptr,bool groupUpload=false)
    :c(channel),batch(gear),spins(spin),ownDeadline(clock),
     allowUploadGroup(groupUpload)""")
        s=once(s,
          "if(records>=batch||(h.lane!=Lane::Scalar&&h.lane!=Lane::Native))flush();",
          """// Only the C63 opted-in Client may place Upload descriptors
    // together. Other Upload, Generic and Control messages still force
    // original immediate publication; MessageQueue::finish keeps that.
    if(records>=batch ||
       (h.lane!=Lane::Scalar && h.lane!=Lane::Native &&
        !(allowUploadGroup && h.lane==Lane::Upload)))flush();""")
        return s
    edit(UTIL/"ipc_full/pscs_stream.h",pscs_writer_overlay)

    def client_finish_overlay(old):
        # Normal Client Command::finish forces publication for every
        # opcode not in ldb_c32::asynchronous(). VB/IB Unlock is absent.
        # So BOTH previously fixed queue layers still receive force=true
        # unless we explicitly opt in here; never change default behavior.
        return once(old,
          """    const bool force = !ldb_c32::asynchronous(m_command)
      && !s_pWriterChannel->commands->canDeferInlineShaderConstants(m_command);""",
          """    const bool c63DeferUnlock =
      !GlobalOptions::getSendAllServerResponses() &&
      s_pWriterChannel->commands->c63CanBatchExternalUnlock(m_command);
    const bool force = !ldb_c32::asynchronous(m_command)
      && !s_pWriterChannel->commands->canDeferInlineShaderConstants(m_command)
      && !c63DeferUnlock;""")
    # This original Client source file was not touched by C39/C53 in the
    # production overlay; add it to the source-frozen manifest exactly once.
    client_finish=UTIL/"util_bridgecommand.cpp"
    key=client_finish.relative_to(ROOT).as_posix()
    if key in manifest:
        raise RuntimeError("C63 expected fresh Client Command::finish source")
    original=client_finish.read_bytes()
    digest=hashlib.sha256(original).hexdigest()
    manifest[key]={"before":digest,"after":digest}
    edit(client_finish,client_finish_overlay)

    def host_overlay(old):
        s=once(old,'#include "ipc_full/c53_host_resource_snapshot.h"',
          """#include "ipc_full/c53_host_resource_snapshot.h"
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
#include "ipc_full/c62_upload_receiver.h"
#include "ipc_full/c63_host_upload_queue.h"
#endif""")
        marker="""  bool done = false;
  while (!done && DeviceBridge::waitForCommand() == Result::Success) {"""
        runtime=r"""  bool done = false;
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  // Strict opt-in. Default release and all previous C53/C59/C60 tests still
  // use the original scalar Host Lock/memcpy/Unlock implementation.
  const bool c63Requested=[] {
    char value[4]{};
    return GetEnvironmentVariableA("LDB_C63_BUFFER_UPLOAD_V5",value,
        sizeof(value))==1 && value[0]=='1';
  }();
  // Resolve DXVK's v5 capability once per backend DLL load, NOT on each
  // of potentially 100k tiny Unlock records/second.
  HMODULE c63ResolvedModule=nullptr;
  const ldb_c62::Receiver* c63ResolvedReceiver=nullptr;
  auto c63Receiver=[&]()->const ldb_c62::Receiver* {
    if(!c63Requested || !ghModule)return nullptr;
    if(c63ResolvedModule!=ghModule) {
      c63ResolvedModule=ghModule;
      const auto query=reinterpret_cast<ldb_c62::Query>(
         GetProcAddress(ghModule,"LdbDxvkQueryBufferUploadsV5"));
      const auto* value=query?query(ldb_c62::Abi,ldb_c62::Fingerprint):nullptr;
      c63ResolvedReceiver=ldb_c62::compatible(value)?value:nullptr;
    }
    return c63ResolvedReceiver;
  };
  ldb_c63::Pending c63Pending;
  uint64_t c63ExecutedBatches=0,c63ExecutedUpdates=0;
  uint64_t c63ExecutedBytes=0,c63MultipleBatches=0,c63SingleBatches=0;
  uint64_t c63MaxBatch=0,c63NativeQpcTicks=0;
  auto c63Flush=[&]()->bool {
    if(c63Pending.empty())return true;
    const auto* receiver=c63Receiver();
    if(!receiver) {
      Logger::err("C63 Host upload batch lost opted-in DXVK v5 backend");
      return false; // already consumed IPC records: NEVER scalar replay
    }
    IDirect3DDevice9* device=nullptr;
    const auto count=c63Pending.count();
    const auto bytes=c63Pending.totalBytes();
    LARGE_INTEGER c63Start{},c63End{};
    if(c63Requested)QueryPerformanceCounter(&c63Start);
    const auto outcome=c63Pending.flush(
      [&](uint32_t id,uint32_t kind)->IUnknown* {
        // The original x86 buffer IDs are resolved only in the x64 Host.
        if(kind!=ldb_c62::VertexBuffer && kind!=ldb_c62::IndexBuffer)
          return nullptr;
        const auto it=gpD3DResources.find(id);
        if(it==gpD3DResources.end()||!it->second)return nullptr;
        if(!device && FAILED(it->second->GetDevice(&device)))
          return nullptr;
        return static_cast<IUnknown*>(it->second);
      },
      [&](const ldb_c62::Update* updates,uint32_t n,uint32_t* executed){
        std::array<ldb_c62::Result,ldb_c62::MaxUpdates> results{};
        const auto status=receiver->submit(device,1u,updates,n,
          results.data(),static_cast<uint32_t>(results.size()),executed);
        if(status==ldb_c62::Status::Ok) {
          for(uint32_t i=0;i<n;++i)
            if(results[i].id!=updates[i].id ||
               FAILED(static_cast<HRESULT>(results[i].hresult)))
              return ldb_c62::Status::PartialFailure;
        }
        return status;
      });
    if(device)device->Release();
    if(outcome!=ldb_c63::FlushResult::Complete) {
      Logger::err("C63 Host v5 batch rejected/partially executed; stopping without scalar replay");
      return false;
    }
    if(c63Requested) {
      QueryPerformanceCounter(&c63End);
      ++c63ExecutedBatches;
      c63ExecutedUpdates+=count;
      c63ExecutedBytes+=bytes;
      if(count>c63MaxBatch)c63MaxBatch=count;
      if(count>1)++c63MultipleBatches;
      else ++c63SingleBatches;
      if(c63End.QuadPart>=c63Start.QuadPart)
        c63NativeQpcTicks+=static_cast<uint64_t>(c63End.QuadPart-c63Start.QuadPart);
    }
    static const bool proof=[] {
      char value[4]{};
      return GetEnvironmentVariableA("LDB_C63_HOST_PROOF",value,
          sizeof(value))==1 && value[0]=='1';
    }();
    if(proof && count>1) {
      Logger::info("C63_REAL_HOST_V5_MULTI_UNLOCK_BATCH_PASS count="+
        std::to_string(count)+" bytes="+std::to_string(bytes));
      static std::atomic<bool> beforeResetLogged{false},afterResetLogged{false};
      if(!gC55RealHostResetSeen.load(std::memory_order_acquire) &&
         !beforeResetLogged.exchange(true,std::memory_order_relaxed))
        Logger::info("C63_REAL_HOST_PRE_RESET_V5_MULTI_UNLOCK_BATCH_PASS");
      if(gC55RealHostResetSeen.load(std::memory_order_acquire) &&
         !afterResetLogged.exchange(true,std::memory_order_relaxed))
        Logger::info("C63_REAL_HOST_POST_RESET_V5_MULTI_UNLOCK_BATCH_PASS");
    }
    return true;
  };
#endif
  while (!done && DeviceBridge::waitForCommand() == Result::Success) {"""
        s=once(s,marker,runtime)
        # Drain Native Draw before the scalar reader gets to its record. Any
        # queued Unlocks must become visible before C51 Draw is executed.
        s=once(s,"      bool c54BoundResources=false;",
          """#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
      if(!c63Pending.empty() &&
         DeviceBridge::getReaderChannel().commands->nativeReady() &&
         !c63Flush())return;
#endif
      bool c54BoundResources=false;""")
        s=once(s,"    const Header rpcHeader = DeviceBridge::pop_front();",
          """    const Header rpcHeader = DeviceBridge::pop_front();
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
    // Host-side Buffer Lock packet is a pure no-op; it cannot observe old
    // buffer contents, unlike Draw/Reset/Destroy/GetDesc/Readback.
    const bool c63Harmless=
      rpcHeader.command==Commands::IDirect3DVertexBuffer9_Lock ||
      rpcHeader.command==Commands::IDirect3DIndexBuffer9_Lock ||
      rpcHeader.command==Commands::IDirect3DVertexBuffer9_Unlock ||
      rpcHeader.command==Commands::IDirect3DIndexBuffer9_Unlock;
    if(!c63Harmless && !c63Pending.empty() && !c63Flush())return;
#endif""")
        # Validate every original packet fully, keep an owned byte copy.
        # The scalar fallback below is the same actual COM API calls in
        # unchanged order, but now after reading all original packet bytes.
        def replace_unlock(source,short,kind):
            start="      case IDirect3D"+short+"Buffer9_Unlock:"
            end="      case IDirect3D"+short+"Buffer9_GetDesc:"
            if source.count(start)!=1 or source.count(end)!=1:
                raise RuntimeError("C63 source Unlock branch drift: "+short)
            p=source.index(start);q=source.index(end,p)
            oldcase=source[p:q]
            var="pVertexBuffer" if short=="Vertex" else "pIndexBuffer"
            desc="D3DVERTEXBUFFER_DESC" if short=="Vertex" else "D3DINDEXBUFFER_DESC"
            # The real LDB Host is NOT the stock upstream handler: it has
            # handle identity checks, IPC source bounds checks, reservedRead
            # pins and structured fault handling. Preserve ALL of them.
            checks=("lookupHostHandle(gpD3DResources, pHandle)",
                    "DeviceBridge::reservedData(pHandle, reference, SizeToLock)",
                    "SharedHeap::getAllocationSize(reference)",
                    "l4d2_upload::pointerSpan(data, SizeToLock)",
                    "DeviceBridge::unpinRead(pHandle)",
                    "l4d2_upload::copyBuffer(pbData, data, SizeToLock)")
            for required in checks:
                if required not in oldcase:
                    raise RuntimeError("C63 must preserve patched Host safety: "+required)
            needle="        void* pbData = nullptr;\n"
            if oldcase.count(needle)!=1:
                raise RuntimeError("C63 original scalar Lock staging seam drift")
            # The insertion is intentionally AFTER original LDB packet
            # decoding, ownership pinning, shared-heap size and typed handle
            # validation, but BEFORE the two original public D3D9 calls.
            addition=r"""#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
        bool c63Queued=false;
        if(c63Receiver() &&
           !l4d2_api_wait::enabled.load(std::memory_order_relaxed) &&
           @VAR@ && data && SizeToLock) {
          @DESC@ desc{};
          if(SUCCEEDED(@VAR@->GetDesc(&desc)) &&
             desc.Pool==D3DPOOL_DEFAULT &&
             (desc.Usage&D3DUSAGE_DYNAMIC) &&
             OffsetToLock<=desc.Size &&
             SizeToLock<=desc.Size-OffsetToLock &&
             SizeToLock<=ldb_c62::MaxSingleBytes &&
             !(Flags&~(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))) {
            if(!c63Pending.canAppend(SizeToLock) &&
               !c63Pending.empty() && !c63Flush()) {
              if(reserved)DeviceBridge::unpinRead(pHandle);
              done=true;break; // fatal, never replay prior v5 commits
            }
            c63Queued=c63Pending.enqueue(currentUID,pHandle,
              ldb_c62::@KIND@,OffsetToLock,Flags,data,SizeToLock);
          }
        }
        if(c63Queued) {
          // The source has been copied into Host-owned storage; discard
          // the legacy reserved Read pin before returning block credit.
          if(reserved)DeviceBridge::unpinRead(pHandle);
          break;
        }
        if(!c63Pending.empty() && !c63Flush()) {
          if(reserved)DeviceBridge::unpinRead(pHandle);
          done=true;break;
        }
#endif
"""
            addition=addition.replace("@VAR@",var).replace("@DESC@",desc).replace("@KIND@",kind)
            newcase=oldcase.replace(needle,addition+needle,1)
            if newcase.count("l4d2_upload::copyBuffer(pbData, data, SizeToLock)")!=1:
                raise RuntimeError("C63 original upload validator lost")
            return source[:p]+newcase+source[q:]
        s=replace_unlock(s,"Vertex","VertexBuffer")
        s=replace_unlock(s,"Index","IndexBuffer")
        # The current published block may have only one Unlock, followed by
        # indefinite Client silence. Commit it BEFORE waiting for more IPC.
        s=once(s,"    const auto count = DeviceBridge::end_read_data();",
          """    const auto count = DeviceBridge::end_read_data();
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
    if(!c63Pending.empty() &&
       !DeviceBridge::getReaderChannel().commands->c63HasPublishedTail() &&
       !c63Flush()) {
      done=true;
    }
#endif""")
        # Summarize actual Host v5 execution once. Unlike per-batch logs,
        # this scales to high-frequency production-sized synthetic stress.
        end_marker="  // Check if we exited the command processing loop unexpectedly while the bridge is still enabled"
        if end_marker not in s:
            raise RuntimeError("C63 original Host process-queue shutdown seam missing")
        s=once(s,end_marker,
          """#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  if(c63Requested) {
    LARGE_INTEGER c63Frequency{};
    QueryPerformanceFrequency(&c63Frequency);
    const double c63NativeMs=c63Frequency.QuadPart>0 ?
      1000.0*static_cast<double>(c63NativeQpcTicks)/
        static_cast<double>(c63Frequency.QuadPart):0.0;
    Logger::info("C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches="+
      std::to_string(c63ExecutedBatches)+
      " updates="+std::to_string(c63ExecutedUpdates)+
      " bytes="+std::to_string(c63ExecutedBytes)+
      " multi="+std::to_string(c63MultipleBatches)+
      " singleton="+std::to_string(c63SingleBatches)+
      " max_batch="+std::to_string(c63MaxBatch)+
      " native_submit_ms="+std::to_string(c63NativeMs));
  }
#endif
"""+end_marker)
        return s
    edit(UTIL.parent/"server/main.cpp",host_overlay)
    for name in ("c62_upload_receiver.h","c63_host_upload_queue.h"):
        dst=UTIL/"ipc_full"/name
        if dst.exists():raise RuntimeError("C63 duplicate copied Host ABI "+name)
        shutil.copyfile(SRC/name,dst)
        key=dst.relative_to(ROOT).as_posix()
        manifest[key]={"before":hashlib.sha256(b"").hexdigest(),
                       "after":hashlib.sha256(dst.read_bytes()).hexdigest()}
        changes[key]=manifest[key]
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(changes,indent=2)+"\n",encoding="utf-8")
    print("C63_REAL_HOST_OPT_IN_V5_UNLOCK_AGGREGATOR_OVERLAY_PASS",len(changes))

if __name__=="__main__":
    do()

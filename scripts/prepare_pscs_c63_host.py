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
        return once(old,
          "  bool nativeReady() const { return m_current && m_native && !m_readCursor; }",
          """  bool nativeReady() const { return m_current && m_native && !m_readCursor; }
  // C63: true only when a later record already belongs to this published
  // block. No speculative peek, no additional IPC reader or deadline.
  bool c63HasPublishedTail() const {
    return m_current &&
      m_recordsRead < m_channel.block(m_sequence).records;
  }""")
    edit(UTIL/"ipc_full/message_queue.h",queue_overlay)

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
  auto c63Receiver=[&]()->const ldb_c62::Receiver* {
    if(!c63Requested || !ghModule ||
       l4d2_api_wait::enabled.load(std::memory_order_relaxed))
      return nullptr;
    const auto query=reinterpret_cast<ldb_c62::Query>(
       GetProcAddress(ghModule,"LdbDxvkQueryBufferUploadsV5"));
    if(!query)return nullptr;
    const auto* value=query(ldb_c62::Abi,ldb_c62::Fingerprint);
    return ldb_c62::compatible(value)?value:nullptr;
  };
  ldb_c63::Pending c63Pending;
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
    static const bool proof=[] {
      char value[4]{};
      return GetEnvironmentVariableA("LDB_C63_HOST_PROOF",value,
          sizeof(value))==1 && value[0]=='1';
    }();
    if(proof && count>1) {
      Logger::info("C63_REAL_HOST_V5_MULTI_UNLOCK_BATCH_PASS count="+
        std::to_string(count)+" bytes="+std::to_string(bytes));
      static std::atomic<bool> afterResetLogged{false};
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
            if "memcpy(pbData, data, SizeToLock);" not in oldcase or "GetReaderChannel()" in oldcase:
                raise RuntimeError("C63 expected legacy Host Unlock implementation changed")
            resource="pVertexBuffer" if short=="Vertex" else "pIndexBuffer"
            typed="IDirect3DVertexBuffer9" if short=="Vertex" else "IDirect3DIndexBuffer9"
            desc="D3DVERTEXBUFFER_DESC" if short=="Vertex" else "D3DINDEXBUFFER_DESC"
            new=r"""      case IDirect3D@SHORT@Buffer9_Unlock:
      {
        GET_HND(pHandle);
        PULL_U(OffsetToLock);
        PULL_U(SizeToLock);
        PULL_D(Flags);
        const auto& @VAR@ = (@TYPE@*) gpD3DResources[pHandle];

        // Read the old Client payload and its lifetime/flags exactly once.
        // Host-owned copy is made immediately BEFORE end_read_data() can
        // return PSCS credits or the Client can reuse SharedHeap storage.
        void* data=nullptr;
        if(Commands::IsDataReserved(rpcHeader.flags)) {
          PULL_D(DataOffset);
          data=DeviceBridge::Bridge::getReaderChannel().get_data_ptr()+DataOffset;
        } else if(Commands::IsDataInSharedHeap(rpcHeader.flags)) {
          PULL_U(allocId);
          data=SharedHeap::getBuf(allocId)+OffsetToLock;
        } else {
          const auto size=DeviceBridge::get_data(&data);
          assert(SizeToLock==size);
        }
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
        bool c63Queued=false;
        if(c63Receiver() && @VAR@ && data && SizeToLock) {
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
              done=true;break; // fail closed, never replay past commits
            }
            c63Queued=c63Pending.enqueue(currentUID,pHandle,
              ldb_c62::@KIND@,OffsetToLock,Flags,data,SizeToLock);
          }
        }
        if(c63Queued)break; // delayed until next already-published barrier
        if(!c63Pending.empty() && !c63Flush()) {
          done=true;break;
        }
#endif
        // Original Host scalar fallback for disabled/unsupported cases.
        void* pbData=nullptr;
        auto hresult=@VAR@->Lock(IN OffsetToLock,IN SizeToLock,IN &pbData,IN Flags);
        assert(S_OK==hresult);
        memcpy(pbData,data,SizeToLock);
        hresult=@VAR@->Unlock();
        assert(SUCCEEDED(hresult));
        break;
      }
"""
            for k,v in {"@SHORT@":short,"@VAR@":resource,"@TYPE@":typed,
                        "@DESC@":desc,"@KIND@":kind}.items():
                new=new.replace(k,v)
            return source[:p]+new+source[q:]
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

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C46 optional real-Host -> customized DXVK batch handoff.

Run strictly AFTER prepare_pscs_native_hotpath.py overlay and BEFORE freezing
the matched Client/Host receipt. Default runtime and normal builds unaffected.
"""
from pathlib import Path
import hashlib
import json
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

OUT = ROOT / "work/pscs-c46-host"
SOURCE = ROOT / "experiments/ipc-3.0/dxvk-direct"
GUARD = "LDB_PSCS_C46_HOST_DIRECT"

QUEUE_METHOD = r"""
#if defined(LDB_PSCS_C46_HOST_DIRECT) && LDB_PSCS_C46_HOST_DIRECT && defined(_WIN64)
  // C46: borrowed Native-only prefix under the EXISTING Host reader mutex.
  // This method never creates another shared-memory consumer or returns credit
  // before the synchronous backend callback completes.
  template<class Batch> int drainNativeDxvkBatch(Batch&& batch,uint32_t limit=128) {
    std::lock_guard<std::mutex> lock(m_peekMutex);
    if(!m_current || !m_native || m_readCursor || !limit) return 0;
    try {
      auto& shared=m_channel.shared();
      const auto& block=m_channel.block(m_sequence);
      const auto* base=m_channel.data(m_channel.block(m_sequence));
      const uint32_t start=m_offset;
      uint32_t cursor=start,n=0,owner=0;
      while(n<limit && m_recordsRead+n<block.records) {
        if(cursor>block.bytes || block.bytes-cursor<sizeof(pscs_core::Header))
          throw std::runtime_error("C46 borrowed header bounds");
        pscs_core::Header h{};
        std::memcpy(&h,base+cursor,sizeof(h));
        if(h.lane!=pscs_core::Lane::Native ||
           (h.opcode!=Commands::IDirect3DDevice9Ex_SetRenderState &&
            h.opcode!=Commands::IDirect3DDevice9Ex_SetSamplerState) ||
           (n && h.object!=owner))break;
        if(!validNative(h) || h.bytes>block.bytes-cursor-sizeof(h))
          throw std::runtime_error("C46 borrowed payload bounds");
        const auto next=cursor+uint32_t(sizeof(h))+h.bytes;
        if((m_recordsRead+n+1==block.records)!=(next==block.bytes))
          throw std::runtime_error("C46 borrowed block tail");
        if(!n)owner=h.object;
        cursor=next;++n;
      }
      if(n<2)return 0; // one call is cheaper on the existing path
      // 0=unmodified fallback (nothing executed); 1=all applied; -1=fatal
      const int status=batch(base+start,cursor-start,n);
      if(status==0)return 0;
      if(status!=1)throw std::runtime_error("C46 backend partially applied");
      // Same legacy logical cursor convention used by drainNative.
      m_receivedBytes+=(cursor-start)-n*12u;
      m_offset=cursor;m_recordsRead+=n;
      m_current=m_native=m_readExternal=false;
      m_read=nullptr;m_readCursor=m_readBytes=0;
      if(m_recordsRead==block.records) {
        m_offset=m_recordsRead=0;
        shared.consumer.completed.store(++m_sequence,std::memory_order_seq_cst);
        if(!m_channel.notifyCredits())
          throw std::runtime_error("C46 credit notify failed");
      }
      return static_cast<int>(n);
    } catch (...) {fault();return -1;}
  }
#endif
"""

BRIDGE_METHOD = r"""
#if defined(LDB_PSCS_C46_HOST_DIRECT) && LDB_PSCS_C46_HOST_DIRECT && defined(_WIN64)
  template<class Batch> static int drainNativeDxvkBatch(Batch&& batch,
                                                          uint32_t limit=128) {
    auto& q=getReaderChannel().commands;
    if(!q->nativeReady()||!limit)return 0;
    if(!s_readActive.load(std::memory_order_acquire)) {
      reportFault("c46-read-ownership",0,0);
      return -1;
    }
    const int consumed=q->drainNativeDxvkBatch(std::forward<Batch>(batch),limit);
    // If no eligible prefix or DLL capability is missing, the existing scalar
    // reader retains ownership and handles this first record normally.
    if(consumed!=0)s_readActive.store(false,std::memory_order_release);
    return consumed;
  }
#endif
"""

HOST_BATCH = r"""
#if defined(LDB_PSCS_C46_HOST_DIRECT) && LDB_PSCS_C46_HOST_DIRECT && defined(_WIN64)
    // Explicit experiment opt-in only, independent of ordinary PSCS use.
    // Disable when API-wait timing is active: it requires per-API spans.
    static const bool c46Requested=[]{
      char toggle[4]{};
      return GetEnvironmentVariableA("LDB_C46_DXVK_DIRECT",toggle,sizeof(toggle))==1
        && toggle[0]=='1';
    }();
    if(c46Requested && !l4d2_api_wait::enabled.load(std::memory_order_relaxed)) {
      const int c46=DeviceBridge::drainNativeDxvkBatch(
        [&](const uint8_t* blockBytes,uint32_t byteCount,uint32_t count)->int {
        static const auto query=ghModule?
          reinterpret_cast<ldb_c45::QueryV1>(
            GetProcAddress(ghModule,"LdbDxvkQueryBatchV1")):nullptr;
        const auto* receiver=query?
          query(ldb_c45::Abi,ldb_c45::ProtocolFingerprint):nullptr;
        if(!ldb_c45::compatible(receiver))return 0;
        if(count>ldb_c45::MaxRecords)return -1;
        pscs_core::Header first{};
        std::memcpy(&first,blockBytes,sizeof(first));
        const auto found=gpD3DDevices.find(first.object);
        if(found==gpD3DDevices.end()||!found->second)return -1;
        std::array<ldb_c45::PerRecordResult,ldb_c45::MaxRecords> results{};
        uint32_t executed=0;
        const auto status=receiver->submit(found->second,first.object,
          blockBytes,byteCount,count,results.data(),results.size(),&executed);
        if(status!=ldb_c45::Status::Ok) {
          // A thrown setter may have mutated state before recording its UID.
          // PartialFailure is NEVER replayable, even if executed==0.
          const bool declined=status==ldb_c45::Status::WrongDevice ||
            status==ldb_c45::Status::Unsupported ||
            status==ldb_c45::Status::BadInput;
          return declined && executed==0 ? 0 : -1;
        }
        if(executed!=count)return -1;
        // Validate the entire returned UID map BEFORE sending first reply.
        uint32_t cursor=0;
        for(uint32_t i=0;i<count;++i) {
          pscs_core::Header h{};
          std::memcpy(&h,blockBytes+cursor,sizeof(h));
          if(results[i].uid!=h.uid)return -1;
          cursor+=uint32_t(sizeof(h))+h.bytes;
        }
        cursor=0;
        for(uint32_t i=0;i<count;++i) {
          pscs_core::Header h{};
          std::memcpy(&h,blockBytes+cursor,sizeof(h));
          const auto* body=blockBytes+cursor+sizeof(h);
          const auto command=static_cast<Commands::D3D9Command>(h.opcode);
          bridge_exception::CommandScope context(
            bridge_exception::Queue::Device,h.opcode,h.object,"pscs-c46-dxvk");
          context.setUid(h.uid);
          bridge_exception::recordCommand(false,bridge_exception::Queue::Device,
            h.opcode,h.object,true,h.uid);
          l4d2_data::received(h.opcode,false);
          l4d2_data::Dispatch dispatch(h.opcode,false);
          if(command==Commands::IDirect3DDevice9Ex_SetRenderState) {
            uint32_t state[2]{};
            std::memcpy(state,body,sizeof(state));
            const auto key=static_cast<D3DRENDERSTATETYPE>(state[0]);
            if(key==D3DRS_SRGBWRITEENABLE || key==D3DRS_FOGENABLE ||
               key==D3DRS_FOGCOLOR || key==D3DRS_FOGSTART ||
               key==D3DRS_FOGEND || key==D3DRS_COLORWRITEENABLE ||
               key==D3DRS_FOGDENSITY || key==D3DRS_FOGTABLEMODE ||
               key==D3DRS_FOGVERTEXMODE)
              l4d2_color::observe(h.object,l4d2_color::State::Render,key,
                state[1],static_cast<HRESULT>(results[i].hresult));
          }
          SEND_OPTIONAL_SERVER_RESPONSE(
            static_cast<HRESULT>(results[i].hresult),h.uid);
          cursor+=uint32_t(sizeof(h))+h.bytes;
        }
        return 1;
      });
      if(c46<0)break;
      if(c46>0)continue;
    }
#endif
"""

def overlay():
    manifest_path=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    edits={}
    def apply(path: Path, needle: str, replacement: str):
        original=path.read_text(encoding="utf-8")
        changed=once(original,needle,replacement)
        key=path.relative_to(ROOT).as_posix()
        # Native overlay's digest becomes the current pre-C46 digest.
        if key not in manifest or manifest[key]["after"]!=hashlib.sha256(original.encode()).hexdigest():
            raise ValueError("C46 refuses unmatched frozen Native source: "+key)
        path.write_text(changed,encoding="utf-8",newline="\n")
        manifest[key]["after"]=hashlib.sha256(changed.encode()).hexdigest()
        edits[key]=manifest[key]
    queue=UTIL/"ipc_full/message_queue.h"
    apply(queue,"  void finishRead() {",QUEUE_METHOD+"\n  void finishRead() {")
    bridge=UTIL/"util_bridgecommand.h"
    apply(bridge,"  template<class Handler>\n  static int drainNativeScalar(",
          BRIDGE_METHOD+"\n  template<class Handler>\n  static int drainNativeScalar(")
    server=UTIL.parent/"server/main.cpp"
    apply(server,"#include <windows.h>",
          '#include <windows.h>\n#if defined(LDB_PSCS_C46_HOST_DIRECT) && LDB_PSCS_C46_HOST_DIRECT && defined(_WIN64)\n#include "ipc_full/c45_bridge_receiver.h"\n#endif')
    # The previous helper updated manifest[server] once; the second edit must
    # continue from its new after-digest and is still checked.
    apply(server,"    const int native=DeviceBridge::drainNativeScalar(",
          HOST_BATCH+"\n    const int native=DeviceBridge::drainNativeScalar(")
    h=UTIL/"ipc_full/c45_bridge_receiver.h"
    if h.exists():raise ValueError("C46 extension header already present")
    shutil.copyfile(SOURCE/"c45_bridge_receiver.h",h)
    key=h.relative_to(ROOT).as_posix()
    digest=hashlib.sha256(h.read_bytes()).hexdigest()
    manifest[key]={"before":hashlib.sha256(b"").hexdigest(),"after":digest}
    edits[key]=manifest[key]
    manifest_path.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(edits,indent=2)+"\n",encoding="utf-8")
    print("C46_HOST_OPTIONAL_DIRECT_OVERLAY_PASS", len(edits),"no runtime default changes")

if __name__=="__main__":
    overlay()

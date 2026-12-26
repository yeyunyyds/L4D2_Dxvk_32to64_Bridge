#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Native typed lane on the tested PSCS adapter; exact production source seams."""
from pathlib import Path
import hashlib,json,re,subprocess,sys
from prepare_pscs_bridge_adapter import ROOT,UTIL,once,main as compatibility

OUT=ROOT/"work/pscs-native-hotpath"
FIXTURE=ROOT/"work/ipc-full-native"
def overlay():
    compatibility()
    edits={}
    def put(p,old,s):
        edits[p.relative_to(ROOT).as_posix()]=dict(before=hashlib.sha256(old.encode()).hexdigest(),
            after=hashlib.sha256(s.encode()).hexdigest())
        p.write_text(s,encoding="utf-8",newline="\n")
    p=UTIL/"ipc_full/pscs_stream.h";old=p.read_text(encoding="utf-8")
    s=once(old,"Generic=3 };","Generic=3, Native=4 };")
    s=once(s,"uint16_t(Lane::Generic)","uint16_t(Lane::Native)")
    s=once(s,"const uint32_t batch,spins;","const uint32_t batch,spins;\n  const bool ownDeadline;")
    s=once(s,"uint32_t gear,uint32_t spin=128)\n    :c(channel),batch(gear),spins(spin)","uint32_t gear,uint32_t spin=128,bool clock=true)\n    :c(channel),batch(gear),spins(spin),ownDeadline(clock)")
    s=once(s,"deadline=ldb_ipc_v2::milliseconds()+1;","if(ownDeadline)deadline=ldb_ipc_v2::milliseconds()+1;")
    s=once(s,"if(records>=batch||h.lane!=Lane::Scalar)flush();",
        "if(records>=batch||(h.lane!=Lane::Scalar&&h.lane!=Lane::Native))flush();")
    s=once(s,"bool clock=true)\n    :c(channel)", "bool clock=true,const char* channelName=nullptr)\n    :c(channel)")
    s=once(s,'require(c.shared().cold.producerPid.compare_exchange_strong(zero,ldb_ipc_v2::processId()),"PSCS duplicate writer");',
        '''if(!c.shared().cold.producerPid.compare_exchange_strong(zero,ldb_ipc_v2::processId()))
      throw std::runtime_error(std::string("PSCS duplicate writer name=")+(channelName?channelName:"unknown")+
        " existing_pid="+std::to_string(zero)+" own_pid="+std::to_string(ldb_ipc_v2::processId())+
        " kind="+std::to_string(c.shared().config.kind)+" direction="+std::to_string(c.shared().config.direction)+
        " published="+std::to_string(c.shared().producer.published.load())+
        " completed="+std::to_string(c.shared().consumer.completed.load())+
        " closed="+std::to_string(c.shared().cold.producerClosed.load()));''')
    put(p,old,s)
    p=UTIL/"ipc_full/message_queue.h";old=p.read_text(encoding="utf-8")
    s=once(old,"#define LDB_PSCS_BRIDGE_ADAPTER 1","#define LDB_PSCS_BRIDGE_ADAPTER 1\n#define LDB_PSCS_NATIVE_HOTPATH 1")
    s=once(s,"pscs_core::BuildTag ^ 0x41444150u","pscs_core::BuildTag ^ 0x41444150u ^ 0x4e415449u")
    s=once(s,"std::make_unique<pscs_core::StreamWriter>(m_channel, 128, 128)",
        "std::make_unique<pscs_core::StreamWriter>(m_channel, 128, 128, false, m_name.c_str())")
    s=once(s,"  bool m_building = false;","""  bool m_building = false, m_native = false;
  std::array<uint32_t,7> m_nativeBody{};
  static uint32_t nativeWords(uint16_t op) {
    switch (static_cast<Commands::D3D9Command>(op)) {
    case Commands::IDirect3DDevice9Ex_SetRenderState: return 2;
    case Commands::IDirect3DDevice9Ex_SetStreamSource: return 4;
    case Commands::IDirect3DDevice9Ex_SetSamplerState: return 3;
    case Commands::IDirect3DDevice9Ex_SetIndices: return 1;
    case Commands::IDirect3DDevice9Ex_SetVertexShader: return 1;
    case Commands::IDirect3DDevice9Ex_SetPixelShader: return 1;
    case Commands::IDirect3DDevice9Ex_DrawPrimitive: return 3;
    case Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive: return 6;
    default: return 0;
    }
  }
  static bool validNative(const pscs_core::Header& h) {
    const uint32_t words = nativeWords(h.opcode);
    return h.lane == pscs_core::Lane::Native && words != 0 &&
           h.bytes == words * sizeof(uint32_t);
  }""")
    s=once(s,"  bool begin(const Header &h) {","""  // Caller holds the original shared submission gate. UID lives in the new
  // header, not in a transient legacy body. No begin/declare/finish object.
  bool submitNative(uint16_t op, uint32_t uid, uint32_t object, const uint32_t* fields, uint32_t n) {
    if (!m_writerSide || m_building || m_external || !healthy() ||
        !fields || !n || nativeWords(op)!=n) return false;
    try {
      m_writer->append({op,pscs_core::Lane::Native,uid,object,n*4},fields);
      m_sentBytes += n*4+4; // preserve logical legacy cursor accounting
      if (!m_pending) m_deadline.store(ldb_ipc_v2::milliseconds()+1,std::memory_order_release);
      if (++m_pending >= m_batch) return flushPending();
      return true;
    } catch (...) { fault(); return false; }
  }
  bool begin(const Header &h) {""")
    s=once(s,"(record.uid & ~(Commands::DataInSharedHeap | Commands::DataIsReserved)) ||",
        "(record.lane == pscs_core::Lane::Native ? !validNative(record) :\n             (record.uid & ~(Commands::DataInSharedHeap | Commands::DataIsReserved)) != 0) ||")
    s=once(s,"        m_readExternal = record.lane == pscs_core::Lane::Upload;",
        "        m_native = record.lane == pscs_core::Lane::Native;\n        m_readExternal = record.lane == pscs_core::Lane::Upload;")
    s=once(s,"static_cast<uint16_t>(record.uid), 0, record.object};",
        "static_cast<uint16_t>(m_native ? 0 : record.uid), 0, record.object};")
    s=once(s,"        if (m_readExternal) {\n          if (record.bytes != sizeof(Descriptor))",
        """        if (m_native) {
          // Fallback is a byte-compatible logical body for old handlers.
          // The direct drain below never deserializes this temporary.
          m_nativeBody[0]=record.uid;
          std::memcpy(m_nativeBody.data()+1,base+sizeof(record),record.bytes);
          m_read=reinterpret_cast<const uint8_t*>(m_nativeBody.data());
          m_readBytes=record.bytes+4;
        } else if (m_readExternal) {
          if (record.bytes != sizeof(Descriptor))""")
    s=once(s,"  void finishRead() {","""  // Called after waitForCommand has peeked the first record, before pop_front.
  // Consume a contiguous native prefix of this published block with ONE lock.
  // Generic/leased records remain in place for the normal handler. No overtaking.
  // Handler must not read this queue or retain the inline body.
  bool nativeReady() const { return m_current && m_native && !m_readCursor; }
  template<class Handler> int drainNative(Handler&& handler,uint32_t limit=128) {
    std::lock_guard<std::mutex> lock(m_peekMutex);
    if (!m_current || !m_native || m_readCursor || !limit) return 0;
    try {
      auto& shared=m_channel.shared();
      const auto& block=m_channel.block(m_sequence);
      const auto* base=m_channel.data(m_channel.block(m_sequence));
      uint32_t n=0;
      while(n<limit && m_recordsRead<block.records) {
        if(m_offset>block.bytes || block.bytes-m_offset<sizeof(pscs_core::Header))
          throw std::runtime_error("native prefix header");
        pscs_core::Header h{};
        std::memcpy(&h,base+m_offset,sizeof(h));
        if(h.lane!=pscs_core::Lane::Native)break;
        if(!validNative(h)||h.bytes>block.bytes-m_offset-sizeof(h))
          throw std::runtime_error("native prefix body");
        const auto next=m_offset+uint32_t(sizeof(h))+h.bytes;
        if((m_recordsRead+1==block.records)!=(next==block.bytes))
          throw std::runtime_error("native prefix tail");
        if(!handler(h,base+m_offset+sizeof(h)))
          throw std::runtime_error("native handler rejected");
        m_receivedBytes+=h.bytes+4;
        m_offset=next;++m_recordsRead;++n;
        m_current=m_native=m_readExternal=false;
        m_read=nullptr;m_readCursor=m_readBytes=0;
      }
      if(m_recordsRead==block.records) {
        m_offset=m_recordsRead=0;
        shared.consumer.completed.store(++m_sequence,std::memory_order_seq_cst);
        if(!m_channel.notifyCredits())throw std::runtime_error("native credit failed");
      }
      return static_cast<int>(n);
    } catch (...) { fault();return -1; }
  }
  void finishRead() {""")
    # Experimental Host-only short active wait. Avoid changing Client reply
    # spin behavior or the old compatibility/lease path. One receiver, one owner.
    s=once(s,"timeout ? timeout : 2000, 128, shared.cold.producerPid.load(), metrics","timeout ? timeout : 2000,\n#if defined(REMIX_BRIDGE_CLIENT)\n              128,\n#else\n              (m_batch >= 32 ? 512u : 128u),\n#endif\n              shared.cold.producerPid.load(), metrics")
    put(p,old,s)
    # Copy the isolated diagnostic helper into the prepared experimental tree.
    # The normal game build never includes/executes it (compile-time default off).
    p=UTIL/"ipc_full/c39_native_observer.h"
    if p.exists():
        raise RuntimeError("C39 diagnostic helper unexpectedly exists before overlay")
    put(p,"",(ROOT/"experiments/ipc-3.0/core/c39_native_observer.h").read_text(encoding="utf-8"))
    p=UTIL/"util_bridgecommand.h";old=p.read_text(encoding="utf-8")
    diagnostic_include='''#if defined(LDB_PSCS_C39_DRY_RUN) && LDB_PSCS_C39_DRY_RUN
#include "ipc_full/c39_native_observer.h"
#endif
'''
    old_for_patch=old
    old=diagnostic_include+old
    s=once(old,"  static void apiEntry();","""  static void apiEntry();
#if defined(LDB_PSCS_C39_DRY_RUN) && LDB_PSCS_C39_DRY_RUN
  // One observer per Bridge specialization, called under the existing writer lock.
  // No UID allocation, no per-call response suppression.
  static pscs_experiment::C39NativeObserver& c39DryRunObserver() noexcept {
    static pscs_experiment::C39NativeObserver observer;
    return observer;
  }
#endif
#ifndef REMIX_BRIDGE_CLIENT
  // waitForCommand installs Bridge read ownership even for the first native
  // record. Tear it down before returning any block credit; sole Host reader.
  template<class Handler>
  static int drainNativeScalar(Handler&& handler,uint32_t limit=128) {
    auto& q=getReaderChannel().commands;
    if(!q->nativeReady()||!limit)return 0;
    if(!s_readActive.load(std::memory_order_acquire)) {
      reportFault("native-read-ownership",0,0);return -1;
    }
    s_readActive.store(false,std::memory_order_release);
    return q->drainNative(std::forward<Handler>(handler),limit);
  }
#endif
#ifdef REMIX_BRIDGE_CLIENT
  // Explicit native calls only. Same mutex, UID and pending-deadline domain
  // as ordinary Command, without constructing a Command or generic packet.
  template<size_t N>
  static Result submitNativeScalar(Commands::D3D9Command c, uintptr_t object,
      const std::array<uint32_t,N>& fields, uint32_t& uidOut) {
    const bool allowed=(c==Commands::IDirect3DDevice9Ex_SetRenderState&&N==2)||
                       (c==Commands::IDirect3DDevice9Ex_SetStreamSource&&N==4)||
                       (c==Commands::IDirect3DDevice9Ex_SetSamplerState&&N==3)||
                       (c==Commands::IDirect3DDevice9Ex_SetIndices&&N==1)||
                       (c==Commands::IDirect3DDevice9Ex_SetVertexShader&&N==1)||
                       (c==Commands::IDirect3DDevice9Ex_SetPixelShader&&N==1)||
                       (c==Commands::IDirect3DDevice9Ex_DrawPrimitive&&N==3)||
                       (c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive&&N==6);
    if(!allowed||!std::is_same<BridgeId,::BridgeId::Device>::value||
       !s_pWriterChannel||s_commandOwned) {
      reportFault("native-invalid-submit",static_cast<uint32_t>(c),0);
      return Result::Failure;
    }
    // Preserve history and diagnostics while removing Command object lifetime.
    bridge_exception::CommandScope context(bridge_exception::Queue::Device,
      static_cast<uint16_t>(c),static_cast<uint32_t>(object),"pscs-native-submit");
    l4d2_api_wait::Span timing(l4d2_api_wait::Metric::Submit,
      l4d2_api_wait::enabled.load(std::memory_order_relaxed)?
        l4d2_api_wait::renderCommandApi(c):l4d2_api_wait::Api::Other);
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex,std::defer_lock);
    { l4d2_api_wait::Span wait(l4d2_api_wait::Metric::CommandMutexWait);lock.lock(); }
    if(!healthy()||s_pWriterChannel->pbCmdInProgress->exchange(true,std::memory_order_relaxed)) {
      reportFault("native-ownership",static_cast<uint32_t>(c),0);return Result::Failure;
    }
    s_commandOwned=true;
    const auto uid=static_cast<uint32_t>(s_cmdUID);uidOut=uid;
    bool ok=false;
    try {
      context.setUid(uid);
      auto& q=s_pWriterChannel->commands;
      if(q->pending()&&q->due(ldb_ipc_v2::milliseconds())&&!q->flush())
        throw std::runtime_error("native pending flush");
      ok=q->submitNative(static_cast<uint16_t>(c),uid,static_cast<uint32_t>(object),fields.data(),static_cast<uint32_t>(N));
      if(ok) {
        l4d2_api_wait::queued();
        bridge_exception::recordCommand(true,bridge_exception::Queue::Device,
          static_cast<uint16_t>(c),static_cast<uint32_t>(object),true,uid);
      }
      l4d2_data::Wire wire;wire.add((N+1)*4,0,ok);
      l4d2_data::sent(static_cast<uint16_t>(c),false,wire,ok,ok?sizeof(pscs_core::Header):0);
    } catch (...) {ok=false;}
    if(!ok)reportFault("native-submit",static_cast<uint32_t>(c),uid);
#if defined(LDB_PSCS_C39_DRY_RUN) && LDB_PSCS_C39_DRY_RUN
    // Audit only: run after submit result, still under original writer mutex.
    // UID gaps conservatively fence generic, upload and reply interleaving.
    pscs_experiment::C39NativeAction kind=pscs_experiment::C39NativeAction::Other;
    uint32_t stateKey=0, stateValue=0;
    if(c==Commands::IDirect3DDevice9Ex_SetRenderState) {
      kind=pscs_experiment::C39NativeAction::RenderState;
      if constexpr(N==2) {stateKey=fields[0];stateValue=fields[1];}
    } else if(c==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
              c==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive)
      kind=pscs_experiment::C39NativeAction::Draw;
    auto& dry=c39DryRunObserver();
    dry.note(uid,static_cast<uint32_t>(object),kind,stateKey,stateValue,ok);
    const auto& counts=dry.counters();
    if(counts.attempted == (1ull<<16) || (counts.attempted & ((1ull<<18)-1))==0) {
      try {
        Logger::info(format_string("LDB C39 native dry-run attempts=%llu successful=%llu failed=%llu render_state=%llu same=%llu changed=%llu uid_gaps=%llu draw=%llu other=%llu capacity=%llu device_changes=%llu all_responses=%u redundant_switch=%u",
          static_cast<unsigned long long>(counts.attempted),
          static_cast<unsigned long long>(counts.successful),
          static_cast<unsigned long long>(counts.failed),
          static_cast<unsigned long long>(counts.render_state_calls),
          static_cast<unsigned long long>(counts.adjacent_same_value),
          static_cast<unsigned long long>(counts.adjacent_changed_value),
          static_cast<unsigned long long>(counts.uid_gaps),
          static_cast<unsigned long long>(counts.draw_boundaries),
          static_cast<unsigned long long>(counts.other_boundaries),
          static_cast<unsigned long long>(counts.capacity_flushes),
          static_cast<unsigned long long>(counts.device_changes),
          static_cast<unsigned>(GlobalOptions::getSendAllServerResponses()),
          static_cast<unsigned>(GlobalOptions::getEliminateRedundantSetterCalls())));
      } catch (...) { /* Diagnostic logging cannot affect submission. */ }
    }
#endif
    s_pWriterChannel->pbCmdInProgress->store(false,std::memory_order_relaxed);
    ++s_cmdUID;++s_cmdCounter;s_commandOwned=false;
    return ok?Result::Success:Result::Failure;
  }
#endif""")
    put(p,old_for_patch,s)
    # Change only the two selected production call sites. All state-cache,
    # state-block and optional response logic remains outside these seams.
    p=UTIL.parent/"client/d3d9_device.cpp";old=p.read_text(encoding="utf-8")
    s=once(old,"""      ClientMessage c(Commands::IDirect3DDevice9Ex_SetRenderState, getId());
      currentUID = c.get_uid();
      c.send_many(State, Value);""","""      if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetRenderState,getId(),
          std::array<uint32_t,2>{static_cast<uint32_t>(State),Value},currentUID)!=Result::Success)
        return D3DERR_DEVICELOST;""")
    s=once(s,"""      ClientMessage c(Commands::IDirect3DDevice9Ex_SetStreamSource, getId(), 0,
        bridge_data::fields(StreamNumber, id, OffsetInBytes, Stride));
      currentUID = c.get_uid();
      if (dedup) {
        if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }
        m_stateDedup.streams[StreamNumber] = true;
      }""","""      if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetStreamSource,getId(),
          std::array<uint32_t,4>{StreamNumber,id,OffsetInBytes,Stride},currentUID)!=Result::Success)
        return D3DERR_DEVICELOST;
      if (dedup) m_stateDedup.streams[StreamNumber] = true;""")
    s=once(s,"""      ClientMessage c(Commands::IDirect3DDevice9Ex_SetIndices, getId(), 0, bridge_data::fields(id));
      currentUID = c.get_uid();
      if (dedup) {
        if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }
        m_stateDedup.indices = true;
      }""","""      if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetIndices,getId(),
          std::array<uint32_t,1>{id},currentUID)!=Result::Success)
        return D3DERR_DEVICELOST;
      if (dedup) m_stateDedup.indices = true;""")
    s=once(s,"""      ClientMessage c(Commands::IDirect3DDevice9Ex_SetSamplerState, getId());
      currentUID = c.get_uid();
      c.send_many(Sampler, Type, Value);""","""      if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetSamplerState,getId(),
          std::array<uint32_t,3>{Sampler,static_cast<uint32_t>(Type),Value},currentUID)!=Result::Success)
        return D3DERR_DEVICELOST;""")
    s=once(s,"""      ClientMessage c(Commands::IDirect3DDevice9Ex_SetVertexShader, getId());
      currentUID = c.get_uid();
      c.send_data(id);""","""      if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetVertexShader,getId(),
          std::array<uint32_t,1>{id},currentUID)!=Result::Success)
        return D3DERR_DEVICELOST;""")
    s=once(s,"""    ClientMessage c(Commands::IDirect3DDevice9Ex_SetPixelShader, getId());
    currentUID = c.get_uid();
    c.send_data(id);""","""    if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetPixelShader,getId(),
        std::array<uint32_t,1>{id},currentUID)!=Result::Success)
      return D3DERR_DEVICELOST;""")
    s=once(s,"""    ClientMessage c(Commands::IDirect3DDevice9Ex_DrawPrimitive, getId());
    currentUID = c.get_uid();
    c.send_many(PrimitiveType, StartVertex, PrimitiveCount);""","""    if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_DrawPrimitive,getId(),
        std::array<uint32_t,3>{static_cast<uint32_t>(PrimitiveType),StartVertex,PrimitiveCount},currentUID)!=Result::Success)
      return D3DERR_DEVICELOST;""")
    s=once(s,"""    ClientMessage c(Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive, getId());
    currentUID = c.get_uid();
    c.send_many(Type, BaseVertexIndex, MinVertexIndex, NumVertices, startIndex, primCount);""","""    if (DeviceBridge::submitNativeScalar(Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive,getId(),
        std::array<uint32_t,6>{static_cast<uint32_t>(Type),static_cast<uint32_t>(BaseVertexIndex),
          MinVertexIndex,NumVertices,startIndex,primCount},currentUID)!=Result::Success)
      return D3DERR_DEVICELOST;""")
    put(p,old,s)
    p=UTIL.parent/"server/main.cpp";old=p.read_text(encoding="utf-8")
    s=once(old,"""  while (!done && DeviceBridge::waitForCommand() == Result::Success) {
    ZoneScopedN("Process Command");""","""  while (!done && DeviceBridge::waitForCommand() == Result::Success) {
#if !defined(_DEBUG) && !defined(DEBUGOPT)
    const int native=DeviceBridge::drainNativeScalar(
        [&](const pscs_core::Header& h,const uint8_t* body) {
      const auto found=gpD3DDevices.find(h.object);
      if(found==gpD3DDevices.end()||!found->second)return false;
      auto* device=found->second;
      const auto command=static_cast<Commands::D3D9Command>(h.opcode);
      bridge_exception::CommandScope context(bridge_exception::Queue::Device,h.opcode,h.object,"pscs-native");
      context.setUid(h.uid);
      bridge_exception::recordCommand(false,bridge_exception::Queue::Device,h.opcode,h.object,true,h.uid);
      l4d2_data::received(h.opcode,false);
      l4d2_data::Dispatch dataHandler(h.opcode,false);
      l4d2_api_wait::ApiScope timing(l4d2_api_wait::commandApi(command));
      // validNative() proves the opcode-specific word count before dispatch.
      // Only those initialized words are read by the eight fixed handlers.
      uint32_t a[6];std::memcpy(a,body,h.bytes);
      HRESULT hr=D3DERR_INVALIDCALL;
      if(command==Commands::IDirect3DDevice9Ex_SetRenderState) {
        const auto State=static_cast<D3DRENDERSTATETYPE>(a[0]);const auto Value=a[1];
        hr=l4d2_api_wait::backend([&]() { return device->SetRenderState(State,Value); });
        if (State == D3DRS_SRGBWRITEENABLE || State == D3DRS_FOGENABLE || State == D3DRS_FOGCOLOR || State == D3DRS_FOGSTART || State == D3DRS_FOGEND || State == D3DRS_COLORWRITEENABLE || State == D3DRS_FOGDENSITY || State == D3DRS_FOGTABLEMODE || State == D3DRS_FOGVERTEXMODE) { l4d2_color::observe(h.object,l4d2_color::State::Render,State,Value,hr); }
      } else if(command==Commands::IDirect3DDevice9Ex_SetStreamSource) {
        IDirect3DVertexBuffer9* vb=nullptr;
        if(a[1]) {
          const auto resource=gpD3DResources.find(a[1]);
          if(resource==gpD3DResources.end()||!resource->second)return false;
          vb=static_cast<IDirect3DVertexBuffer9*>(resource->second);
        }
        hr=l4d2_api_wait::backend([&]() { return device->SetStreamSource(a[0],vb,a[2],a[3]); });
      } else if(command==Commands::IDirect3DDevice9Ex_SetSamplerState) {
        hr=l4d2_api_wait::backend([&]() { return device->SetSamplerState(a[0],static_cast<D3DSAMPLERSTATETYPE>(a[1]),a[2]); });
      } else if(command==Commands::IDirect3DDevice9Ex_SetIndices) {
        IDirect3DIndexBuffer9* ib=nullptr;
        if(a[0]) {
          const auto resource=gpD3DResources.find(a[0]);
          if(resource==gpD3DResources.end()||!resource->second)return false;
          ib=(IDirect3DIndexBuffer9*)resource->second;
        }
        hr=l4d2_api_wait::backend([&]() { return device->SetIndices(ib); });
      } else if(command==Commands::IDirect3DDevice9Ex_SetVertexShader) {
        IDirect3DVertexShader9* shader=nullptr;
        if(a[0]) {
          const auto resource=gpD3DVertexShaders.find(a[0]);
          if(resource==gpD3DVertexShaders.end()||!resource->second)return false;
          shader=resource->second;
        }
        hr=l4d2_api_wait::backend([&]() { return device->SetVertexShader(shader); });
      } else if(command==Commands::IDirect3DDevice9Ex_SetPixelShader) {
        IDirect3DPixelShader9* shader=nullptr;
        if(a[0]) {
          const auto resource=gpD3DPixelShaders.find(a[0]);
          if(resource==gpD3DPixelShaders.end()||!resource->second)return false;
          shader=resource->second;
        }
        hr=l4d2_api_wait::backend([&]() { return device->SetPixelShader(shader); });
      } else if(command==Commands::IDirect3DDevice9Ex_DrawPrimitive) {
        l4d2_color::backendSnapshot(device,h.object,gpD3DResources,gpD3DPixelShaders,
          gpD3DVertexShaders,"DrawPrimitive");
        hr=l4d2_api_wait::backend([&]() { return device->DrawPrimitive(static_cast<D3DPRIMITIVETYPE>(a[0]),a[1],a[2]); });
      } else if(command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive) {
        l4d2_color::backendSnapshot(device,h.object,gpD3DResources,gpD3DPixelShaders,
          gpD3DVertexShaders,"DrawIndexedPrimitive");
        hr=l4d2_api_wait::backend([&]() { return device->DrawIndexedPrimitive(static_cast<D3DPRIMITIVETYPE>(a[0]),
          static_cast<INT>(a[1]),a[2],a[3],a[4],a[5]); });
      } else return false;
      SEND_OPTIONAL_SERVER_RESPONSE(hr,h.uid);
      return true;
    });
    if(native<0)break;
    if(native>0)continue;
#endif
    ZoneScopedN("Process Command");""")
    # Original production resource table uses an interface pointer, not a
    # typed VB map. Preserve the original handler's cast convention.
    s=once(s,"vb=static_cast<IDirect3DVertexBuffer9*>(resource->second);",
        "vb=(IDirect3DVertexBuffer9*)resource->second;")
    # The uninitialized scratch array is safe only while every dispatched
    # opcode has a strict payload width and reads no words beyond that width.
    # Check the actual generated Host handler, never just a hand-maintained list.
    expected_words = {
        "SetRenderState": 2, "SetStreamSource": 4, "SetSamplerState": 3,
        "SetIndices": 1, "SetVertexShader": 1, "SetPixelShader": 1,
        "DrawPrimitive": 3, "DrawIndexedPrimitive": 6,
    }
    start = s.index("const int native=DeviceBridge::drainNativeScalar(")
    native = s[start:s.index("if(native<0)break;", start)]
    handlers = list(re.finditer(r"if\(command==Commands::IDirect3DDevice9Ex_(\w+)\)", native))
    if [m.group(1) for m in handlers] != list(expected_words):
        raise RuntimeError("Native Host handlers drifted from exact-width allowlist")
    if "uint32_t a[6];std::memcpy(a,body,h.bytes);" not in native:
        raise RuntimeError("Native scratch decode changed")
    queue_source = (UTIL/"ipc_full/message_queue.h").read_text(encoding="utf-8")
    if "if(!validNative(h)||h.bytes>block.bytes-m_offset-sizeof(h))" not in queue_source:
        raise RuntimeError("Native width/bounds proof was removed")
    for i, match in enumerate(handlers):
        end = handlers[i + 1].start() if i + 1 < len(handlers) else len(native)
        accessed = [int(v) for v in re.findall(r"\ba\[(\d+)\]", native[match.end():end])]
        if not accessed or max(accessed) >= expected_words[match.group(1)]:
            raise RuntimeError("Native Host reads an uninitialized word: " + match.group(1))
        if native[match.end():end].count("l4d2_api_wait::backend(") != 1:
            raise RuntimeError("Native Host backend metric is missing or duplicated: " + match.group(1))
    # The generic Host path already wraps backend D3D9 execution in this
    # existing opt-in Span; mirror that semantic boundary for every native API.
    # Strictly no change to errors, ordering, COM ownership or per-command I/O.
    if native.count("l4d2_api_wait::backend(") != len(expected_words):
        raise RuntimeError("Native Host backend timing coverage drifted")
    put(p,old,s)
    # Receipt from compatibility step must reflect the actual native overlay.
    q=ROOT/"work/pscs-bridge-adapter/adapter-manifest.json"
    m=json.loads(q.read_text());m["after"]=hashlib.sha256((UTIL/"ipc_full/message_queue.h").read_bytes()).hexdigest()
    m["core"]=hashlib.sha256((UTIL/"ipc_full/pscs_stream.h").read_bytes()).hexdigest()
    m["native_hotpath"]=True;q.write_text(json.dumps(m,indent=2)+"\n")
    OUT.mkdir(parents=True,exist_ok=True);(OUT/"overlay-manifest.json").write_text(json.dumps(edits,indent=2)+"\n")

def matched():
    subprocess.run([sys.executable,str(ROOT/"scripts/prepare_pscs_matched_commands.py")],cwd=ROOT,check=True)
    p=FIXTURE/"matched_commands.h";s=p.read_text(encoding="utf-8")
    s=once(s,"uint32_t count,uint32_t batch,bool mixed){","uint32_t count,uint32_t batch,bool mixed,bool native){")
    s=once(s,"      if(streamSource(a)){\n        Device::Command c", """      if(native){
        uint32_t got=0;const auto result=streamSource(a)?
          Device::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetStreamSource,a[1],
             std::array<uint32_t,4>{a[2],a[3],a[4],a[5]},got):
          Device::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetRenderState,a[1],
             std::array<uint32_t,2>{a[2],a[3]},got);
        check(result==bridge_util::Result::Success&&got==uid,"native submit");
      }else if(streamSource(a)){
        Device::Command c""")
    s=once(s,"      auto h=Device::pop_front();","""      if(native){
        const int consumed=Device::drainNativeScalar([&](const pscs_core::Header& h,const uint8_t* p){
          const auto expected=command(h.uid,mixed);
          const auto bytes=streamSource(expected)?16u:8u;
          return h.uid>=uid&&h.uid<base+n&&h.opcode==expected[0]&&h.object==expected[1]&&
            h.bytes==bytes&&std::memcmp(p,expected.data()+2,bytes)==0;
        },base+n-uid);
        check(consumed>0,"native prefix consume");uid+=uint32_t(consumed)-1;continue;
      }
      auto h=Device::pop_front();""")
    # Enforce exact UID order, not merely range, for every record in prefix.
    s=once(s,"        const int consumed=Device::drainNativeScalar(", "        uint32_t next=uid;\n        const int consumed=Device::drainNativeScalar(")
    s=once(s,"return h.uid>=uid&&h.uid<base+n&&h.opcode", "return h.uid==next++&&h.uid<base+n&&h.opcode")
    s=once(s,'variant==L"production"||variant==L"fixed-lock"||variant==L"fixed-spsc"', 'variant==L"production"||variant==L"native"')
    s=once(s,'''const auto m=variant==L"production"?production(client,signals,uint32_t(n),uint32_t(b),workload==L"mixed"):
      fixed(client,name,signals,uint32_t(n),uint32_t(b),workload==L"mixed",variant==L"fixed-lock");''',
      '''const auto m=production(client,signals,uint32_t(n),uint32_t(b),workload==L"mixed",variant==L"native");''')
    p.write_text(s,encoding="utf-8")
    (OUT/"matched.sha256").write_text(hashlib.sha256(p.read_bytes()).hexdigest()+"\n")

def interleave():
    subprocess.run([sys.executable,str(ROOT/"scripts/generate_ipc_full_test.py")],cwd=ROOT,check=True)
    p=FIXTURE/"full_bridge_cases.cpp";s=p.read_text(encoding="utf-8")
    s=once(s,'''        typename B::Command c(Commands::IDirect3DDevice9Ex_SetRenderState, i%17,0,bridge_data::fields(i, i^0x1234u));
        require(c.finish()==Result::Success,"known inline finish");''','''        if constexpr(std::is_same<B,Device>::value) {
          uint32_t uid=0;
          require(B::submitNativeScalar(Commands::IDirect3DDevice9Ex_SetRenderState,i%17,
            std::array<uint32_t,2>{i,i^0x1234u},uid)==Result::Success&&uid==i,"native interleave finish");
        } else {
          typename B::Command c(Commands::IDirect3DDevice9Ex_SetRenderState, i%17,0,bridge_data::fields(i, i^0x1234u));
          require(c.finish()==Result::Success,"known inline finish");
        }''')
    # Keep the real generic reader as fallback in half the test cases.
    # Direct prefix (limit 1) exercises ordering across upload and RPC.
    s=once(s,'''    const auto h=B::pop_front();require(h.pHandle==(threaded ? 0 : i%17),"resource order");''','''    if constexpr(std::is_same<B,Device>::value) {
      if(!threaded&&i%3==0&&i%2==0) {
        const int consumed=B::drainNativeScalar([&](const pscs_core::Header& h,const uint8_t* p){
          uint32_t a[2]{};if(h.bytes!=8)return false;std::memcpy(a,p,8);
          return h.uid==i&&h.object==i%17&&h.opcode==Commands::IDirect3DDevice9Ex_SetRenderState&&a[0]==i&&a[1]==(i^0x1234u);
        },1);
        require(consumed==1,"native interleave drain");
        if(retained){for(unsigned j=0;j<512;++j)require(retained[j]==static_cast<uint8_t>(i-(i%3+1)%3),"retained native lease bytes");}
        if(i%101==0){typename B::Command reply(Commands::Bridge_Response,i);reply.send_data(i);require(reply.finish()==Result::Success,"native reply finish");}
        if(i%1024==0)Sleep(1);
        continue;
      }
    }
    const auto h=B::pop_front();require(h.pHandle==(threaded ? 0 : i%17),"resource order");''')
    s=once(s,'#include "ipc_reply_budget_cases.h"', '''
struct NativeOpcodeCase {
  Commands::D3D9Command opcode;
  uint32_t words;
  std::array<uint32_t,6> values;
};
template<class B> void nativeOpcodeMatrix() {
  const std::array<NativeOpcodeCase,9> cases{{
    {Commands::IDirect3DDevice9Ex_SetRenderState,2,{5,7}},
    {Commands::IDirect3DDevice9Ex_SetStreamSource,4,{0,20,0,32}},
    {Commands::IDirect3DDevice9Ex_SetSamplerState,3,{0,1,3}},
    {Commands::IDirect3DDevice9Ex_SetIndices,1,{31}},
    {Commands::IDirect3DDevice9Ex_SetRenderState,0,{}}, // legacy fallback boundary
    {Commands::IDirect3DDevice9Ex_SetVertexShader,1,{41}},
    {Commands::IDirect3DDevice9Ex_SetPixelShader,1,{43}},
    {Commands::IDirect3DDevice9Ex_DrawPrimitive,3,{4,0,2}},
    {Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive,6,{4,0xffffffffu,0,32,0,10}}
  }};
#ifdef REMIX_BRIDGE_CLIENT
  for(uint32_t i=0;i<cases.size();++i) {
    const auto& x=cases[i];
    if(!x.words) {
      typename B::Command c(x.opcode,42,0,bridge_data::fields(5u,7u));
      require(c.get_uid()==i&&c.finish()==Result::Success,"native matrix generic fallback submit");
      continue;
    }
    uint32_t uid=UINT32_MAX;Result result=Result::Failure;
    switch(x.words) {
    case 1: result=B::submitNativeScalar(x.opcode,42,std::array<uint32_t,1>{x.values[0]},uid);break;
    case 2: result=B::submitNativeScalar(x.opcode,42,std::array<uint32_t,2>{x.values[0],x.values[1]},uid);break;
    case 3: result=B::submitNativeScalar(x.opcode,42,std::array<uint32_t,3>{x.values[0],x.values[1],x.values[2]},uid);break;
    case 4: result=B::submitNativeScalar(x.opcode,42,std::array<uint32_t,4>{x.values[0],x.values[1],x.values[2],x.values[3]},uid);break;
    case 6: result=B::submitNativeScalar(x.opcode,42,x.values,uid);break;
    default:require(false,"native matrix word count");
    }
    require(result==Result::Success&&uid==i,"native matrix submit");
  }
  require(B::flushCommands(),"native matrix final publish");
#else
  for(uint32_t i=0;i<cases.size();++i) {
    const auto& x=cases[i];
    require(B::waitForCommand(Commands::Bridge_Any,2000)==Result::Success,"native matrix wait");
    if(!x.words) {
      const auto h=B::pop_front();
      require(h.command==x.opcode&&h.pHandle==42&&B::get_data()==i,
              "native matrix legacy fallback order");
      const auto p=B::template get_packet<2>(false);
      require(p.fields[0]==5&&p.fields[1]==7,"native matrix legacy fields");
      B::end_read_data();
    } else {
      const int consumed=B::drainNativeScalar([&](const pscs_core::Header& h,const uint8_t* p){
        return h.uid==i&&h.opcode==x.opcode&&h.object==42&&h.bytes==x.words*4&&
          std::memcmp(p,x.values.data(),h.bytes)==0;
      },1);
      require(consumed==1,"native matrix ordered dispatch");
    }
  }
#endif
  std::puts("PSCS_NATIVE_OPCODE_MATRIX_PASS count=9 fallback=1");
}

#include "ipc_reply_budget_cases.h"''')
    s=once(s,'''    else if(std::wstring(argv[2])==L"concurrent-replies"){concurrentReplies<Device>();concurrentReplies<Module>();}''',
      '''    else if(std::wstring(argv[2])==L"native-opcodes"){nativeOpcodeMatrix<Device>();}
    else if(std::wstring(argv[2])==L"concurrent-replies"){concurrentReplies<Device>();concurrentReplies<Module>();}''')
    p.write_text(s,encoding="utf-8")
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("phase",choices=("overlay","matched","interleave"))
    {"overlay":overlay,"matched":matched,"interleave":interleave}[p.parse_args().phase]()

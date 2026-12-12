#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M80 original x86 Client -> ordered PSCS Native inline float4 constants.

Runs AFTER M78 config overlay and BEFORE S2/S3 source readouts and build.
Only opt-in LDB_M80_SHADER_V5=1; old F/I/B and >14 float4 remain generic.
"""
import hashlib
import json
import re
import shutil
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL

MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SOURCE=ROOT/"experiments/ipc-3.0/core/m80_native_shader_wire.h"
OUT=ROOT/"work/m80-native-shader-wire"

def once(s,needle,replacement):
    n=s.count(needle)
    if n!=1:
        raise RuntimeError("M80 native source seam drift count="+str(n)+" "+needle[:96])
    return s.replace(needle,replacement,1)

def main():
    man=json.loads(MANIFEST.read_text(encoding="utf-8"))
    changes={}
    def modify(path,transform):
        key=path.relative_to(ROOT).as_posix()
        old=path.read_text(encoding="utf-8")
        if man.get(key,{}).get("after")!=hashlib.sha256(old.encode()).hexdigest():
            raise RuntimeError("M80 refuses non-M78 prepared "+key)
        new=transform(old)
        if new==old:raise RuntimeError("M80 no-op "+key)
        path.write_text(new,encoding="utf-8",newline="\n")
        man[key]["after"]=hashlib.sha256(new.encode()).hexdigest()
        changes[key]={"before":hashlib.sha256(old.encode()).hexdigest(),
                      "after":man[key]["after"]}

    queue=UTIL/"ipc_full/message_queue.h"
    def queue_edit(s):
        s=once(s,'#include "m78_field_profile.h"',
               '#include "m78_field_profile.h"\n#include "m80_native_shader_wire.h"')
        s=once(s,"std::array<uint32_t,7> m_nativeBody{};",
               "std::array<uint32_t,65> m_nativeBody{};")
        s=once(s,"  static uint32_t nativeWords(uint16_t op) {",r"""  static bool m80NativeEnabled() {
    static const bool on=[] {
      char flag[4]{};
      return GetEnvironmentVariableA("LDB_M80_SHADER_V5",flag,sizeof(flag))==1
        && flag[0]=='1';
    }();
    return on;
  }
  static uint32_t nativeWords(uint16_t op) {""")
        s=once(s,"    const uint32_t words = nativeWords(h.opcode);",
               """    if(m80NativeEnabled() && ldb_m80::isConstant(h.opcode))
      return h.lane==pscs_core::Lane::Native &&
             ldb_m80::validLength(h.opcode,h.bytes);
    const uint32_t words = nativeWords(h.opcode);""")
        s=once(s,"  bool begin(const Header &h) {",r"""  // Inline, bounded, copied under the same UID and writer mutex.
  // The 16-bit fixed-width Native publisher remains byte-for-byte unchanged.
  bool submitNativeInline(uint16_t op,uint32_t uid,uint32_t object,
                          const uint8_t* raw,uint32_t bytes) {
    if(!m_writerSide || m_building || m_external || !healthy() ||
       !m80NativeEnabled() || !ldb_m80::valid(op,raw,bytes))return false;
    try {
      m_writer->append({op,pscs_core::Lane::Native,uid,object,bytes},raw);
      m_sentBytes+=bytes+4;
      if(!m_pending)m_deadline.store(ldb_ipc_v2::milliseconds()+1,
                                    std::memory_order_release);
      if(++m_pending>=m_batch)return flushPending();
      return true;
    }catch(...){fault();return false;}
  }
  bool begin(const Header &h) {""")
        s=once(s,"      bool c50HasDraw=false;",r"""      static const bool m80AllowShader=m80NativeEnabled();
      bool c50HasDraw=false;""")
        seam="""            (!m74AllowTexture ||
             h.opcode!=Commands::IDirect3DDevice9Ex_SetTexture)) ||"""
        s=once(s,seam,"""            (!m74AllowTexture ||
             h.opcode!=Commands::IDirect3DDevice9Ex_SetTexture) &&
            (!m80AllowShader ||
             (h.opcode!=Commands::IDirect3DDevice9Ex_SetVertexShaderConstantF &&
              h.opcode!=Commands::IDirect3DDevice9Ex_SetPixelShaderConstantF))) ||""")
        return s
    modify(queue,queue_edit)

    bridge=UTIL/"util_bridgecommand.h"
    def bridge_edit(s):
        s=once(s,'#include "ipc_full/m78_field_profile.h"',
               '#include "ipc_full/m78_field_profile.h"\n'
               '#include "ipc_full/m80_native_shader_wire.h"\n'
               '#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT\n'
               '#include "ipc_full/s2_fr3_live_hooks.h"\n#endif')
        seam="  template<size_t N>\n  static Result submitNativeScalar("
        method=r"""  // A dedicated variable-length Native publisher for F constants only.
  // Preserves the exact original writer lock, UID, response and fence order.
  static Result submitNativeShaderConstants(Commands::D3D9Command c,
      uintptr_t object,uint32_t start,uint32_t count,const float* values,
      uint32_t& uidOut) {
    const uint16_t op=static_cast<uint16_t>(c);
    if(!ldb_m80::isConstant(op) || !values || !count ||
       count>ldb_m80::MaxVec ||
       !std::is_same<BridgeId,::BridgeId::Device>::value ||
       !s_pWriterChannel || s_commandOwned) {
      reportFault("m80-inline-invalid-submit",op,0);return Result::Failure;
    }
    std::array<uint32_t,2+4*ldb_m80::MaxVec> payload{};
    payload[0]=start;payload[1]=count;
    std::memcpy(payload.data()+2,values,16*count);
    const uint32_t bytes=8+16*count;
    if(!ldb_m80::valid(op,reinterpret_cast<const uint8_t*>(payload.data()),bytes)) {
      reportFault("m80-inline-range",op,0);return Result::Failure;
    }
    bridge_exception::CommandScope context(bridge_exception::Queue::Device,
      op,static_cast<uint32_t>(object),"m80-shader-inline");
    l4d2_api_wait::Span timing(l4d2_api_wait::Metric::Submit,
       l4d2_api_wait::enabled.load(std::memory_order_relaxed)?
         l4d2_api_wait::renderCommandApi(c):l4d2_api_wait::Api::Other);
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex,std::defer_lock);
    {l4d2_api_wait::Span wait(l4d2_api_wait::Metric::CommandMutexWait);lock.lock();}
    if(!healthy() ||
       s_pWriterChannel->pbCmdInProgress->exchange(true,std::memory_order_relaxed)) {
      reportFault("m80-inline-ownership",op,0);return Result::Failure;
    }
    s_commandOwned=true;
    const auto uid=static_cast<uint32_t>(s_cmdUID);uidOut=uid;
    bool ok=false;
    try {
      context.setUid(uid);
      auto& q=s_pWriterChannel->commands;
      if(q->pending() && q->due(ldb_ipc_v2::milliseconds()) && !q->flush())
        throw std::runtime_error("m80 pending flush");
      ok=q->submitNativeInline(op,uid,static_cast<uint32_t>(object),
         reinterpret_cast<const uint8_t*>(payload.data()),bytes);
      if(ok) {
        l4d2_api_wait::queued();
        bridge_exception::recordCommand(true,bridge_exception::Queue::Device,
          op,static_cast<uint32_t>(object),true,uid);
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT
        // Count successfully committed Native shader records alongside the
        // old Generic command commits; FR4 must not silently lose them.
        (void)ldb_s2_fr3::committed(
          op==ldb_m80::VertexConstF ? ldb_s2::Op::VSFloat : ldb_s2::Op::PSFloat,
          uid,static_cast<uint32_t>(object));
#endif
      }
      l4d2_data::Wire wire;wire.add(bytes+4,0,ok);
      l4d2_data::sent(op,false,wire,ok,ok?sizeof(pscs_core::Header):0);
    }catch(...){ok=false;}
    if(!ok)reportFault("m80-inline-submit",op,uid);
    s_pWriterChannel->pbCmdInProgress->store(false,std::memory_order_relaxed);
    ++s_cmdUID;++s_cmdCounter;s_commandOwned=false;
    return ok?Result::Success:Result::Failure;
  }
"""
        return once(s,seam,method+seam)
    modify(bridge,bridge_edit)

    client=UTIL.parent/"client/d3d9_device.cpp"
    def client_edit(s):
        s=once(s,'#include "../util/ipc_full/m78_field_profile.h"',
               '#include "../util/ipc_full/m78_field_profile.h"\n'
               '#include "../util/ipc_full/m80_native_shader_wire.h"')
        # Rewrite only both exact Float SetShaderConst sites, keeping their
        # existing local state-cache/dedup and response handling in place.
        for method,op,limit in (
            ("SetVertexShaderConstantF","SetVertexShaderConstantF",256),
            ("SetPixelShaderConstantF","SetPixelShaderConstantF",224)):
            expr=(r"(?P<pad>[ \t]*)SetShaderConst\("+method+
                  r",\s*StartRegister,\s*pConstantData,\s*Vector4fCount,\s*"
                  r"Vector4fCount \* 4 \* sizeof\(float\), currentUID\);")
            matches=list(re.finditer(expr,s))
            if len(matches)!=1:raise RuntimeError("M80 missing original Float setter "+method)
            m=matches[0]
            pad=m.group("pad")
            legacy=m.group(0).lstrip()
            replacement=(pad+r"""static const bool m80ShaderEnabled=[] {
"""+pad+r"""  char flag[4]{};
"""+pad+r"""  return GetEnvironmentVariableA("LDB_M80_SHADER_V5",flag,sizeof(flag))==1
"""+pad+r"""    && flag[0]=='1';
"""+pad+r"""}();
"""+pad+"""if(m80ShaderEnabled && Vector4fCount>0 &&
"""+pad+"""   Vector4fCount<=ldb_m80::MaxVec && StartRegister<="""+str(limit)+"""u-Vector4fCount) {
"""+pad+"""  if(DeviceBridge::submitNativeShaderConstants(
"""+pad+"""       Commands::IDirect3DDevice9Ex_"""+op+""",getId(),
"""+pad+"""       StartRegister,Vector4fCount,pConstantData,currentUID)!=Result::Success)
"""+pad+"""    return D3DERR_DEVICELOST;
"""+pad+"""} else {
"""+pad+"""  """+legacy+"""
"""+pad+"""}""")
            s=s[:m.start()]+replacement+s[m.end():]
        return s
    modify(client,client_edit)

    server=UTIL.parent/"server/main.cpp"
    def server_edit(s):
        s=once(s,'#include "ipc_full/m78_field_profile.h"',
               '#include "ipc_full/m78_field_profile.h"\n'
               '#include "ipc_full/m80_native_shader_wire.h"')
        # Preserve the original tiny NativeScalar scratch for every ordinary
        # Draw. Only variable-length F constants require a larger copy, and
        # only after the strict M80 length+range preflight passed.
        s=once(s,"uint32_t a[6];std::memcpy(a,body,h.bytes);",
               """uint32_t a[6];
      if(h.bytes<=sizeof(a))std::memcpy(a,body,h.bytes);
      else {
        if(!ldb_m80::valid(h.opcode,body,h.bytes))return false;
        std::memcpy(a,body,8); // StartRegister + Count only.
      }""")
        seam="} else if(command==Commands::IDirect3DDevice9Ex_DrawPrimitive) {"
        fallback=r""" } else if(command==Commands::IDirect3DDevice9Ex_SetVertexShaderConstantF ||
                   command==Commands::IDirect3DDevice9Ex_SetPixelShaderConstantF) {
        if(!ldb_m80::valid(h.opcode,body,h.bytes))return false;
        std::array<float,4*ldb_m80::MaxVec> values{};
        std::memcpy(values.data(),body+8,16*a[1]);
        hr=l4d2_api_wait::backend([&]() {
          return command==Commands::IDirect3DDevice9Ex_SetVertexShaderConstantF
            ? device->SetVertexShaderConstantF(a[0],values.data(),a[1])
            : device->SetPixelShaderConstantF(a[0],values.data(),a[1]);
        });
      """
        s=once(s,seam,fallback+seam)
        return s
    modify(server,server_edit)

    dest=UTIL/"ipc_full/m80_native_shader_wire.h"
    if dest.exists():raise RuntimeError("M80 duplicate wire header")
    shutil.copyfile(SOURCE,dest)
    key=dest.relative_to(ROOT).as_posix()
    man[key]={"before":hashlib.sha256(b"").hexdigest(),
              "after":hashlib.sha256(dest.read_bytes()).hexdigest()}
    changes[key]=man[key]
    MANIFEST.write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
      json.dumps(changes,indent=2)+"\n",encoding="utf-8")
    print("M80_REAL_CLIENT_NATIVE_VARIABLE_SHADER_WIRE_AND_SCALAR_FALLBACK_PASS",
          len(changes))

if __name__=="__main__":main()

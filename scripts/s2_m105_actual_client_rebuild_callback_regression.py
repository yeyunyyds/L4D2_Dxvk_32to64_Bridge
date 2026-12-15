# SPDX-License-Identifier: MIT
"""Source-only regression: actual Reset/ResetEx callback + implicit dispatcher.

Apply pinned LDB patch to only the original upstream Client translation unit.
Compile exact callback/dispatcher bodies, substituting *only their dependencies*
with small controlled test doubles. Exercise global Bridge health failure at
each existing implicit reconstruction call; test a proposed result-bearing
callback in memory. No production source edit, full DLL, Host, or game.
"""
import argparse
import pathlib
import subprocess
import tempfile

from s2_m105_audit_client_reset_ready_boundary import (
    ROOT, source, extract, require, git_blob, callsite_audit
)
UPSTREAM_BLOB="1abdf202102af7b252f46a4b96f5b3ed0ac091e2"
REL="bridge/src/client/d3d9_device.cpp"

def once(text,old,new):
    require(text.count(old)==1,"source anchor drift: "+old[:80])
    return text.replace(old,new,1)

def actual_bodies(upstream, patch):
    raw=upstream.read_bytes()
    require(git_blob(raw)==UPSTREAM_BLOB,"not pinned original Client source")
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        dest=root/REL
        dest.parent.mkdir(parents=True)
        dest.write_bytes(raw)
        args=["git","apply","--include="+REL,str(ROOT/"patches/l4d2-bridge.patch")]
        subprocess.run(args[:2]+["--check"]+args[2:],cwd=root,check=True)
        subprocess.run(args,cwd=root,check=True)
        code=dest.read_text(encoding="utf-8")
    callbacks={}
    for method in ("Reset","ResetEx"):
        start="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::"+method+"("
        require(code.count(start)==1,method+" actual function")
        section=code.split(start,1)[1].split("\ntemplate<bool EnableSync>",1)[0]
        response='  const HRESULT result = receiveResetResponse("'+method+'", currentUID);'
        anchor="  return m_resetState.complete(result, [&]() {"
        require(section.count(response)==section.count(anchor)==1,method+" exact response/commit")
        tail=section.split(anchor,1)[1]
        require(tail.count("\n  });")==1,method+" callback closing")
        body=tail.split("\n  });",1)[0]
        require(body.count("initImplicitObjects(presParam);")==1,method+" rebuild")
        require("DeviceBridge::healthy()" not in body and "failTransport()" not in body,
                method+" readiness already revised; re-audit")
        callbacks[method]=anchor+body+"\n  });"
    sig="void Direct3DDevice9Ex_LSS<EnableSync>::initImplicitObjects(const D3DPRESENT_PARAMETERS& presParam)"
    require(code.count(sig)==1,"implicit dispatcher signature")
    body=code.split(sig,1)[1].split("\ntemplate<bool EnableSync>",1)[0].strip()
    expected="{\n  initImplicitSwapchain(presParam);\n  initImplicitRenderTarget();\n  if (presParam.EnableAutoDepthStencil) {\n    initImplicitDepthStencil();\n  }\n}"
    require(body==expected,"actual implicit rebuild order changed")
    for name,cmd in (("initImplicitRenderTarget","IDirect3DDevice9Ex_LinkBackBuffer"),
                     ("initImplicitDepthStencil","IDirect3DDevice9Ex_LinkAutoDepthStencil")):
        section=code.split("::"+name+"() {",1)[1].split("\ntemplate<bool EnableSync>",1)[0]
        require(section.count("ClientMessage c(Commands::"+cmd+", getId());")==1,
                name+" real Link site")
    require("new Direct3DSwapChain9_LSS(this, presParam)" in code,"real swapchain constructor site")
    return callbacks,body

def compile_case(callbacks,dispatcher,cls,candidate,root):
    if candidate:
        # Illustrative correction, not a production patch. The caller
        # distinguishes writer admission (already open) from Ready.
        cls=once(cls,"bool ready() const { return m_ready.load(); }",
                 "bool ready() const { return m_ready.load() && !transportFailed(); }")
        cls=once(cls,"    commit();\n    m_ready.store(true);",
                 "    if (!commit() || transportFailed()) { failTransport(); return D3DERR_DEVICELOST; }\n"
                 "    m_ready.store(true);\n"
                 "    if (transportFailed()) { failTransport(); return D3DERR_DEVICELOST; }")
        callbacks={m:once(s,"    m_previousPresentParams = *pPresentationParameters;\n  });",
                  "    if (!DeviceBridge::healthy()) { m_resetState.failTransport(); return false; }\n"
                  "    m_previousPresentParams = *pPresentationParameters;\n    return true;\n  });")
                  for m,s in callbacks.items()}
    header=r'''
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
using HRESULT=int32_t;
constexpr HRESULT D3D_OK=0;
constexpr HRESULT D3DERR_DEVICELOST=-1;
constexpr HRESULT D3DERR_DEVICENOTRESET=-2;
constexpr bool FAILED(HRESULT hr){return hr<0;}
struct D3DPRESENT_PARAMETERS{bool EnableAutoDepthStencil=false;};
struct WndProc{static void unset(){} static void set(int){}};
struct DeviceBridge {
  static bool running;
  static bool healthy(){return running;}
};
bool DeviceBridge::running=true;
namespace bridge_reset {
'''+cls+r'''
}
static void ck(bool ok,const char* why){
  if(!ok){std::fprintf(stderr,"%s\n",why);std::exit(1);}
}
struct Device {
  bridge_reset::ClientState m_resetState;
  D3DPRESENT_PARAMETERS m_presParams{},m_previousPresentParams{};
  int faultAt=0,phase=0,resetStateCalls=0,healthyLinks=0;
  bool writerOpen=false;
  int getWinProcHwnd(){return 1;}
  void ResetState(){++resetStateCalls;}
  // Fault injection is confined to dependencies of the actual dispatcher.
  // A void implicit operation may return after the shared Bridge becomes
  // unhealthy; importantly it does NOT call m_resetState.failTransport().
  void attemptLink(int id){
    ck(writerOpen,"writer must allow reconstruction");
    ck(!m_resetState.ready(),"Ready before implicit reconstruction complete");
    ck(++phase==id,"implicit dispatcher order");
    if(faultAt==id)DeviceBridge::running=false;
    if(DeviceBridge::healthy())++healthyLinks;
  }
  void initImplicitSwapchain(const D3DPRESENT_PARAMETERS&){attemptLink(1);}
  void initImplicitRenderTarget(){attemptLink(2);}
  void initImplicitDepthStencil(){attemptLink(3);}
  void initImplicitObjects(const D3DPRESENT_PARAMETERS& presParam) '''+dispatcher+"\n"
    for method in ("Reset","ResetEx"):
        header+=f'''
  HRESULT tail{method}(HRESULT result,const D3DPRESENT_PARAMETERS* pPresentationParameters){{
    const auto presParam=*pPresentationParameters;
    // This test enters the real callback AFTER the authenticated M105
    // writer-reopen stage. No simulation of the production FIFO/ACK.
    writerOpen=true;
{callbacks[method]}
  }}
'''
    header+="};\n"
    checks=r'''
int main(){
  constexpr bool candidate=PROPOSED;
  int positives=0,negatives=0;
  for(int method=0;method<2;++method){
    for(int depth=0;depth<2;++depth){
      for(int fault=0;fault<=(depth?3:2);++fault){
        DeviceBridge::running=true;
        Device d;d.faultAt=fault;d.m_resetState.begin();
        D3DPRESENT_PARAMETERS p{bool(depth)};
        const HRESULT hr=method?d.tailResetEx(D3D_OK,&p):d.tailReset(D3D_OK,&p);
        ck(d.phase==(depth?3:2),"actual dispatcher calls");
        ck(d.resetStateCalls==(method?0:1),"Reset vs ResetEx actual callback");
        if(!fault){
          ck(hr==D3D_OK && d.m_resetState.ready() && d.healthyLinks==d.phase,
             "healthy rebuild must become ready");
          ++positives;
        }else{
          ck(!DeviceBridge::healthy() && d.healthyLinks<d.phase,"injected failed dependency");
          if(candidate){
            ck(hr==D3DERR_DEVICELOST && !d.m_resetState.ready() &&
               d.m_resetState.transportFailed(),"candidate falsely Ready");
          }else{
            ck(hr==D3D_OK && d.m_resetState.ready() &&
               !d.m_resetState.transportFailed(),"historical expected-negative changed");
          }
          ++negatives;
        }
      }
      // Backend reject: must not run the rebuild callback.
      DeviceBridge::running=true;Device rejected;rejected.m_resetState.begin();
      D3DPRESENT_PARAMETERS p{bool(depth)};
      const HRESULT hr=method?rejected.tailResetEx(D3DERR_DEVICELOST,&p):
                              rejected.tailReset(D3DERR_DEVICELOST,&p);
      ck(hr==D3DERR_DEVICELOST && !rejected.m_resetState.ready() && !rejected.phase,
         "backend reject cannot rebuild");
    }
  }
  ck(positives==4 && negatives==10,"test coverage");
  std::printf("S2_M105_ACTUAL_CLIENT_REBUILD_CALLBACK_%s positive=%d injected_link_faults=%d backend_reject=4 reset=1 resetex=1 depth_optional=1 full_client=0 game=0\n",
              candidate?"PROPOSED_GATE_PASS":"EXPECTED_NEGATIVE",positives,negatives);
}
'''.replace("PROPOSED","true" if candidate else "false")
    cpp=root/("candidate.cpp" if candidate else "original.cpp")
    cpp.write_text(header+checks,encoding="utf-8")
    exe=cpp.with_suffix("")
    subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror",str(cpp),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--upstream-client",required=True,type=pathlib.Path)
    args=ap.parse_args()
    patch=source("patches/l4d2-bridge.patch")
    stage=source("scripts/prepare_m105_original_create_device_runtime.py")
    callsite_audit(patch,stage)
    cls=extract(patch)
    callbacks,dispatcher=actual_bodies(args.upstream_client,patch)
    with tempfile.TemporaryDirectory() as tmp:
        for candidate in (False,True):
            compile_case(callbacks,dispatcher,cls,candidate,pathlib.Path(tmp))
    print("S2_M105_CLIENT_REBUILD_SOURCE_REGRESSION_COMPLETE "
          "actual_callback_text=1 actual_dispatcher_text=1 dependencies_stubbed=1 "
          "production_edit=0 host_link_proof=0 release_approved=0")
if __name__=="__main__":
    main()

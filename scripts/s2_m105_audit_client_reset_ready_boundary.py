# SPDX-License-Identifier: MIT
"""S2 source-only expected-negative: backend Reset success != rebuilt Client ready.
Extract the actual LDB ClientState from the pinned M patch; exercise it with a
synthetic transport failure during the existing commit callback. No game/IPC
process, no production edits, no claim the fault happened in an actual game.
"""
import hashlib
import pathlib
import re
import subprocess
import tempfile
import sys

ROOT=pathlib.Path(__file__).resolve().parents[1]
PINNED={
    "patches/l4d2-bridge.patch":"cdd599d95f3df9e01b5abf9aab7c8f413b3dfed9",
    "scripts/prepare_m105_original_create_device_runtime.py":"207911aaa3b10fc3d2241b992b3e725f7b553839",
}
def require(ok, why):
    if not ok:
        raise ValueError(why)
def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def source(path):
    data=(ROOT/path).read_bytes()
    require(git_blob(data)==PINNED[path],"M #135 source drift: "+path)
    return data.decode("utf-8")
def extract(patch):
    prefix="diff --git a/bridge/src/util/device_reset.h b/bridge/src/util/device_reset.h"
    require(patch.count(prefix)==1,"actual ClientState patch anchor")
    block=patch.split(prefix,1)[1].split("\ndiff --git ",1)[0]
    added="\n".join(line[1:] for line in block.splitlines() if line.startswith("+") and not line.startswith("+++"))
    begin="class ClientState {"
    end="\n// No queue read/pop is allowed"
    require(added.count(begin)==added.count(end)==1,"ClientState boundary")
    return added[added.index(begin):added.index(end)]
def callsite_audit(patch,stage):
    # Only a source ordering observation, not evidence that this fault
    # occurred in the actual game. M's backend S_OK gate is correct.
    for method in ("Reset","ResetEx"):
        anchor=f'+  const HRESULT result = receiveResetResponse("{method}", currentUID);'
        require(patch.count(anchor)==1,method+" source response")
        region=patch.split(anchor,1)[1].split("\n template<",1)[0]
        require("+  return m_resetState.complete(result, [&]() {" in region,method+" original commit")
        require("+    initImplicitObjects(presParam);" in region or "    initImplicitObjects(presParam);" in region,method+" implicit object callback")
    require('for method in ("Reset","ResetEx"):' in stage,"both actual callsites")
    require('result==D3D_OK' in stage,"strict backend success")
    require('m105CompleteOriginalBackendResetAfterReply(' in stage,"writer completion missing")
    require("section=once(section,response,after)" in stage,"actual source staging order")
    require('initImplicitObjects' not in stage,"unexpected additional reconstruction staging; re-audit")
    print("S2_M105_CLIENT_REBUILD_SOURCE_ORDER_AUDIT backend_S_OK_gate=1 "
          "writer_reopens_before_implicit_rebuild=1 commit_callback_void=1 "
          "actual_game_failure_observed=0")
def main():
    patch=source("patches/l4d2-bridge.patch")
    stage=source("scripts/prepare_m105_original_create_device_runtime.py")
    cls=extract(patch)
    callsite_audit(patch,stage)
    require("commit();\n    m_ready.store(true);\n    return result;" in cls,"ClientState already changed, re-audit")
    harness=r'''
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
using HRESULT=int32_t;
constexpr HRESULT D3D_OK=0;
constexpr HRESULT D3DERR_DEVICELOST=-1;
constexpr HRESULT D3DERR_DEVICENOTRESET=-2;
constexpr bool FAILED(HRESULT hr) {return hr<0;}
namespace bridge_reset {
''' + cls + r'''
}
static void ck(bool ok,const char* why) {
  if(!ok) {std::fprintf(stderr,"%s\n",why);std::exit(1);}
}
int main() {
  using bridge_reset::ClientState;
  ClientState control;
  control.begin(); int committed=0;
  ck(!control.ready(),"control begins not ready");
  ck(control.complete(D3D_OK,[&](){++committed;})==D3D_OK &&
     control.ready() && committed==1,"positive control");
  ClientState prior;
  prior.begin();prior.failTransport();
  ck(prior.complete(D3D_OK,[&](){++committed;})==D3DERR_DEVICELOST &&
     !prior.ready() && committed==1,"preexisting transport failure is rejected");
  ClientState during;
  during.begin();
  auto hr=during.complete(D3D_OK,[&](){during.failTransport();});
  ck(hr==D3D_OK && during.ready() && during.transportFailed(),
     "expected-negative must reproduce actual pinned ClientState contract");
  ck(during.cooperative(D3D_OK)==D3DERR_DEVICELOST,
     "cooperative detects transport failure despite contradictory ready");
  std::puts("S2_M105_CLIENT_REBUILD_READY_EXPECTED_NEGATIVE "
            "backend_S_OK=1 commit_failure=1 returned_S_OK=1 ready=1 "
            "transportFailed=1 production_game_test=0 player_ready=0");
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        cpp=d/"audit.cpp"
        cpp.write_text(harness,encoding="utf-8")
        exe=d/"audit"
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror",str(cpp),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
    print("S2_M105_SOURCE_ONLY_EXPECTED_NEGATIVE_CONFIRMED no_runtime_patch=1")
if __name__=="__main__":
    main()

# SPDX-License-Identifier: MIT
"""Original M105 Client32 actual Reset/ResetEx post-implicit rebuild Ready
source-bound tests. Explicit game Host/new Link ACK NOT attested.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_stage_actual_client_postrebuild_ready as stage

def native_source():
    h=stage.patch_header(stage.original_patch_header(stage.PATCH.read_text("utf-8")))
    a=h.index("class ClientState {")
    b=h.index("\n// No queue read/pop",a)
    actual=h[a:b]
    return r'''
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
using HRESULT=int32_t;
constexpr HRESULT D3D_OK=0;
constexpr HRESULT D3DERR_DEVICELOST=-1;
constexpr HRESULT D3DERR_DEVICENOTRESET=-2;
constexpr bool FAILED(HRESULT hr){return hr<0;}
namespace bridge_reset {
''' + actual + r'''
}
static void check(bool v,const char *what) {
 if(!v){std::fprintf(stderr,"M105_CLIENT_READY_FAIL %s\n",what);std::exit(2);}
}
int main() {
 using bridge_reset::ClientState;
 ClientState happy;
 happy.begin();int n=0;
 check(happy.complete(D3D_OK,[&](){++n;})==D3D_OK &&
       happy.ready() && n==1,"healthy commit must report ready");
 ClientState before;
 before.begin();before.failTransport();
 check(before.complete(D3D_OK,[&](){++n;})==D3DERR_DEVICELOST &&
       !before.ready() && n==1,"preexisting fault must refuse callback");
 ClientState backend;
 backend.begin();
 check(backend.complete(D3DERR_DEVICELOST,[&](){++n;})==D3DERR_DEVICELOST &&
       !backend.ready() && n==1,"backend failure must not rebuild");
 ClientState during;
 during.begin();
 const HRESULT hr=during.complete(D3D_OK,[&](){during.failTransport();});
 #if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
   check(hr==D3DERR_DEVICELOST && !during.ready() &&
      during.transportFailed(),"M105 commit-time transport failure cannot return Ready/S_OK");
   check(during.cooperative(D3D_OK)==D3DERR_DEVICELOST,
      "M105 failed Client reset must remain DeviceLost");
   std::puts("M105_ACTUAL_CLIENTSTATE_COMMIT_FAILURE_READY_FENCE_NATIVE_PASS");
 #else
   // Check that this isolated original-game M105 experiment does not alter
   // original default/legacy build semantics.
   check(hr==D3D_OK && during.ready() && during.transportFailed(),
      "disabled macro preserves original legacy ClientState contract");
   std::puts("M105_ACTUAL_CLIENTSTATE_DEFAULT_LEGACY_UNCHANGED_PASS");
 #endif
 return 0;
}
'''

def sample_method(name):
    return (f'template<bool EnableSync>\n'
        f'HRESULT Direct3DDevice9Ex_LSS<EnableSync>::{name}(D3DPRESENT_PARAMETERS* p) {{\n'
        '  bool m105ResetBackendExpected=false;\n'
        '  if(b) m105ResetBackendExpected=true;\n'
        '  if(m105ResetBackendExpected){};\n'
        '  requestResetDrainOnOriginalQueue<DeviceBridge>(x);\n'
        '  m105CompleteOriginalBackendResetAfterReply(x);\n'
        '  return m_resetState.complete(result, [&]() {\n'
        '    initImplicitObjects(presParam);\n'
        '  });\n'
        '}\n')

class ActualGameClientM105Ready(unittest.TestCase):
    def test_unmodified_original_patch_and_reset_stage_git_sha(self):
        for rel,pin in stage.PINNED.items():
            self.assertEqual(stage.blob((ROOT/rel).read_bytes().replace(b"\r\n",b"\n")),pin)
        orig=stage.original_patch_header(stage.PATCH.read_text("utf-8"))
        self.assertEqual(orig.count(stage.HEADER_ANCHOR),1)
        self.assertEqual(orig.count("class ClientState {"),1)
    def test_exact_actual_client_state_gate_and_default_off_source(self):
        original=stage.original_patch_header(stage.PATCH.read_text("utf-8"))
        out=stage.patch_header(original)
        self.assertEqual(out.count(stage.GUARD),3)
        self.assertIn(stage.HEADER_MARK,out)
        self.assertEqual(out.count("m_ready.store(true);"),1)
        self.assertIn("m_ready.load() && !m_transportFailed.load()",out)
        self.assertEqual(out.count("if(transportFailed()) {"),2)
        with self.assertRaises(RuntimeError):
            stage.patch_header(out)
    def test_both_actual_reset_and_resetex_local_implicit_gate(self):
        src=sample_method("Reset")+sample_method("ResetEx")+"template<bool EnableSync>\n"
        changed=stage.patch_device(src)
        self.assertEqual(changed.count(stage.CLIENT_MARK),2)
        self.assertEqual(changed.count("m105CompleteOriginalBackendResetAfterReply("),2)
        self.assertEqual(changed.count("m105LocalImplicitRebuilt="),2)
        self.assertEqual(changed.count("m_pImplicitRenderTarget!=nullptr"),2)
        self.assertEqual(changed.count("m_pImplicitDepthStencil!=nullptr"),2)
        self.assertEqual(changed.count("DeviceBridge::healthy()"),2)
        self.assertEqual(changed.count("m_resetState.failTransport();"),2)
        self.assertIn("backend_s_ok_not_host_link_ack=1 game_pixels=0",changed)
        with self.assertRaises(RuntimeError):stage.patch_device(changed)
    def test_missing_writer_gate_or_resetex_denied(self):
        src=sample_method("Reset")+sample_method("ResetEx")+"template<bool EnableSync>\n"
        with self.assertRaises(RuntimeError):
            stage.patch_device(src.replace("m105CompleteOriginalBackendResetAfterReply(x);","",1))
        with self.assertRaises(RuntimeError):
            stage.patch_device(src.replace("initImplicitObjects(presParam);","",1))
    def test_original_reset_positive_not_enabled_by_client_ready(self):
        original=stage.PATCH.read_text("utf-8")
        self.assertIn("class ClientState {",original)
        actual=(ROOT/"scripts/prepare_m105_original_create_device_runtime.py").read_text()
        self.assertIn('m105ResetPositiveGateEnabled=false; // still fail closed',actual)
        self.assertIn('m105CompleteOriginalBackendResetAfterReply(',actual)
        self.assertNotIn("m105ResetPositiveGateEnabled=true",actual)
    def test_linux_native_true_state_machine_and_original_default(self):
        src=native_source()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            f=p/"client_ready.cpp"
            f.write_text(src,encoding="utf-8")
            for on,marker in ((True,"M105_ACTUAL_CLIENTSTATE_COMMIT_FAILURE_READY_FENCE_NATIVE_PASS"),
                              (False,"M105_ACTUAL_CLIENTSTATE_DEFAULT_LEGACY_UNCHANGED_PASS")):
                exe=p/("on" if on else "off")
                cmd=["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
                     "-pthread","-DREMIX_BRIDGE_CLIENT=1",f"-DLDB_M105_EXPERIMENTAL_QUEUE_HOOK={int(on)}",
                     str(f),"-o",str(exe)]
                subprocess.run(cmd,check=True,capture_output=True,text=True)
                out=subprocess.run([str(exe)],check=True,capture_output=True,text=True)
                self.assertIn(marker,out.stdout)

if __name__=="__main__":
    unittest.main()

// SPDX-License-Identifier: MIT
#include "hev2_render.inc"
#include <cassert>
#include <thread>
struct View { void* ptr() const { return nullptr; } };
struct State {
  View depthStencil, renderTargets[4],vertexDecl,vertexShader,pixelShader,indices;
  void* textures[21]{};
  struct { View vertexBuffer; unsigned offset,stride; } vertexBuffers[16]{};
  unsigned streamFreq[16]{};
};
static State state;
static std::atomic<int> stage{0};
static void observe(void*,const LdbRenderEvent* e) {
  if (!e->after) {
    stage=1;
    while (stage==1) std::this_thread::yield();
  } else {
    assert(e->result==-42 && stage==2);
    stage=3;
  }
}
int main() {
  LdbRenderSink sink{sizeof(sink),2,LDB_RENDER_BIT(LDB_R_DRAW),0,7,nullptr,observe};
  assert(LdbHev2RegisterRenderV2(1,&state,&sink));
  assert(!LdbHev2RegisterRenderV2(1,&state,&sink));
  sink.observe=[](void*,const LdbRenderEvent*){throw 1;};
  assert(LdbHev2RegisterRenderV2(2,&state,&sink));
  auto call=[](unsigned k){
    return dxvk::hev2render::invoke(&state,state,k,0,nullptr,nullptr,[](uint64_t){return -42;});
  };
  assert(call(LDB_R_CLEAR)==-42 && !stage);
  std::thread t([&]{assert(call(LDB_R_DRAW)==-42);});
  while (stage!=1) std::this_thread::yield();
  assert(!LdbHev2ReleaseRenderV2(1,&state));
  stage=2;
  t.join();
  assert(stage==3 && LdbHev2ReleaseRenderV2(1,&state));
  assert(LdbHev2ReleaseRenderV2(2,&state));
  assert(call(LDB_R_DRAW)==-42 && stage==3);
}

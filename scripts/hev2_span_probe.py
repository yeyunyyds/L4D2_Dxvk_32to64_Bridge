# SPDX-License-Identifier: MIT
"""Assert paired events inside the staged native x86-to-DXVK pixel test."""
from pathlib import Path
import sys


def stage(path):
    s = '#include "ldb_render.h"\n' + path.read_text()
    def before(key, snippet):
        nonlocal s
        if s.count(key) != 1:
            raise ValueError(key)
        s = s.replace(key, snippet + '\n' + key)
    before('    checked(d->BeginScene(),"baseline begin");', '''
    struct Trace {
      void* device;
      void* texture;
      uint64_t pending=0, last=0;
      unsigned draws=0;
      bool error=false;
    } trace{d.p,tx.p};
    auto observe=+[](void* context,const LdbRenderEvent* e) {
      auto& t=*static_cast<Trace*>(context);
      if (e->kind!=LDB_R_INDEXED || e->device!=t.device || !e->operation ||
          e->generation!=54 || !e->targets[0] || e->textures[0]!=t.texture) t.error=true;
      if (e->after) {
        if (e->result!=0 || e->operation!=t.pending) t.error=true;
        t.last=e->operation;
        t.pending=0;
        ++t.draws;
      } else {
        if (t.pending || e->operation<=t.last) t.error=true;
        t.pending=e->operation;
      }
    };
    auto watch=reinterpret_cast<LdbRegisterRenderFn>(GetProcAddress(module,"LdbHev2RegisterRenderV2"));
    auto stop=reinterpret_cast<LdbReleaseRenderFn>(GetProcAddress(module,"LdbHev2ReleaseRenderV2"));
    LdbRenderSink sink{sizeof(sink),2,LDB_RENDER_BIT(LDB_R_INDEXED),0,54,&trace,observe};
    require(watch && stop && watch(77,d.p,&sink),"subscribe indexed draws");''')
    before('    const auto original=pixels', '    require(!trace.error && !trace.pending && trace.draws==1,"ordinary draw once");')
    before('        checked(d->EndScene(),"M110 end");',
           '        require(!trace.error && !trace.pending && trace.draws==2,"M110 packet draw once");')
    before('    const auto direct=pixels', '''    require(!trace.error && !trace.pending && trace.draws==3,"DirectSpan draw once");
    require(stop(77,d.p),"release span subscription");''')
    before('    auto badTail=packet;', '''    require(watch(77,d.p,&sink),"subscribe rejected batches");''')
    before('    std::printf("M105_REAL_X86_M101_M102_M103_DXVK261_UID_V2_PIXELS_PASS', '''    require(stop(77,d.p) && !trace.error && !trace.pending && trace.draws==3,
            "rejected batch emitted draw");
    std::puts("HEV2_SPAN_PASS ordinary=1 packet110=1 direct=1 rejected=0");''')
    path.write_text(s)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
